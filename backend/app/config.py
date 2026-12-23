"""Centralized configuration for BLIP backend."""

from functools import lru_cache
from pathlib import Path
from typing import List

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict

PROJECT_ROOT = Path(__file__).resolve().parents[2]
BACKEND_ROOT = Path(__file__).resolve().parents[1]
FRONTEND_DIR = PROJECT_ROOT / "frontend"


class Settings(BaseSettings):
    """Application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=(str(PROJECT_ROOT / ".env"), str(BACKEND_ROOT / ".env")),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "BLIP - Privacy-First Android Screen Guidance Assistant"
    app_env: str = "development"
    host: str = "0.0.0.0"
    port: int = 8000
    log_level: str = "INFO"

    # Security & Session
    session_secret_key: str = Field(default="dev-ephemeral-secret-change-in-prod")
    session_ttl_seconds: int = Field(default=1800, ge=60, le=86400)
    max_frame_bytes: int = Field(default=2 * 1024 * 1024, ge=1024, le=10 * 1024 * 1024)
    rate_limit_requests_per_minute: int = Field(default=120, ge=10, le=2000)
    allowed_origins: str = "http://localhost:8000,http://127.0.0.1:8000"

    # AI Provider
    ai_provider: str = "gemini"
    gemini_api_key: str = ""
    gemini_model: str = "gemini-3.5-flash-lite"
    gemini_fallback_model: str = "gemini-3.1-flash-lite"
    ai_timeout_seconds: float = Field(default=15.0, ge=1.0, le=60.0)

    # Privacy & OCR
    ocr_timeout_seconds: float = Field(default=3.0, ge=0.5, le=15.0)
    tesseract_cmd: str = ""
    privacy_fail_closed: bool = True
    privacy_min_confidence: float = Field(default=0.25, ge=0.0, le=1.0)

    # Cleanup
    cleanup_interval_seconds: int = Field(default=60, ge=10, le=3600)

    @property
    def cors_origins(self) -> List[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
