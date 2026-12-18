"""Repository and .env hygiene checks for `envfence doctor`."""

from __future__ import annotations

import re
import shutil
import subprocess
from collections import defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

DoctorSeverity = Literal["ok", "warning", "error"]

_KEY_RE = re.compile(r"^\s*(?:export\s+)?([A-Za-z_][A-Za-z0-9_]*)\s*=")


@dataclass(frozen=True, slots=True)
class DoctorFinding:
    """Single check outcome produced by `envfence doctor` (never stores raw secret values)."""

    severity: DoctorSeverity
    check: str
    message: str


@dataclass(frozen=True, slots=True)
class DoctorResult:
    """Aggregated result of `envfence doctor`."""

    root: Path
    findings: list[DoctorFinding]

    @property
    def error_count(self) -> int:
        return sum(1 for item in self.findings if item.severity == "error")

    @property
    def warning_count(self) -> int:
        return sum(1 for item in self.findings if item.severity == "warning")

    @property
    def has_errors(self) -> bool:
        return self.error_count > 0


def _gitignore_covers_env(gitignore_path: Path, env_name: str) -> bool:
    if not gitignore_path.exists() or not gitignore_path.is_file():
        return False
    patterns = {
        line.strip().lstrip("/")
        for line in gitignore_path.read_text(encoding="utf-8", errors="ignore").splitlines()
        if line.strip() and not line.strip().startswith("#")
    }
    return bool(patterns & {env_name, f"{env_name}*", ".env", ".env*", "*.env"})


def _check_gitignore(root: Path, env_path: Path) -> DoctorFinding:
    gitignore = root / ".gitignore"
    env_name = env_path.name
    if not gitignore.exists():
        severity: DoctorSeverity = "error" if env_path.exists() else "warning"
        return DoctorFinding(
            severity=severity,
            check="gitignore",
            message=f"No .gitignore found. Add '{env_name}' to avoid committing secrets.",
        )

    if _gitignore_covers_env(gitignore, env_name):
        return DoctorFinding(
            severity="ok",
            check="gitignore",
            message=f".gitignore ignores '{env_name}'.",
        )

    severity = "error" if env_path.exists() else "warning"
    return DoctorFinding(
        severity=severity,
        check="gitignore",
        message=f".gitignore does not appear to ignore '{env_name}'. Add it before committing.",
    )


def _is_git_repo(git_bin: str, root: Path) -> bool:
    proc = subprocess.run(
        [git_bin, "rev-parse", "--is-inside-work-tree"],
        cwd=root,
        capture_output=True,
        text=True,
        check=False,
        timeout=5,
    )
    return proc.returncode == 0 and proc.stdout.strip() == "true"


def _check_git_tracking(root: Path, env_path: Path) -> DoctorFinding:
    git_bin = shutil.which("git")
    if git_bin is None:
        return DoctorFinding(
            severity="ok",
            check="git-tracking",
            message="git executable not found; skipped tracked-file check.",
        )

    if not _is_git_repo(git_bin, root):
        return DoctorFinding(
            severity="ok",
            check="git-tracking",
            message="Directory is not a Git repository; skipped tracked-file check.",
        )

    candidates = [env_path]
    env_local = root / ".env.local"
    if env_local.exists() and env_local.resolve() != env_path.resolve():
        candidates.append(env_local)

    tracked: list[str] = []
    for candidate in candidates:
        try:
            rel = candidate.resolve().relative_to(root.resolve()).as_posix()
        except ValueError:
            continue
        proc = subprocess.run(
            [git_bin, "ls-files", "--error-unmatch", rel],
            cwd=root,
            capture_output=True,
            text=True,
            check=False,
            timeout=5,
        )
        if proc.returncode == 0:
            tracked.append(rel)

    if tracked:
        joined = ", ".join(tracked)
        return DoctorFinding(
            severity="error",
            check="git-tracking",
            message=(
                f"Sensitive env file is tracked by Git: {joined}. "
                f"Run `git rm --cached {tracked[0]}` and rotate exposed secrets."
            ),
        )

    return DoctorFinding(
        severity="ok",
        check="git-tracking",
        message=f"'{env_path.name}' is not tracked by Git.",
    )


def find_duplicate_keys(path: Path) -> dict[str, list[int]]:
    """Return mapping of duplicate env variable names to their 1-based line numbers."""
    occurrences: dict[str, list[int]] = defaultdict(list)
    for line_no, raw_line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        match = _KEY_RE.match(raw_line)
        if match:
            occurrences[match.group(1)].append(line_no)
    return {key: lines for key, lines in sorted(occurrences.items()) if len(lines) > 1}


def _check_duplicates(path: Path, label: str) -> DoctorFinding:
    if not path.exists() or not path.is_file():
        return DoctorFinding(
            severity="ok",
            check=f"duplicates:{label}",
            message=f"{label} not found; skipped duplicate-key check.",
        )

    dups = find_duplicate_keys(path)
    if not dups:
        return DoctorFinding(
            severity="ok",
            check=f"duplicates:{label}",
            message=f"No duplicate keys found in {label}.",
        )

    summary = "; ".join(f"{k} (lines {', '.join(map(str, lines))})" for k, lines in dups.items())
    return DoctorFinding(
        severity="warning",
        check=f"duplicates:{label}",
        message=f"Duplicate keys in {label}: {summary}.",
    )


def run_doctor(root: Path, env_path: Path, example_path: Path) -> DoctorResult:
    """Run all hygiene checks for a repository and return DoctorResult."""
    findings = [
        _check_gitignore(root, env_path),
        _check_git_tracking(root, env_path),
        _check_duplicates(env_path, env_path.name),
        _check_duplicates(example_path, example_path.name),
    ]
    return DoctorResult(root=root, findings=findings)
