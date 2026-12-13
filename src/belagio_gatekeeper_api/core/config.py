"""Environment-backed application settings."""

import base64
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def normalize_database_url(database_url: str) -> str:
    if database_url.startswith("postgresql://"):
        return database_url.replace("postgresql://", "postgresql+psycopg://", 1)
    if database_url.startswith("postgres://"):
        return database_url.replace("postgres://", "postgresql+psycopg://", 1)
    return database_url


class Settings(BaseSettings):
    app_name: str = "Belagio Gatekeeper API"
    database_url: str = "sqlite:///./belagio_gatekeeper.db"
    admin_token: str
    license_signing_private_key_base64: str

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    @field_validator("database_url")
    @classmethod
    def normalize_postgresql_driver(cls, database_url: str) -> str:
        return normalize_database_url(database_url)

    def read_license_signing_private_key(self) -> str:
        return base64.b64decode(self.license_signing_private_key_base64).decode("utf-8")


@lru_cache
def get_settings() -> Settings:
    return Settings()
