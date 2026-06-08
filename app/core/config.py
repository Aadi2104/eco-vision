"""
app/core/config.py
──────────────────
Centralised application settings loaded from environment variables / .env file.
Uses pydantic-settings so every value is validated and typed at startup.
"""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All tuneable knobs for the application.

    Values are read (in priority order) from:
      1. Real environment variables
      2. A `.env` file in the project root
      3. The defaults defined here
    """

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Application ───────────────────────────────────────────────────────────
    APP_NAME: str = "Oxy-Carbon Mapper"
    APP_VERSION: str = "1.0.0"
    APP_ENV: str = Field(default="development", pattern="^(development|production|test)$")
    DEBUG: bool = True
    SECRET_KEY: str = "change_me_to_a_random_256_bit_secret"

    # ── Server ────────────────────────────────────────────────────────────────
    HOST: str = "0.0.0.0"
    PORT: int = 8000

    # ── Database ──────────────────────────────────────────────────────────────
    DATABASE_URL: str = "sqlite:///./oxy_carbon.db"

    # ── Storage ───────────────────────────────────────────────────────────────
    UPLOAD_DIR: str = "uploads"
    REPORTS_DIR: str = "reports"
    MAX_UPLOAD_SIZE_MB: int = 500

    # ── Video Processing ──────────────────────────────────────────────────────
    FRAME_EXTRACT_FPS: float = 1.0
    MAX_FRAMES: int = 100

    # ── PlantNet ──────────────────────────────────────────────────────────────
    PLANTNET_API_KEY: str = ""
    PLANTNET_API_URL: str = "https://my-api.plantnet.org/v2/identify/all"

    # ── Logging ───────────────────────────────────────────────────────────────
    LOG_LEVEL: str = "INFO"
    LOG_FILE: str = "logs/app.log"

    # ── Derived helpers (not env-settable) ───────────────────────────────────
    @property
    def upload_path(self) -> Path:
        return Path(self.UPLOAD_DIR)

    @property
    def reports_path(self) -> Path:
        return Path(self.REPORTS_DIR)

    @property
    def max_upload_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    @property
    def is_production(self) -> bool:
        return self.APP_ENV == "production"

    # ── Validators ───────────────────────────────────────────────────────────
    @field_validator("LOG_LEVEL")
    @classmethod
    def validate_log_level(cls, v: str) -> str:
        allowed = {"DEBUG", "INFO", "WARNING", "ERROR", "CRITICAL"}
        upper = v.upper()
        if upper not in allowed:
            raise ValueError(f"LOG_LEVEL must be one of {allowed}")
        return upper


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return the singleton Settings instance (cached after first call)."""
    return Settings()
