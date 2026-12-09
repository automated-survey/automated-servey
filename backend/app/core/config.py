"""Environment-based application settings."""

from functools import lru_cache
from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_name: str = "SurveyHub"
    app_env: Literal["development", "test", "production"] = "development"
    app_debug: bool = False
    app_version: str = "0.1.0"

    frontend_url: str = "http://localhost:3000"

    database_url: str = "postgresql+psycopg://surveyhub:change_me@localhost:5432/surveyhub"
    database_echo: bool = False

    log_level: str = "INFO"
    log_json: bool = True

    secret_key: str = Field(default="change_me", repr=False)

    # AI assistant. Leave the key empty to disable AI features.
    anthropic_api_key: str = Field(default="", repr=False)
    anthropic_model: str = "claude-opus-5-5"
    ai_timeout_seconds: float = 60.0

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.frontend_url.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
