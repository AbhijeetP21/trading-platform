"""Typed application settings.

A single Settings instance is the source of truth. All environment access
goes through it so missing or malformed values fail loudly at startup
rather than silently at runtime.
"""
from __future__ import annotations

from typing import Literal

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=True,
        extra="ignore",
    )

    # Database
    DATABASE_URL: str = Field(
        ...,
        description="asyncpg DSN, e.g. postgresql+asyncpg://user:pass@host/db",
    )

    # Redis (used from commit 5 onwards; set to a sane default)
    REDIS_URL: str = "redis://redis:6379/0"

    # Ingestion
    INGESTION_MODE: Literal["simulator", "alpaca"] = "simulator"
    ALPACA_KEY_ID: str = ""
    ALPACA_SECRET_KEY: str = ""
    ALPACA_FEED: Literal["iex", "sip"] = "iex"

    # Risk engine
    RF_RATE: float = 0.045
    RISK_LOOKBACK_DAYS: int = 30

    # Misc
    LOG_LEVEL: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    CORS_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173"

    @property
    def cors_origins_list(self) -> list[str]:
        return [o.strip() for o in self.CORS_ORIGINS.split(",") if o.strip()]


# Module-level singleton; cheap to instantiate but having one canonical
# instance simplifies imports across the package.
settings = Settings()  # type: ignore[call-arg]
