"""Environment-backed application settings."""

from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Belagio Gatekeeper API"
    database_url: str = "postgresql+psycopg://gatekeeper:gatekeeper@localhost:5432/gatekeeper"
    admin_token: str
    license_signing_private_key: str

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")


@lru_cache
def get_settings() -> Settings:
    return Settings()
