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


def test_init_dry_run_create_and_merge(tmp_path: Path) -> None:
    src = tmp_path / "main.py"
    src.write_text(
        "import os\nDB = os.environ['DATABASE_URL']\nPORT = os.getenv('PORT', 8000)\n",
        encoding="utf-8",
    )
    output = tmp_path / ".env.example"

    dry_res = runner.invoke(
        app,
        ["init", "--path", str(tmp_path), "--output", str(output), "--dry-run"],
    )
    assert dry_res.exit_code == 0
    assert not output.exists()

    create_res = runner.invoke(
        app,
        ["init", "--path", str(tmp_path), "--output", str(output)],
    )
    assert create_res.exit_code == 0
    assert output.exists()
    content = output.read_text(encoding="utf-8")
    assert "DATABASE_URL=" in content
    assert "PORT=8000" in content

    # Refuses to overwrite without --force or --merge
    exists_res = runner.invoke(
        app,
        ["init", "--path", str(tmp_path), "--output", str(output)],
    )
    assert exists_res.exit_code == 1

    # Add a new env var and merge cleanly
    src.write_text(
        "import os\n"
        "DB = os.environ['DATABASE_URL']\n"
        "PORT = os.getenv('PORT', 8000)\n"
        "TOKEN = os.environ['API_TOKEN']\n",
        encoding="utf-8",
    )
    merge_res = runner.invoke(
        app,
        ["init", "--path", str(tmp_path), "--output", str(output), "--merge"],
    )
    assert merge_res.exit_code == 0
    merged_content = output.read_text(encoding="utf-8")
    assert "API_TOKEN=" in merged_content
    assert "PORT=8000" in merged_content
