"""Unit tests for dotenv_guard.doctor."""

import shutil
import subprocess
from pathlib import Path

import pytest

from dotenv_guard.doctor import find_duplicate_keys, run_doctor


def test_doctor_detects_missing_gitignore_and_duplicates(tmp_path: Path) -> None:
    env = tmp_path / ".env"
    example = tmp_path / ".env.example"
    secret_val = "do-not-print-secret-42"

    env.write_text(f"API_KEY={secret_val}\nAPI_KEY=other\nPORT=8000\n", encoding="utf-8")
    example.write_text("API_KEY=placeholder\nPORT=8000\n", encoding="utf-8")

    dups = find_duplicate_keys(env)
    assert dups == {"API_KEY": [1, 2]}

    res = run_doctor(tmp_path, env, example)
    by_check = {f.check: f for f in res.findings}
    assert by_check["gitignore"].severity == "error"
    assert by_check["duplicates:.env"].severity == "warning"
    assert "API_KEY" in by_check["duplicates:.env"].message
    assert secret_val not in by_check["duplicates:.env"].message
    assert by_check["duplicates:.env.example"].severity == "ok"


def test_doctor_passes_when_gitignore_covers_env(tmp_path: Path) -> None:
    (tmp_path / ".gitignore").write_text(".venv/\n.env\n", encoding="utf-8")
    env = tmp_path / ".env"
    example = tmp_path / ".env.example"
    env.write_text("PORT=8000\n", encoding="utf-8")
    example.write_text("PORT=8000\n", encoding="utf-8")

    res = run_doctor(tmp_path, env, example)
    assert not res.has_errors
    assert res.warning_count == 0


@pytest.mark.skipif(shutil.which("git") is None, reason="git not available")
def test_doctor_detects_git_tracked_env(tmp_path: Path) -> None:
    git_bin = shutil.which("git")
    assert git_bin is not None

    subprocess.run([git_bin, "init"], cwd=tmp_path, check=True, capture_output=True)
    env = tmp_path / ".env"
    example = tmp_path / ".env.example"
    env.write_text("SECRET=dummy\n", encoding="utf-8")
    example.write_text("SECRET=\n", encoding="utf-8")
    subprocess.run([git_bin, "add", ".env"], cwd=tmp_path, check=True, capture_output=True)

    res = run_doctor(tmp_path, env, example)
    by_check = {f.check: f for f in res.findings}
    assert by_check["git-tracking"].severity == "error"
    assert "git rm --cached" in by_check["git-tracking"].message
