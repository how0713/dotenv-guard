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


def test_diff_command_masks_values_and_supports_fail_on_diff(tmp_path: Path) -> None:
    left = tmp_path / ".env"
    right = tmp_path / ".env.staging"

    secret_val = "super-sensitive-value-999"
    left.write_text(
        f"SAME_KEY=1\nCHANGED_KEY={secret_val}\nONLY_LEFT=a\n",
        encoding="utf-8",
    )
    right.write_text(
        "SAME_KEY=1\nCHANGED_KEY=other-secret-888\nONLY_RIGHT=b\n",
        encoding="utf-8",
    )

    res = runner.invoke(app, ["diff", str(left), str(right), "--json"])
    assert res.exit_code == 0
    assert secret_val not in res.stdout
    assert "other-secret-888" not in res.stdout

    payload = json.loads(res.stdout)
    assert payload["has_differences"] is True
    assert payload["diff_count"] == 3
    statuses = {entry["key"]: entry["status"] for entry in payload["entries"]}
    assert statuses == {
        "CHANGED_KEY": "changed",
        "ONLY_LEFT": "only_left",
        "ONLY_RIGHT": "only_right",
    }

    fail_res = runner.invoke(app, ["diff", str(left), str(right), "--fail-on-diff"])
    assert fail_res.exit_code == 1
    assert secret_val not in fail_res.stdout


def test_check_uses_pyproject_config(tmp_path: Path) -> None:
    example = tmp_path / ".env.example"
    env = tmp_path / ".env"
    pyproject = tmp_path / "pyproject.toml"

    example.write_text("PORT=8000\n", encoding="utf-8")
    env.write_text("PORT=8000\nEXTRA_DEV=1\nIGNORED_VAR=2\n", encoding="utf-8")
    pyproject.write_text(
        "[tool.envfence]\n"
        f'env = "{env.as_posix()}"\n'
        f'example = "{example.as_posix()}"\n'
        "strict = true\n"
        'ignore_keys = ["IGNORED_VAR"]\n',
        encoding="utf-8",
    )

    res = runner.invoke(app, ["check", "--config", str(pyproject), "--json"])
    assert res.exit_code == 1
    payload = json.loads(res.stdout)
    assert payload["errors"] == 1
    assert payload["issues"][0]["key"] == "EXTRA_DEV"


def test_sarif_output_and_mutually_exclusive_flags(tmp_path: Path) -> None:
    example = tmp_path / ".env.example"
    env = tmp_path / ".env"

    example.write_text("# enum: dev, prod\nAPP_ENV=dev\n", encoding="utf-8")
    env.write_text("APP_ENV=invalid\n", encoding="utf-8")

    sarif_res = runner.invoke(
        app, ["check", "--example", str(example), "--env", str(env), "--sarif"]
    )
    assert sarif_res.exit_code == 1
    sarif = json.loads(sarif_res.stdout)
    assert sarif["version"] == "2.1.0"
    assert sarif["runs"][0]["tool"]["driver"]["name"] == "envfence"
    assert sarif["runs"][0]["results"][0]["ruleId"] == "INVALID_ENUM"

    conflict_res = runner.invoke(
        app, ["check", "--example", str(example), "--env", str(env), "--json", "--sarif"]
    )
    assert conflict_res.exit_code == 2


def test_doctor_cli_json_and_exit_codes(tmp_path: Path) -> None:
    (tmp_path / ".gitignore").write_text(".env\n", encoding="utf-8")
    (tmp_path / ".env").write_text("PORT=8000\n", encoding="utf-8")
    (tmp_path / ".env.example").write_text("PORT=8000\n", encoding="utf-8")

    ok_res = runner.invoke(app, ["doctor", "--path", str(tmp_path), "--json"])
    assert ok_res.exit_code == 0
    payload = json.loads(ok_res.stdout)
    assert payload["ok"] is True
    assert payload["errors"] == 0


def test_placeholder_value_in_json_and_sarif_without_leaking_value(tmp_path: Path) -> None:
    example = tmp_path / ".env.example"
    env = tmp_path / ".env"

    example.write_text("API_SECRET=default-secret-123\n", encoding="utf-8")
    env.write_text("API_SECRET=default-secret-123\n", encoding="utf-8")

    json_res = runner.invoke(
        app, ["check", "--example", str(example), "--env", str(env), "--json"]
    )
    assert json_res.exit_code == 0
    assert "default-secret-123" not in json_res.stdout
    payload = json.loads(json_res.stdout)
    assert payload["warnings"] == 1
    assert payload["issues"][0]["code"] == "PLACEHOLDER_VALUE"

    sarif_res = runner.invoke(
        app, ["check", "--example", str(example), "--env", str(env), "--strict", "--sarif"]
    )
    assert sarif_res.exit_code == 1
    assert "default-secret-123" not in sarif_res.stdout
    sarif = json.loads(sarif_res.stdout)
    assert sarif["runs"][0]["results"][0]["ruleId"] == "PLACEHOLDER_VALUE"
    assert sarif["runs"][0]["results"][0]["level"] == "error"
