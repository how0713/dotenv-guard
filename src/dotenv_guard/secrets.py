"""Detect accidentally committed secrets in .env.example files."""

from __future__ import annotations

import math
import re
from collections import Counter
from dataclasses import dataclass

from dotenv_guard.parser import EnvRule

_SECRET_PATTERNS: tuple[tuple[str, re.Pattern[str]], ...] = (
    ("Anthropic API key pattern", re.compile(r"^sk-ant-[A-Za-z0-9_-]{20,}$")),
    ("OpenAI API key pattern", re.compile(r"^sk-(?:proj-)?[A-Za-z0-9_-]{20,}$")),
    ("Stripe live secret key pattern", re.compile(r"^(?:sk|rk)_live_[A-Za-z0-9]{16,}$")),
    ("Hugging Face access token pattern", re.compile(r"^hf_[A-Za-z0-9]{20,}$")),
    ("GitHub token pattern", re.compile(r"^(?:ghp|gho|ghu|ghs|ghr)_[A-Za-z0-9]{20,}$")),
    ("GitHub fine-grained PAT pattern", re.compile(r"^github_pat_[A-Za-z0-9_]{20,}$")),
    ("AWS access key ID pattern", re.compile(r"^AKIA[0-9A-Z]{16}$")),
    ("Slack token pattern", re.compile(r"^xox[baprs]-[A-Za-z0-9-]{10,}$")),
    ("Google API key pattern", re.compile(r"^AIza[0-9A-Za-z_-]{35}$")),
    ("Private key header", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY-----")),
)

_PLACEHOLDER_MARKERS = (
    "example",
    "placeholder",
    "changeme",
    "change_me",
    "your_",
    "your-",
    "replace_me",
    "dummy",
    "sample",
    "test_",
    "localhost",
    "127.0.0.1",
    "xxxx",
)

_ENV_PLACEHOLDER_MARKERS = (
    "changeme",
    "change_me",
    "your_",
    "your-",
    "replace_me",
    "replace-me",
    "placeholder",
    "xxxx",
)

_LOCAL_SAFE_MARKERS = (
    "localhost",
    "127.0.0.1",
    "sk_test_",
)

_SENSITIVE_KEY_HINTS = ("SECRET", "TOKEN", "KEY", "PASSWORD", "PASSWD", "CREDENTIAL", "AUTH")


@dataclass(frozen=True, slots=True)
class SecretFinding:
    """A suspected secret found in an example file (never stores raw secret values)."""

    key: str
    reason: str
    line_number: int


def _shannon_entropy(value: str) -> float:
    if not value:
        return 0.0
    counts = Counter(value)
    length = len(value)
    return -sum((count / length) * math.log2(count / length) for count in counts.values())


def _looks_like_placeholder(value: str) -> bool:
    lowered = value.lower().strip()
    if not lowered:
        return True
    if lowered.startswith("<") and lowered.endswith(">"):
        return True
    if lowered.startswith("${") and lowered.endswith("}"):
        return True
    return any(marker in lowered for marker in _PLACEHOLDER_MARKERS)


def scan_example_secrets(rules: list[EnvRule]) -> list[SecretFinding]:
    """Scan .env.example rules for values that look like real secrets."""
    findings: list[SecretFinding] = []

    for rule in rules:
        value = (rule.default_value or "").strip()
        if not value or _looks_like_placeholder(value):
            continue

        matched_reason: str | None = None
        for reason, pattern in _SECRET_PATTERNS:
            if pattern.search(value):
                matched_reason = reason
                break

        if matched_reason is None:
            is_sensitive_key = any(hint in rule.key.upper() for hint in _SENSITIVE_KEY_HINTS)
            if (
                is_sensitive_key
                and len(value) >= 24
                and "://" not in value
                and _shannon_entropy(value) >= 4.0
            ):
                matched_reason = "High-entropy value in sensitive variable"

        if matched_reason is not None:
            findings.append(
                SecretFinding(
                    key=rule.key,
                    reason=matched_reason,
                    line_number=rule.line_number,
                )
            )

    return findings


def detect_placeholder_value(
    key: str,
    value: str,
    example_default: str | None = None,
) -> str | None:
    """Detect unreplaced placeholder values in a .env file without returning the raw value."""
    stripped = value.strip()
    lowered = stripped.lower()
    if not lowered:
        return None

    if any(safe in lowered for safe in _LOCAL_SAFE_MARKERS):
        return None

    if lowered.startswith("<") and lowered.endswith(">") and len(lowered) > 2:
        return "Value looks like an unreplaced angle-bracket placeholder"

    if any(marker in lowered for marker in _ENV_PLACEHOLDER_MARKERS):
        return "Value looks like an unreplaced placeholder"

    is_sensitive_key = any(hint in key.upper() for hint in _SENSITIVE_KEY_HINTS)
    if (
        is_sensitive_key
        and example_default is not None
        and example_default.strip()
        and stripped == example_default.strip()
    ):
        return "Sensitive key reuses the non-empty default value from the example file"

    return None
