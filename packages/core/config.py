from functools import lru_cache

from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="OMNIMIND_", env_file=".env", extra="ignore")

    environment: str = "development"
    database_url: str = (
        "postgresql+psycopg://omnimind_runtime:runtime-local-only@localhost:5432/omnimind"
    )
    bootstrap_database_url: str = ""
    migration_database_url: str = ""
    worker_database_url: str = ""
    bootstrap_api_key: str = ""
    api_key_pepper: str = ""
    user_identity_providers: str = ""
    user_identity_allow_http_in_development: bool = False
    redis_url: str = "redis://localhost:6379/0"
    rate_limit_requests: int = 120
    rate_limit_window_seconds: int = 60
    cors_origins: list[str] = []
    storage_path: str = ".omnimind-data"
    max_upload_bytes: int = 25 * 1024 * 1024
    ingestion_max_attempts: int = 5
    ingestion_lease_seconds: int = 300
    ingestion_poll_interval_seconds: float = 1.0

    @model_validator(mode="after")
    def validate_security_settings(self) -> "Settings":
        if self.environment != "development":
            if len(self.api_key_pepper.encode()) < 32:
                raise ValueError("OMNIMIND_API_KEY_PEPPER must contain at least 32 random bytes")
            if len(self.bootstrap_api_key.encode()) < 32:
                raise ValueError("OMNIMIND_BOOTSTRAP_API_KEY must contain at least 32 random bytes")
            if not self.bootstrap_database_url:
                raise ValueError("OMNIMIND_BOOTSTRAP_DATABASE_URL is required outside development")
            if not self.redis_url:
                raise ValueError("OMNIMIND_REDIS_URL is required outside development")
            if self.user_identity_allow_http_in_development:
                raise ValueError(
                    "OMNIMIND_USER_IDENTITY_ALLOW_HTTP_IN_DEVELOPMENT is development-only"
                )
        if self.rate_limit_requests < 1 or self.rate_limit_window_seconds < 1:
            raise ValueError("Rate limit values must be positive")
        if self.max_upload_bytes < 1:
            raise ValueError("Upload size limit must be positive")
        if self.ingestion_max_attempts < 1:
            raise ValueError("Ingestion retry limit must be positive")
        if not 30 <= self.ingestion_lease_seconds <= 3600:
            raise ValueError("Ingestion lease must be between 30 and 3600 seconds")
        if not 0.1 <= self.ingestion_poll_interval_seconds <= 60:
            raise ValueError("Ingestion polling interval must be between 0.1 and 60 seconds")
        return self


@lru_cache
def get_settings() -> Settings:
    return Settings()
