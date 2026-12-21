"""Core validation logic for comparing .env against .env.example."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal
from urllib.parse import urlparse

from dotenv_guard.parser import EnvRule, parse_env, parse_example
from dotenv_guard.secrets import detect_placeholder_value, scan_example_secrets

Severity = Literal["error", "warning"]

_TRUE_FALSE_VALUES = frozenset({"true", "false", "1", "0", "yes", "no", "on", "off"})
_EMAIL_RE = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")


@dataclass(frozen=True, slots=True)
class Issue:
    """Single validation issue reported by dotenv-guard."""

    severity: Severity
    code: str
    key: str
    message: str
    source: str


@dataclass(frozen=True, slots=True)
class CheckResult:
    """Aggregated result of a dotenv-guard check run."""

    issues: list[Issue]
    checked_keys: int
    example_path: Path
    env_path: Path | None

    @property
    def error_count(self) -> int:
        return sum(1 for item in self.issues if item.severity == "error")

    @property
    def warning_count(self) -> int:
        return sum(1 for item in self.issues if item.severity == "warning")

    @property
    def has_errors(self) -> bool:
        return self.error_count > 0


def _validate_type(value: str, expected_type: str) -> bool:
    if expected_type == "str":
        return True
    if expected_type == "int":
        try:
            int(value)
            return True
        except ValueError:
            return False
    if expected_type == "float":
        try:
            float(value)
            return True
        except ValueError:
            return False
    if expected_type == "bool":
        return value.strip().lower() in _TRUE_FALSE_VALUES
    if expected_type == "url":
        parsed = urlparse(value.strip())
        return bool(parsed.scheme and parsed.netloc)
    if expected_type == "port":
        try:
            port = int(value)
            return 1 <= port <= 65535
        except ValueError:
            return False
    if expected_type == "email":
        return bool(_EMAIL_RE.match(value.strip()))
    return True


def _check_parity(
    rules: list[EnvRule],
    env_values: dict[str, str | None],
    env_source: str,
    strict: bool,
    ignore_keys: frozenset[str],
) -> list[Issue]:
    issues: list[Issue] = []
    rule_keys = {rule.key for rule in rules}

    for rule in rules:
        if rule.key in ignore_keys:
            continue
        if rule.key not in env_values:
            if not rule.optional:
                issues.append(
                    Issue(
                        severity="error",
                        code="MISSING_KEY",
                        key=rule.key,
                        message="Key is defined in example file but missing from env file.",
                        source=env_source,
                    )
                )
            continue

        raw_value = env_values[rule.key]
        value = "" if raw_value is None else raw_value.strip()

        if not value:
            if not rule.optional:
                issues.append(
                    Issue(
                        severity="error",
                        code="EMPTY_VALUE",
                        key=rule.key,
                        message="Required key has an empty value.",
                        source=env_source,
                    )
                )
            continue

        if rule.expected_type and not _validate_type(value, rule.expected_type):
            issues.append(
                Issue(
                    severity="error",
                    code="INVALID_TYPE",
                    key=rule.key,
                    message=f"Value does not match expected type '{rule.expected_type}'.",
                    source=env_source,
                )
            )

        if rule.allowed_values and value not in rule.allowed_values:
            allowed_str = ", ".join(rule.allowed_values)
            issues.append(
                Issue(
                    severity="error",
                    code="INVALID_ENUM",
                    key=rule.key,
                    message=f"Value must be one of: {allowed_str}.",
                    source=env_source,
                )
            )

        if rule.regex_pattern:
            try:
                compiled = re.compile(rule.regex_pattern)
            except re.error as exc:
                issues.append(
                    Issue(
                        severity="error",
                        code="INVALID_REGEX_RULE",
                        key=rule.key,
                        message=f"Invalid regex rule in example file: {exc}.",
                        source=env_source,
                    )
                )
            else:
                if not compiled.search(value):
                    issues.append(
                        Issue(
                            severity="error",
                            code="INVALID_REGEX",
                            key=rule.key,
                            message=f"Value does not match regex pattern: {rule.regex_pattern}.",
                            source=env_source,
                        )
                    )

        placeholder_reason = detect_placeholder_value(rule.key, value, rule.default_value)
        if placeholder_reason is not None:
            issues.append(
                Issue(
                    severity="error" if strict else "warning",
                    code="PLACEHOLDER_VALUE",
                    key=rule.key,
                    message=(
                        f"{placeholder_reason}. Replace with a real environment-specific value."
                    ),
                    source=env_source,
                )
            )

    for extra_key in env_values:
        if extra_key in ignore_keys:
            continue
        if extra_key not in rule_keys:
            issues.append(
                Issue(
                    severity="error" if strict else "warning",
                    code="EXTRA_KEY",
                    key=extra_key,
                    message="Key exists in env file but is not documented in example file.",
                    source=env_source,
                )
            )

    return issues


def run_check(
    example_path: Path,
    env_path: Path | None = None,
    *,
    strict: bool = False,
    example_only: bool = False,
    ignore_keys: frozenset[str] | set[str] | None = None,
) -> CheckResult:
    """Run all dotenv-guard checks and return a structured result."""
    ignored = frozenset(ignore_keys) if ignore_keys else frozenset()
    rules = parse_example(example_path)
    issues: list[Issue] = []

    for finding in scan_example_secrets(rules):
        if finding.key in ignored:
            continue
        issues.append(
            Issue(
                severity="error",
                code="SECRET_IN_EXAMPLE",
                key=finding.key,
                message=(
                    f"Suspected secret on line {finding.line_number} ({finding.reason}). "
                    "Replace with a dummy placeholder."
                ),
                source=str(example_path),
            )
        )

    if not example_only and env_path is not None:
        env_values = parse_env(env_path)
        issues.extend(
            _check_parity(rules, env_values, str(env_path), strict=strict, ignore_keys=ignored)
        )

    return CheckResult(
        issues=issues,
        checked_keys=len(rules),
        example_path=example_path,
        env_path=None if example_only else env_path,
    )
