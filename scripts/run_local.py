"""Prepare a local development environment once, then run the API."""

import base64
import os
import secrets
import subprocess
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.migration import MigrationContext
from alembic.script import ScriptDirectory
from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from sqlalchemy import create_engine

from belagio_gatekeeper_api.core.config import normalize_database_url

PROJECT_ROOT = Path(__file__).resolve().parents[1]
ENV_PATH = PROJECT_ROOT / ".env"
ENV_EXAMPLE_PATH = PROJECT_ROOT / ".env.example"
ALEMBIC_CONFIG_PATH = PROJECT_ROOT / "alembic.ini"
DEFAULT_DATABASE_URL = "sqlite:///./belagio_gatekeeper.db"


def create_local_environment() -> None:
    if ENV_PATH.exists():
        return

    database_url = os.environ.get("DATABASE_URL")
    if not database_url:
        database_url = input(
            "Database URL (press Enter to use local SQLite): "
        ).strip() or DEFAULT_DATABASE_URL
    database_url = normalize_database_url(database_url)

    private_key = Ed25519PrivateKey.generate()
    private_key_pem = private_key.private_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PrivateFormat.PKCS8,
        encryption_algorithm=serialization.NoEncryption(),
    )
    public_key_pem = private_key.public_key().public_bytes(
        encoding=serialization.Encoding.PEM,
        format=serialization.PublicFormat.SubjectPublicKeyInfo,
    )

    env_content = ENV_EXAMPLE_PATH.read_text(encoding="utf-8")
    replacements = {
        "DATABASE_URL=sqlite:///./belagio_gatekeeper.db": f"DATABASE_URL={database_url}",
        "ADMIN_TOKEN=replace-with-a-long-random-secret": f"ADMIN_TOKEN={secrets.token_urlsafe(48)}",
        "LICENSE_SIGNING_PRIVATE_KEY_BASE64=replace-with-base64-encoded-private-key": (
            "LICENSE_SIGNING_PRIVATE_KEY_BASE64="
            + base64.b64encode(private_key_pem).decode("ascii")
        ),
        "LICENSE_SIGNING_PUBLIC_KEY_BASE64=replace-with-base64-encoded-public-key": (
            "LICENSE_SIGNING_PUBLIC_KEY_BASE64="
            + base64.b64encode(public_key_pem).decode("ascii")
        ),
    }
    for placeholder, value in replacements.items():
        env_content = env_content.replace(placeholder, value)
    ENV_PATH.write_text(env_content, encoding="utf-8")
    print("Created .env with an admin token and license signing keys.")


def apply_pending_migrations() -> None:
    sys.path.insert(0, str(PROJECT_ROOT / "src"))
    from belagio_gatekeeper_api.core.config import get_settings

    alembic_config = Config(str(ALEMBIC_CONFIG_PATH))
    migration_scripts = ScriptDirectory.from_config(alembic_config)
    expected_revision = migration_scripts.get_current_head()
    engine = create_engine(get_settings().database_url, pool_pre_ping=True)
    try:
        with engine.connect() as connection:
            current_revision = MigrationContext.configure(connection).get_current_revision()
    finally:
        engine.dispose()

    if current_revision != expected_revision:
        print("Applying pending database migrations...")
        command.upgrade(alembic_config, "head")
    else:
        print("Database is already up to date.")


def run_api() -> None:
    os.chdir(PROJECT_ROOT)
    raise SystemExit(
        subprocess.call(
            [sys.executable, "-m", "uvicorn", "belagio_gatekeeper_api.main:app", "--reload"]
        )
    )


def main() -> None:
    os.chdir(PROJECT_ROOT)
    create_local_environment()
    apply_pending_migrations()
    run_api()


if __name__ == "__main__":
    main()
