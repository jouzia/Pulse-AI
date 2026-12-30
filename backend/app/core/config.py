from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict


PROJECT_ROOT = Path(__file__).resolve().parents[3]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=PROJECT_ROOT / ".env",
        extra="ignore",
    )

    # App
    environment: str = "development"
    api_key: str = "changeme-dev-key"
    local_prototype: bool = False
    local_retry_max_delay_seconds: float = 2.0

    # Postgres
    database_url: str = (
        "postgresql+asyncpg://pulse:pulse@localhost:5432/pulse"
    )

    @property
    def is_sqlite(self) -> bool:
        return self.database_url.startswith("sqlite")

    # Redis
    redis_url: str = "redis://localhost:6379/0"
    celery_broker_url: str = "redis://localhost:6379/1"
    celery_result_backend: str = "redis://localhost:6379/2"

    # Rate limits
    rate_limit_email_per_minute: int = 100
    rate_limit_sms_per_minute: int = 30
    rate_limit_push_per_minute: int = 200

    # Logging
    log_level: str = "INFO"

    # Real Email (SMTP) -- optional; falls back to mock-email if unset
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_username: str = ""
    smtp_password: str = ""
    smtp_from_email: str = ""
    smtp_use_tls: bool = True
    smtp_use_ssl: bool = False
    smtp_timeout_seconds: float = 10.0

    @property
    def smtp_configured(self) -> bool:
        return bool(
            self.smtp_host.strip()
            and (self.smtp_from_email.strip() or self.smtp_username.strip())
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()