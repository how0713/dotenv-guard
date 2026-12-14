"""Unit tests for dotenv_guard.secrets."""

from pathlib import Path

from dotenv_guard.checker import run_check
from dotenv_guard.parser import parse_example
from dotenv_guard.secrets import scan_example_secrets


def test_placeholders_are_allowed(tmp_path: Path) -> None:
    example = tmp_path / ".env.example"
    example.write_text(
        "OPENAI_API_KEY=your_openai_api_key_here\n"
        "GITHUB_TOKEN=<replace_with_token>\n"
        "SECRET_KEY=changeme\n"
        "DATABASE_URL=postgres://user:pass@localhost:5432/app\n",
        encoding="utf-8",
    )

    findings = scan_example_secrets(parse_example(example))
    assert findings == []


def test_detects_token_patterns_without_leaking_value(tmp_path: Path) -> None:
    fake_openai = "sk-" + "A1b2C3d4E5f6G7h8I9j0K1l2M3n4"
    fake_gh = "ghp_" + "9z8Y7x6W5v4U3t2S1r0Q9p8O7n6M"

    example = tmp_path / ".env.example"
    example.write_text(
        f"OPENAI_API_KEY={fake_openai}\nGITHUB_TOKEN={fake_gh}\n",
        encoding="utf-8",
    )

    result = run_check(example, example_only=True)
    assert result.has_errors
    assert result.error_count == 2
    assert {issue.key for issue in result.issues} == {"OPENAI_API_KEY", "GITHUB_TOKEN"}

    for issue in result.issues:
        assert fake_openai not in issue.message
        assert fake_gh not in issue.message
