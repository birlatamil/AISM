"""
AISM — Centralised configuration loaded from .env
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


_ENV_FILE = Path(__file__).resolve().parent.parent / ".env"


class Settings(BaseSettings):
    """All runtime configuration for the AISM platform."""

    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Twilio ────────────────────────────────
    twilio_account_sid: str = ""
    twilio_auth_token: str = ""
    twilio_phone_number: str = ""

    # ── Ollama ────────────────────────────────
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "mistral"
    ollama_timeout: int = 60

    # ── Server ────────────────────────────────
    host: str = "0.0.0.0"
    port: int = 8000
    debug: bool = False

    # ── Database ──────────────────────────────
    database_url: str = "sqlite+aiosqlite:///./aism.db"

    # ── Rate Limiting ─────────────────────────
    rate_limit_max_requests: int = 10
    rate_limit_window_seconds: int = 60

    # ── SMS ───────────────────────────────────
    sms_max_length: int = 160
    sms_max_segments: int = 3

    # ── Logging ───────────────────────────────
    log_level: str = "INFO"

    @property
    def db_path(self) -> str:
        """Extract the raw file path from the database URL."""
        return self.database_url.replace("sqlite+aiosqlite:///", "")


@lru_cache()
def get_settings() -> Settings:
    """Return a cached Settings instance (reads .env once)."""
    return Settings()
