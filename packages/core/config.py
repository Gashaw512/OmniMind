from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_prefix="OMNIMIND_", env_file=".env", extra="ignore")

    environment: str = "development"
    database_url: str = "postgresql+psycopg://omnimind:omnimind@localhost:5432/omnimind"
    bootstrap_api_key: str = ""
    cors_origins: list[str] = []


@lru_cache
def get_settings() -> Settings:
    return Settings()
