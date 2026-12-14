"""CLI integration tests for dotenv-guard."""

import json
from pathlib import Path

from typer.testing import CliRunner

from dotenv_guard import __version__
from dotenv_guard.cli import app

runner = CliRunner()


def test_version_flag() -> None:
    res = runner.invoke(app, ["--version"])
    assert res.exit_code == 0
    assert __version__ in res.stdout


def test_check_json_output_and_exit_codes(tmp_path: Path) -> None:
    example = tmp_path / ".env.example"
    env = tmp_path / ".env"

    example.write_text("# type: int\nPORT=8000\n", encoding="utf-8")
    env.write_text("PORT=8080\n", encoding="utf-8")

    ok_res = runner.invoke(
        app,
        ["check", "--example", str(example), "--env", str(env), "--json"],
    )
    assert ok_res.exit_code == 0
    payload = json.loads(ok_res.stdout)
    assert payload["ok"] is True
    assert payload["errors"] == 0

    env.write_text("PORT=abc\n", encoding="utf-8")
    fail_res = runner.invoke(
        app,
        ["check", "--example", str(example), "--env", str(env), "--json"],
    )
    assert fail_res.exit_code == 1
    fail_payload = json.loads(fail_res.stdout)
    assert fail_payload["ok"] is False
    assert fail_payload["errors"] == 1
    assert fail_payload["issues"][0]["code"] == "INVALID_TYPE"


def test_missing_file_returns_exit_code_2(tmp_path: Path) -> None:
    res = runner.invoke(
        app,
        ["check", "--example", str(tmp_path / "missing.example"), "--example-only"],
    )
    assert res.exit_code == 2
