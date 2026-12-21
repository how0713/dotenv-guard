"""Parsing helpers for .env and .env.example files."""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from dotenv import dotenv_values

_KEY_RE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=")
_TYPE_RE = re.compile(r"#\s*type\s*:\s*([A-Za-z]+)", re.IGNORECASE)
_OPTIONAL_RE = re.compile(r"#\s*optional\b", re.IGNORECASE)
_ENUM_RE = re.compile(r"#\s*enum\s*:\s*(.+)", re.IGNORECASE)
_REGEX_RE = re.compile(r"#\s*regex\s*:\s*(.+)", re.IGNORECASE)

SUPPORTED_TYPES = frozenset({"str", "int", "float", "bool", "url", "port", "email"})


@dataclass(frozen=True, slots=True)
class EnvRule:
    """Schema rule extracted from a .env.example entry."""

    key: str
    default_value: str | None
    expected_type: str | None
    optional: bool
    line_number: int
    allowed_values: tuple[str, ...] = ()
    regex_pattern: str | None = None


def parse_example(path: Path) -> list[EnvRule]:
    """Parse .env.example inline directives (# type:, # optional, # enum:, # regex:)."""
    parsed_values = dotenv_values(path)
    rules: list[EnvRule] = []
    seen: set[str] = set()

    pending_type: str | None = None
    pending_optional = False
    pending_enum: tuple[str, ...] = ()
    pending_regex: str | None = None

    for line_no, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        stripped = raw_line.strip()
        if not stripped:
            pending_type = None
            pending_optional = False
            pending_enum = ()
            pending_regex = None
            continue

        if stripped.startswith("#"):
            type_match = _TYPE_RE.search(stripped)
            if type_match:
                candidate = type_match.group(1).lower()
                if candidate in SUPPORTED_TYPES:
                    pending_type = candidate
            if _OPTIONAL_RE.search(stripped):
                pending_optional = True
            enum_match = _ENUM_RE.search(stripped)
            if enum_match:
                items = tuple(
                    part.strip() for part in enum_match.group(1).split(",") if part.strip()
                )
                if items:
                    pending_enum = items
            regex_match = _REGEX_RE.search(stripped)
            if regex_match:
                pattern_text = regex_match.group(1).strip()
                if pattern_text:
                    pending_regex = pattern_text
            continue

        key_match = _KEY_RE.match(raw_line)
        if key_match:
            key = key_match.group(1)
            if key not in seen:
                seen.add(key)
                rules.append(
                    EnvRule(
                        key=key,
                        default_value=parsed_values.get(key),
                        expected_type=pending_type,
                        optional=pending_optional,
                        line_number=line_no,
                        allowed_values=pending_enum,
                        regex_pattern=pending_regex,
                    )
                )
        pending_type = None
        pending_optional = False
        pending_enum = ()
        pending_regex = None

    return rules


def parse_env(path: Path) -> dict[str, str | None]:
    """Parse a .env file into a key-value dictionary."""
    return dict(dotenv_values(path))
