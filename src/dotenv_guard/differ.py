"""Safe key-level diffing between two .env files without revealing raw values."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from dotenv_guard.parser import parse_env

DiffStatus = Literal["only_left", "only_right", "changed", "same"]


@dataclass(frozen=True, slots=True)
class DiffEntry:
    """Comparison status for a single key (never stores raw secret values)."""

    key: str
    status: DiffStatus


@dataclass(frozen=True, slots=True)
class DiffResult:
    """Aggregated safe diff result between two env files."""

    left_path: Path
    right_path: Path
    entries: list[DiffEntry]

    @property
    def has_differences(self) -> bool:
        return any(entry.status != "same" for entry in self.entries)

    @property
    def diff_count(self) -> int:
        return sum(1 for entry in self.entries if entry.status != "same")


def diff_env_files(
    left_path: Path,
    right_path: Path,
    *,
    ignore_keys: frozenset[str] | set[str] | None = None,
) -> DiffResult:
    """Compare two env files by key presence and value equality without exposing values."""
    ignored = frozenset(ignore_keys) if ignore_keys else frozenset()
    left = parse_env(left_path)
    right = parse_env(right_path)

    all_keys = sorted((set(left) | set(right)) - ignored)
    entries: list[DiffEntry] = []

    for key in all_keys:
        in_left = key in left
        in_right = key in right
        if in_left and not in_right:
            status: DiffStatus = "only_left"
        elif in_right and not in_left:
            status = "only_right"
        elif (left[key] or "") != (right[key] or ""):
            status = "changed"
        else:
            status = "same"
        entries.append(DiffEntry(key=key, status=status))

    return DiffResult(left_path=left_path, right_path=right_path, entries=entries)
