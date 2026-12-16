"""Static AST scanner to discover environment variables in Python source files."""

from __future__ import annotations

import ast
import os
import re
from dataclasses import dataclass, field
from pathlib import Path

from dotenv_guard.parser import parse_example

_ENV_KEY_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*$")
_IGNORED_DIRS = frozenset(
    {
        ".git",
        ".hg",
        ".svn",
        ".venv",
        "venv",
        "env",
        "__pycache__",
        ".pytest_cache",
        ".ruff_cache",
        ".mypy_cache",
        ".tox",
        "build",
        "dist",
        "node_modules",
    }
)


@dataclass(frozen=True, slots=True)
class DiscoveredVar:
    """An environment variable reference discovered by static AST scanning."""

    key: str
    default_value: str | None
    optional: bool
    locations: tuple[str, ...]


@dataclass
class _Accumulator:
    default_value: str | None = None
    saw_required: bool = False
    saw_optional: bool = False
    locations: list[str] = field(default_factory=list)


def _extract_str_literal(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value
    return None


def _extract_default_literal(node: ast.AST) -> str | None:
    if isinstance(node, ast.Constant):
        if node.value is None:
            return None
        if isinstance(node.value, bool):
            return "true" if node.value else "false"
        if isinstance(node.value, (str, int, float)):
            return str(node.value)
    return None


def _is_os_getenv_call(func: ast.AST) -> bool:
    if isinstance(func, ast.Name) and func.id == "getenv":
        return True
    return (
        isinstance(func, ast.Attribute)
        and func.attr == "getenv"
        and isinstance(func.value, ast.Name)
        and func.value.id == "os"
    )


def _is_environ_expr(node: ast.AST) -> bool:
    if isinstance(node, ast.Name) and node.id == "environ":
        return True
    return (
        isinstance(node, ast.Attribute)
        and node.attr == "environ"
        and isinstance(node.value, ast.Name)
        and node.value.id == "os"
    )


def _is_environ_get_call(func: ast.AST) -> bool:
    return isinstance(func, ast.Attribute) and func.attr == "get" and _is_environ_expr(func.value)


def _is_base_settings_class(node: ast.ClassDef) -> bool:
    for base in node.bases:
        if isinstance(base, ast.Name) and base.id == "BaseSettings":
            return True
        if isinstance(base, ast.Attribute) and base.attr == "BaseSettings":
            return True
    return False


def _extract_env_prefix(node: ast.ClassDef) -> str:
    for stmt in node.body:
        if (
            isinstance(stmt, ast.Assign)
            and any(isinstance(t, ast.Name) and t.id == "model_config" for t in stmt.targets)
            and isinstance(stmt.value, ast.Call)
        ):
            for kw in stmt.value.keywords:
                if kw.arg == "env_prefix":
                    prefix = _extract_str_literal(kw.value)
                    if prefix:
                        return prefix
    return ""


def _record_finding(
    acc: dict[str, _Accumulator],
    key: str,
    rel_path: str,
    line_no: int,
    *,
    is_optional: bool,
    default_val: str | None,
) -> None:
    if not _ENV_KEY_RE.match(key):
        return
    entry = acc.setdefault(key, _Accumulator())
    loc = f"{rel_path}:{line_no}" if line_no else rel_path
    if loc not in entry.locations:
        entry.locations.append(loc)
    if is_optional:
        entry.saw_optional = True
        if entry.default_value is None and default_val is not None:
            entry.default_value = default_val
    else:
        entry.saw_required = True


def _scan_base_settings_class(
    node: ast.ClassDef, rel_path: str, acc: dict[str, _Accumulator]
) -> None:
    prefix = _extract_env_prefix(node)
    for stmt in node.body:
        if not isinstance(stmt, ast.AnnAssign) or not isinstance(stmt.target, ast.Name):
            continue
        field_name = stmt.target.id
        if field_name.startswith("_") or field_name == "model_config":
            continue

        # Skip ClassVar annotations
        ann = stmt.annotation
        if isinstance(ann, ast.Subscript) and (
            (isinstance(ann.value, ast.Name) and ann.value.id == "ClassVar")
            or (isinstance(ann.value, ast.Attribute) and ann.value.attr == "ClassVar")
        ):
            continue

        env_key = f"{prefix}{field_name}".upper()
        is_optional = False
        default_val: str | None = None

        if stmt.value is not None:
            if isinstance(stmt.value, ast.Call) and (
                (isinstance(stmt.value.func, ast.Name) and stmt.value.func.id == "Field")
                or (isinstance(stmt.value.func, ast.Attribute) and stmt.value.func.attr == "Field")
            ):
                if stmt.value.args and not (
                    isinstance(stmt.value.args[0], ast.Constant)
                    and stmt.value.args[0].value is Ellipsis
                ):
                    is_optional = True
                    default_val = _extract_default_literal(stmt.value.args[0])
                else:
                    for kw in stmt.value.keywords:
                        if kw.arg == "default" and not (
                            isinstance(kw.value, ast.Constant) and kw.value.value is Ellipsis
                        ):
                            is_optional = True
                            default_val = _extract_default_literal(kw.value)
                            break
            else:
                is_optional = True
                default_val = _extract_default_literal(stmt.value)

        _record_finding(
            acc,
            env_key,
            rel_path,
            getattr(stmt, "lineno", 0),
            is_optional=is_optional,
            default_val=default_val,
        )


def _scan_tree(tree: ast.AST, rel_path: str, acc: dict[str, _Accumulator]) -> None:
    for node in ast.walk(tree):
        if isinstance(node, ast.ClassDef) and _is_base_settings_class(node):
            _scan_base_settings_class(node, rel_path, acc)
            continue

        key: str | None = None
        is_optional = False
        default_val: str | None = None
        line_no = getattr(node, "lineno", 0)

        if isinstance(node, ast.Call) and (
            _is_os_getenv_call(node.func) or _is_environ_get_call(node.func)
        ):
            if not node.args:
                continue
            key = _extract_str_literal(node.args[0])
            if key is None:
                continue

            default_node: ast.AST | None = None
            if len(node.args) >= 2:
                default_node = node.args[1]
            else:
                for kw in node.keywords:
                    if kw.arg == "default":
                        default_node = kw.value
                        break

            if default_node is not None:
                is_optional = True
                default_val = _extract_default_literal(default_node)

        elif isinstance(node, ast.Subscript) and _is_environ_expr(node.value):
            key = _extract_str_literal(node.slice)
            if key is None:
                continue
            is_optional = False

        if key is None:
            continue

        _record_finding(
            acc,
            key,
            rel_path,
            line_no,
            is_optional=is_optional,
            default_val=default_val,
        )


def _iter_python_files(root: Path) -> list[Path]:
    if root.is_file():
        return [root] if root.suffix == ".py" else []

    files: list[Path] = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = sorted(
            d for d in dirnames if d not in _IGNORED_DIRS and not d.endswith(".egg-info")
        )
        for name in sorted(filenames):
            if name.endswith(".py"):
                files.append(Path(dirpath) / name)
    return files


def scan_python_files(root: Path) -> list[DiscoveredVar]:
    """Scan Python source files under root for environment variable references."""
    acc: dict[str, _Accumulator] = {}
    base = root.parent if root.is_file() else root

    for py_file in _iter_python_files(root):
        try:
            source = py_file.read_text(encoding="utf-8")
            tree = ast.parse(source, filename=str(py_file))
        except (OSError, SyntaxError, UnicodeDecodeError):
            continue

        rel_path = py_file.relative_to(base).as_posix()
        _scan_tree(tree, rel_path, acc)

    discovered: list[DiscoveredVar] = []
    for key in sorted(acc):
        entry = acc[key]
        discovered.append(
            DiscoveredVar(
                key=key,
                default_value=entry.default_value,
                optional=entry.saw_optional and not entry.saw_required,
                locations=tuple(entry.locations),
            )
        )
    return discovered


def _format_var_block(item: DiscoveredVar) -> list[str]:
    lines: list[str] = []
    if item.optional:
        lines.append("# optional")
    value = item.default_value if item.default_value is not None else ""
    lines.append(f"{item.key}={value}")
    return lines


def render_example_content(vars_found: list[DiscoveredVar]) -> str:
    """Render discovered variables into a clean .env.example file."""
    lines = ["# Generated by envfence init", ""]
    for item in vars_found:
        lines.extend(_format_var_block(item))
        lines.append("")
    return "\n".join(lines).rstrip() + "\n"


def merge_example_file(
    output_path: Path, vars_found: list[DiscoveredVar]
) -> tuple[str, list[DiscoveredVar]]:
    """Append newly discovered variables to an existing .env.example without losing comments."""
    existing_keys = {rule.key for rule in parse_example(output_path)}
    new_vars = [item for item in vars_found if item.key not in existing_keys]
    existing_text = output_path.read_text(encoding="utf-8")

    if not new_vars:
        return existing_text, []

    lines: list[str] = []
    if existing_text and not existing_text.endswith("\n"):
        existing_text += "\n"
    if existing_text.strip():
        lines.append("")
    lines.append("# Added by envfence init")
    for item in new_vars:
        lines.extend(_format_var_block(item))

    merged = existing_text + "\n".join(lines) + "\n"
    return merged, new_vars
