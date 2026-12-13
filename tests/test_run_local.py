"""Tests for first-run local environment setup."""

import base64
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cryptography.hazmat.primitives import serialization
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

from belagio_gatekeeper_api.core.config import Settings
from scripts import run_local


class CreateLocalEnvironmentTests(unittest.TestCase):
    def setUp(self) -> None:
        self.temporary_directory = tempfile.TemporaryDirectory()
        self.addCleanup(self.temporary_directory.cleanup)
        self.env_path = Path(self.temporary_directory.name) / ".env"

    def test_creates_env_with_database_url_and_matching_signing_keys(self) -> None:
        with (
            patch.object(run_local, "ENV_PATH", self.env_path),
            patch.object(run_local, "ENV_EXAMPLE_PATH", Path(".env.example")),
            patch.dict(os.environ, {}, clear=True),
            patch("builtins.input", return_value=""),
        ):
            run_local.create_local_environment()

        values = dict(
            line.split("=", maxsplit=1)
            for line in self.env_path.read_text(encoding="utf-8").splitlines()
        )
        self.assertEqual(values["DATABASE_URL"], run_local.DEFAULT_DATABASE_URL)
        self.assertGreaterEqual(len(values["ADMIN_TOKEN"]), 40)

        private_key_pem = base64.b64decode(values["LICENSE_SIGNING_PRIVATE_KEY_BASE64"])
        public_key_pem = base64.b64decode(values["LICENSE_SIGNING_PUBLIC_KEY_BASE64"])
        private_key = serialization.load_pem_private_key(private_key_pem, password=None)
        self.assertIsInstance(private_key, Ed25519PrivateKey)
        expected_public_key = private_key.public_key().public_bytes(
            encoding=serialization.Encoding.PEM,
            format=serialization.PublicFormat.SubjectPublicKeyInfo,
        )
        self.assertEqual(public_key_pem, expected_public_key)

    def test_normalizes_postgres_url_for_psycopg(self) -> None:
        with (
            patch.object(run_local, "ENV_PATH", self.env_path),
            patch.object(run_local, "ENV_EXAMPLE_PATH", Path(".env.example")),
            patch.dict(os.environ, {}, clear=True),
            patch("builtins.input", return_value="postgresql://user:password@host/db"),
        ):
            run_local.create_local_environment()

        env_content = self.env_path.read_text(encoding="utf-8")
        self.assertIn("DATABASE_URL=postgresql+psycopg://user:password@host/db", env_content)

    def test_settings_normalizes_database_url_from_environment(self) -> None:
        settings = Settings(
            database_url="postgres://user:password@host/db",
            admin_token="test-token",
            license_signing_private_key_base64="unused-in-this-test",
        )

        self.assertEqual(settings.database_url, "postgresql+psycopg://user:password@host/db")

    def test_keeps_existing_env_without_prompting_or_rotating_keys(self) -> None:
        self.env_path.write_text("ADMIN_TOKEN=existing-token\n", encoding="utf-8")

        with (
            patch.object(run_local, "ENV_PATH", self.env_path),
            patch("builtins.input", side_effect=AssertionError("unexpected setup prompt")),
        ):
            run_local.create_local_environment()

        self.assertEqual(self.env_path.read_text(encoding="utf-8"), "ADMIN_TOKEN=existing-token\n")


if __name__ == "__main__":
    unittest.main()
