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
    # Optional bearer token for every API call except /health. Empty = no token (local only).
    api_token: str = Field(default="", repr=False)
    # Host headers the API answers to. Blocks DNS rebinding from web pages.
    allowed_hosts: str = "localhost,127.0.0.1,backend"

    # Data retention: logs, AI usage records and read notifications older than this are purged.
    retention_days: int = Field(default=90, ge=1, le=3650)

    # AI assistant. Leave the key empty to disable AI features.
    anthropic_api_key: str = Field(default="", repr=False)
    anthropic_model: str = "claude-opus-5-5"
    ai_timeout_seconds: float = 60.0

    # Browser assistant (Playwright). Only hosts listed here can be opened. The default allows
    # only the bundled local test site. Add a real platform's host only after you have checked
    # that its terms allow this kind of assistance.
    browser_enabled: bool = True
    browser_allowed_hosts: str = "localhost,127.0.0.1"
    browser_executable_path: str = ""  # empty: Playwright's own Chromium
    browser_headless: bool = True
    browser_max_sessions: int = Field(default=2, ge=1, le=8)
    browser_nav_timeout_seconds: float = Field(default=20.0, gt=0)
    browser_nav_retries: int = Field(default=2, ge=0, le=5)
    browser_approval_timeout_seconds: float = Field(default=900.0, gt=0)
    browser_run_timeout_seconds: float = Field(default=3600.0, gt=0)

    # Workflow scheduler. Off by default: jobs still run when you press Run now.
    scheduler_enabled: bool = False
    scheduler_tick_seconds: int = Field(default=30, ge=5, le=3600)
    scheduler_workers: int = Field(default=2, ge=1, le=8)

    @property
    def browser_hosts(self) -> list[str]:
        return [h.strip().lower() for h in self.browser_allowed_hosts.split(",") if h.strip()]

    @property
    def trusted_hosts(self) -> list[str]:
        hosts = [h.strip() for h in self.allowed_hosts.split(",") if h.strip()]
        return [*hosts, "testserver"] if self.app_env == "test" else hosts

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.frontend_url.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()
