"""Central configuration using pydantic-settings."""

from __future__ import annotations

from pathlib import Path
from typing import Optional

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=BASE_DIR / ".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── Database ──────────────────────────────────────────────────────────────
    database_url: str = Field(
        default="postgresql+asyncpg://hpid:hpid@localhost:5432/hpid",
        alias="DATABASE_URL",
    )
    database_url_sync: str = Field(
        default="postgresql://hpid:hpid@localhost:5432/hpid",
        alias="DATABASE_URL_SYNC",
    )

    # ── Redis ─────────────────────────────────────────────────────────────────
    redis_url: str = Field(default="redis://localhost:6379/0", alias="REDIS_URL")

    # ── Object storage (S3-compatible) ────────────────────────────────────────
    storage_backend: str = Field(default="local", alias="STORAGE_BACKEND")  # local | s3 | r2
    s3_bucket: str = Field(default="hpid-documents", alias="S3_BUCKET")
    s3_region: str = Field(default="us-east-1", alias="S3_REGION")
    s3_endpoint_url: Optional[str] = Field(default=None, alias="S3_ENDPOINT_URL")
    aws_access_key_id: Optional[str] = Field(default=None, alias="AWS_ACCESS_KEY_ID")
    aws_secret_access_key: Optional[str] = Field(default=None, alias="AWS_SECRET_ACCESS_KEY")
    local_documents_root: Path = Field(
        default=BASE_DIR / "documents", alias="LOCAL_DOCUMENTS_ROOT"
    )

    # ── AI providers ──────────────────────────────────────────────────────────
    gemini_api_key: Optional[str] = Field(default=None, alias="GEMINI_API_KEY")
    gemini_model: str = Field(default="gemini-2.5-flash", alias="GEMINI_MODEL")
    anthropic_api_key: Optional[str] = Field(default=None, alias="ANTHROPIC_API_KEY")

    # ── Crawler ───────────────────────────────────────────────────────────────
    crawler_concurrency: int = Field(default=4, alias="CRAWLER_CONCURRENCY")
    crawler_delay: float = Field(default=1.5, alias="CRAWLER_DELAY")
    crawler_user_agent: str = Field(
        default="HPIDBot/1.0 (+https://github.com/mesgaran-lab/broomrape-gdd-calculator)",
        alias="CRAWLER_USER_AGENT",
    )
    crawler_timeout: int = Field(default=30, alias="CRAWLER_TIMEOUT")

    # ── API ───────────────────────────────────────────────────────────────────
    api_host: str = Field(default="0.0.0.0", alias="API_HOST")
    api_port: int = Field(default=8000, alias="API_PORT")
    api_debug: bool = Field(default=False, alias="API_DEBUG")
    api_cors_origins: list[str] = Field(
        default=["http://localhost:3000", "http://localhost:8000"],
        alias="API_CORS_ORIGINS",
    )

    # ── Scheduling ────────────────────────────────────────────────────────────
    crawl_schedule_cron: str = Field(default="0 2 * * 0", alias="CRAWL_SCHEDULE_CRON")  # weekly

    # ── Logging ───────────────────────────────────────────────────────────────
    log_level: str = Field(default="INFO", alias="LOG_LEVEL")


settings = Settings()
