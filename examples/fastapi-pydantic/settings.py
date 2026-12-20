"""Example FastAPI settings module using pydantic-settings.

Run `envfence init --path examples/fastapi-pydantic --dry-run` to see how
`envfence` statically discovers every environment variable without importing
or executing this file.
"""

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Application configuration backed by environment variables."""

    model_config = SettingsConfigDict(env_prefix="APP_")

    env: str = "dev"
    database_url: str
    port: int = 8000
    debug: bool = Field(default=False)
    openai_api_key: str = Field(...)
