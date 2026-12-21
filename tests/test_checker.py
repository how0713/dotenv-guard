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


def test_port_and_email_types(tmp_path: Path) -> None:
    example = tmp_path / ".env.example"
    env = tmp_path / ".env"

    example.write_text(
        "# type: port\nPORT=8000\n# type: email\nADMIN_EMAIL=admin@example.com\n",
        encoding="utf-8",
    )

    for valid_port in ("1", "8000", "65535"):
        env.write_text(f"PORT={valid_port}\nADMIN_EMAIL=ops@company.org\n", encoding="utf-8")
        res = run_check(example, env)
        assert not res.has_errors
        assert res.warning_count == 0

    for bad_port in ("0", "65536", "-1", "abc"):
        env.write_text(f"PORT={bad_port}\nADMIN_EMAIL=ops@company.org\n", encoding="utf-8")
        res = run_check(example, env)
        assert res.has_errors
        assert any(i.code == "INVALID_TYPE" and i.key == "PORT" for i in res.issues)

    for bad_email in ("not-an-email", "@missing.com", "a@b"):
        env.write_text(f"PORT=8080\nADMIN_EMAIL={bad_email}\n", encoding="utf-8")
        res = run_check(example, env)
        assert res.has_errors
        assert any(i.code == "INVALID_TYPE" and i.key == "ADMIN_EMAIL" for i in res.issues)


def test_regex_directive_and_invalid_rule(tmp_path: Path) -> None:
    example = tmp_path / ".env.example"
    env = tmp_path / ".env"

    example.write_text("# regex: ^v[0-9]+\\.[0-9]+$\nAPI_VERSION=v1.0\n", encoding="utf-8")
    env.write_text("API_VERSION=v2.3\n", encoding="utf-8")
    assert not run_check(example, env).has_errors

    secret_like = "super-secret-bad-version"
    env.write_text(f"API_VERSION={secret_like}\n", encoding="utf-8")
    bad_res = run_check(example, env)
    assert bad_res.has_errors
    assert bad_res.issues[0].code == "INVALID_REGEX"
    assert secret_like not in bad_res.issues[0].message

    example.write_text("# regex: [unclosed\nAPI_VERSION=v1.0\n", encoding="utf-8")
    env.write_text("API_VERSION=v1.0\n", encoding="utf-8")
    rule_err_res = run_check(example, env)
    assert rule_err_res.has_errors
    assert rule_err_res.issues[0].code == "INVALID_REGEX_RULE"


def test_placeholder_detection_and_safe_exclusions(tmp_path: Path) -> None:
    example = tmp_path / ".env.example"
    env = tmp_path / ".env"

    example.write_text(
        "PORT=8000\n"
        "DB_HOST=localhost\n"
        "BIND_IP=127.0.0.1\n"
        "STRIPE_KEY=sk_test_example\n"
        "JWT_SECRET=dev-default-secret\n"
        "API_TOKEN=\n"
        "CUSTOM_VAL=\n"
        "ANGLE_VAL=\n"
        "REPLACE_VAL=\n"
        "MASK_VAL=\n",
        encoding="utf-8",
    )
    env.write_text(
        "PORT=8000\n"
        "DB_HOST=localhost\n"
        "BIND_IP=127.0.0.1\n"
        "STRIPE_KEY=sk_test_example\n"
        "JWT_SECRET=dev-default-secret\n"
        "API_TOKEN=your_api_token_here\n"
        "CUSTOM_VAL=changeme\n"
        "ANGLE_VAL=<insert-value>\n"
        "REPLACE_VAL=replace_me\n"
        "MASK_VAL=xxxx1234\n",
        encoding="utf-8",
    )

    warn_res = run_check(example, env, strict=False)
    assert not warn_res.has_errors
    flagged = {i.key for i in warn_res.issues if i.code == "PLACEHOLDER_VALUE"}
    assert flagged == {
        "JWT_SECRET",
        "API_TOKEN",
        "CUSTOM_VAL",
        "ANGLE_VAL",
        "REPLACE_VAL",
        "MASK_VAL",
    }
    assert all(i.severity == "warning" for i in warn_res.issues if i.code == "PLACEHOLDER_VALUE")

    # Ensure raw values are never leaked in messages
    combined = " ".join(i.message for i in warn_res.issues)
    for leaked in ("dev-default-secret", "your_api_token_here", "changeme", "<insert-value>"):
        assert leaked not in combined

    strict_res = run_check(example, env, strict=True)
    assert strict_res.has_errors
    assert all(i.severity == "error" for i in strict_res.issues if i.code == "PLACEHOLDER_VALUE")
