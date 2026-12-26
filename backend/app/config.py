"""Application configuration loaded from environment variables."""

from __future__ import annotations

from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Runtime settings for StayHub backend."""

    DATABASE_URL: str = "postgresql+asyncpg://stayhub:stayhub@localhost:5432/stayhub"
    JWT_SECRET: str = "stayhub-dev-secret-change-me-in-production-32"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440
    CORS_ORIGINS: str = "http://localhost:5173"
    ENVIRONMENT: str = "development"
    # Architecture doc also uses APP_ENV; kept as an optional alias.
    APP_ENV: str | None = None
    SEED_ON_START: bool = False

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("CORS_ORIGINS", mode="before")
    @classmethod
    def _normalize_cors_origins(cls, value: object) -> object:
        if isinstance(value, (list, tuple)):
            return ",".join(str(item).strip() for item in value if str(item).strip())
        return value

    @property
    def cors_origins_list(self) -> list[str]:
        """Parse comma-separated CORS origins into a clean list."""
        return [item.strip() for item in self.CORS_ORIGINS.split(",") if item.strip()]

    @property
    def cors_origins(self) -> list[str]:
        """Alias for the parsed CORS origins list."""
        return self.cors_origins_list

    @property
    def environment(self) -> str:
        """Effective environment name."""
        return self.APP_ENV or self.ENVIRONMENT


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
