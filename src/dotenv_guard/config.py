"""Configuration loader for [tool.envfence] in pyproject.toml."""

from __future__ import annotations

import tomllib
from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True, slots=True)
class EnvfenceConfig:
    """Project-level configuration loaded from pyproject.toml."""

    env: Path | None = None
    example: Path | None = None
    strict: bool | None = None
    ignore_keys: frozenset[str] = field(default_factory=frozenset)


def load_config(config_path: Path | None = None) -> EnvfenceConfig:
    """Load [tool.envfence] (or [tool.dotenv-guard]) settings from pyproject.toml."""
    target = config_path if config_path is not None else Path("pyproject.toml")
    if not target.exists() or not target.is_file():
        return EnvfenceConfig()

    try:
        data = tomllib.loads(target.read_text(encoding="utf-8"))
    except (OSError, tomllib.TOMLDecodeError):
        return EnvfenceConfig()

    tool_section = data.get("tool")
    if not isinstance(tool_section, dict):
        return EnvfenceConfig()

    raw = tool_section.get("envfence") or tool_section.get("dotenv-guard")
    if not isinstance(raw, dict):
        return EnvfenceConfig()

    env_val = Path(raw["env"]) if isinstance(raw.get("env"), str) else None
    example_val = Path(raw["example"]) if isinstance(raw.get("example"), str) else None
    strict_val = raw["strict"] if isinstance(raw.get("strict"), bool) else None

    raw_ignore = raw.get("ignore_keys", [])
    ignore_keys = (
        frozenset(item for item in raw_ignore if isinstance(item, str))
        if isinstance(raw_ignore, list)
        else frozenset()
    )

    return EnvfenceConfig(
        env=env_val,
        example=example_val,
        strict=strict_val,
        ignore_keys=ignore_keys,
    )
