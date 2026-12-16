"""Unit tests for pyproject.toml configuration loading."""

from pathlib import Path

from dotenv_guard.checker import run_check
from dotenv_guard.config import load_config


def test_load_tool_envfence_config(tmp_path: Path) -> None:
    pyproject = tmp_path / "pyproject.toml"
    pyproject.write_text(
        "[tool.envfence]\n"
        'env = ".env.local"\n'
        'example = ".env.template"\n'
        "strict = true\n"
        'ignore_keys = ["LOCAL_DEBUG_ONLY", "TEMP_FLAG"]\n',
        encoding="utf-8",
    )

    cfg = load_config(pyproject)
    assert cfg.env == Path(".env.local")
    assert cfg.example == Path(".env.template")
    assert cfg.strict is True
    assert cfg.ignore_keys == frozenset({"LOCAL_DEBUG_ONLY", "TEMP_FLAG"})


def test_ignore_keys_skips_extra_and_missing(tmp_path: Path) -> None:
    example = tmp_path / ".env.example"
    env = tmp_path / ".env"

    example.write_text("APP_NAME=demo\nIGNORED_MISSING=abc\n", encoding="utf-8")
    env.write_text("APP_NAME=demo\nIGNORED_EXTRA=123\n", encoding="utf-8")

    res = run_check(
        example,
        env,
        strict=True,
        ignore_keys={"IGNORED_MISSING", "IGNORED_EXTRA"},
    )
    assert not res.has_errors
    assert res.issues == []
