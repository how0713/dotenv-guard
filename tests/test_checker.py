"""Unit tests for dotenv_guard.checker."""

from pathlib import Path

from dotenv_guard.checker import run_check


def test_clean_parity_and_types(tmp_path: Path) -> None:
    example = tmp_path / ".env.example"
    env = tmp_path / ".env"

    example.write_text(
        "# type: url\n"
        "DATABASE_URL=postgres://user:pass@localhost:5432/app\n\n"
        "# type: int\n"
        "PORT=8000\n\n"
        "# type: bool\n"
        "DEBUG=false\n\n"
        "# optional\n"
        "SENTRY_DSN=\n",
        encoding="utf-8",
    )
    env.write_text(
        "DATABASE_URL=https://db.internal.local/prod\nPORT=9000\nDEBUG=true\n",
        encoding="utf-8",
    )

    result = run_check(example, env)
    assert not result.has_errors
    assert result.error_count == 0
    assert result.warning_count == 0
    assert result.checked_keys == 4


def test_missing_empty_invalid_type_and_extra_keys(tmp_path: Path) -> None:
    example = tmp_path / ".env.example"
    env = tmp_path / ".env"

    example.write_text(
        "# type: int\nPORT=8000\nREQUIRED_KEY=placeholder\nAPI_BASE=https://api.example.com\n",
        encoding="utf-8",
    )
    env.write_text(
        "PORT=not-a-number\nREQUIRED_KEY=\nUNDOCUMENTED=123\n",
        encoding="utf-8",
    )

    result = run_check(example, env, strict=False)
    codes = {(issue.code, issue.severity, issue.key) for issue in result.issues}
    assert ("INVALID_TYPE", "error", "PORT") in codes
    assert ("EMPTY_VALUE", "error", "REQUIRED_KEY") in codes
    assert ("MISSING_KEY", "error", "API_BASE") in codes
    assert ("EXTRA_KEY", "warning", "UNDOCUMENTED") in codes

    strict_result = run_check(example, env, strict=True)
    strict_codes = {(issue.code, issue.severity, issue.key) for issue in strict_result.issues}
    assert ("EXTRA_KEY", "error", "UNDOCUMENTED") in strict_codes


def test_enum_inline_directive(tmp_path: Path) -> None:
    example = tmp_path / ".env.example"
    env = tmp_path / ".env"

    example.write_text("# enum: dev, staging, prod\nAPP_ENV=dev\n", encoding="utf-8")
    env.write_text("APP_ENV=staging\n", encoding="utf-8")
    ok_res = run_check(example, env)
    assert not ok_res.has_errors

    env.write_text("APP_ENV=qa\n", encoding="utf-8")
    bad_res = run_check(example, env)
    assert bad_res.has_errors
    assert bad_res.issues[0].code == "INVALID_ENUM"
    assert "dev, staging, prod" in bad_res.issues[0].message
