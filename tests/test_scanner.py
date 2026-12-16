"""Unit tests for dotenv_guard.scanner."""

from pathlib import Path

from dotenv_guard.scanner import merge_example_file, render_example_content, scan_python_files


def test_scans_os_getenv_environ_and_ignores_venv(tmp_path: Path) -> None:
    app_py = tmp_path / "app.py"
    app_py.write_text(
        "import os\n"
        "from os import getenv\n\n"
        "DB_URL = os.environ['DATABASE_URL']\n"
        "PORT = os.getenv('PORT', 8000)\n"
        "DEBUG = os.environ.get('DEBUG', default=False)\n"
        "API_KEY = getenv('API_KEY')\n",
        encoding="utf-8",
    )

    ignored_dir = tmp_path / ".venv" / "lib"
    ignored_dir.mkdir(parents=True)
    (ignored_dir / "ignored.py").write_text(
        "import os\nX = os.getenv('SHOULD_BE_IGNORED')\n",
        encoding="utf-8",
    )

    found = {item.key: item for item in scan_python_files(tmp_path)}
    assert set(found) == {"API_KEY", "DATABASE_URL", "DEBUG", "PORT"}
    assert found["DATABASE_URL"].optional is False
    assert found["API_KEY"].optional is False
    assert found["PORT"].optional is True
    assert found["PORT"].default_value == "8000"
    assert found["DEBUG"].optional is True
    assert found["DEBUG"].default_value == "false"


def test_render_and_merge_preserves_existing_comments(tmp_path: Path) -> None:
    src = tmp_path / "service.py"
    src.write_text(
        "import os\na = os.environ['DATABASE_URL']\nb = os.getenv('CACHE_TTL', 60)\n",
        encoding="utf-8",
    )
    vars_found = scan_python_files(tmp_path)

    rendered = render_example_content(vars_found)
    assert "DATABASE_URL=" in rendered
    assert "# optional\nCACHE_TTL=60" in rendered

    example = tmp_path / ".env.example"
    example.write_text(
        "# Existing custom header\n# type: url\nDATABASE_URL=postgres://localhost/app\n",
        encoding="utf-8",
    )

    merged, added = merge_example_file(example, vars_found)
    assert [item.key for item in added] == ["CACHE_TTL"]
    assert "# Existing custom header" in merged
    assert "# type: url" in merged
    assert "# Added by envfence init" in merged
    assert "CACHE_TTL=60" in merged


def test_scans_pydantic_base_settings_with_prefix(tmp_path: Path) -> None:
    settings_py = tmp_path / "settings.py"
    settings_py.write_text(
        "from typing import ClassVar\n"
        "from pydantic import Field\n"
        "from pydantic_settings import BaseSettings, SettingsConfigDict\n\n"
        "class AppSettings(BaseSettings):\n"
        "    model_config = SettingsConfigDict(env_prefix='APP_')\n"
        "    INTERNAL: ClassVar[str] = 'skip'\n"
        "    database_url: str\n"
        "    port: int = 8000\n"
        "    debug: bool = Field(default=False)\n"
        "    api_token: str = Field(...)\n",
        encoding="utf-8",
    )

    found = {item.key: item for item in scan_python_files(tmp_path)}
    assert set(found) == {"APP_DATABASE_URL", "APP_PORT", "APP_DEBUG", "APP_API_TOKEN"}
    assert found["APP_DATABASE_URL"].optional is False
    assert found["APP_API_TOKEN"].optional is False
    assert found["APP_PORT"].optional is True
    assert found["APP_PORT"].default_value == "8000"
    assert found["APP_DEBUG"].optional is True
    assert found["APP_DEBUG"].default_value == "false"
