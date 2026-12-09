"""Application configuration using Pydantic Settings."""

from typing import Any
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # General
    PROJECT_NAME: str = "URL Shortener"
    VERSION: str = "0.1.0"
    APP_ENV: str = "development"
    DEBUG: bool = False
    HOST: str = "0.0.0.0"
    PORT: int = 8000
    BASE_URL: str = "http://localhost:8000"

    @field_validator("DEBUG", mode="before")
    @classmethod
    def parse_debug(cls, v: Any) -> bool:
        if isinstance(v, bool):
            return v
        if isinstance(v, str):
            return v.strip().lower() in {"1", "true", "yes", "debug", "on"}
        return bool(v)

    # Database (PostgreSQL)
    DATABASE_URL: str = "postgresql+asyncpg://postgres:postgres@localhost:5432/url_shortener"
    DB_POOL_SIZE: int = 20
    DB_MAX_OVERFLOW: int = 10
    DB_POOL_TIMEOUT: int = 30
    DB_STATEMENT_CACHE_SIZE: int | None = None
    DB_ECHO: bool = False
    HEALTH_CHECK_TIMEOUT_SECONDS: float = 2.0

    # Cache (Redis)
    REDIS_URL: str = "redis://localhost:6379/0"
    REDIS_CLUSTER_MODE: bool = False
    CACHE_DEFAULT_TTL: int = 86400  # 24 hours
    CACHE_NEGATIVE_TTL: int = 60    # 1 minute

    # Rate Limiting
    RATE_LIMIT_ENABLED: bool = True
    RATE_LIMIT_REQUESTS: int = 100
    RATE_LIMIT_WINDOW_SECONDS: int = 60

    # Analytics
    ENABLE_EMBEDDED_WORKER: bool = True
    ANALYTICS_STREAM_NAME: str = "url_shortener:click_events"
    ANALYTICS_STREAM_MAXLEN: int = 100000
    ANALYTICS_CONSUMER_GROUP: str = "analytics_group"


settings = Settings()
