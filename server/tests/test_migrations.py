from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from testcontainers.community.postgres import PostgresContainer

ALEMBIC_INI = Path(__file__).parents[1] / "alembic.ini"


def test_migrations_match_models(monkeypatch: pytest.MonkeyPatch) -> None:
    """An empty database, once migrated, has the schema the models describe."""
    with PostgresContainer("postgres:17", driver="asyncpg") as pg:
        monkeypatch.setenv("DATABASE_URL", pg.get_connection_url())
        config = Config(ALEMBIC_INI)
        command.upgrade(config, "head")
        command.check(config)  # fails if the models differ from the migrations
        with pytest.raises(RuntimeError, match="cannot be downgraded"):
            command.downgrade(config, "base")


def test_existing_plaintext_tokens_are_encrypted_and_rotated(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import asyncio
    import os

    from cryptography.fernet import Fernet, InvalidToken
    from support import sql

    from area_server.connections.crypto import rotate_tokens, token_cipher

    with PostgresContainer("postgres:17", driver="asyncpg") as pg:
        url = pg.get_connection_url()
        monkeypatch.setenv("DATABASE_URL", url)
        config = Config(ALEMBIC_INI)
        command.upgrade(config, "47b12b9c0d12")
        sql(
            url,
            "INSERT INTO users (id, email, password_hash) "
            "VALUES ('0190f2b0-0000-7000-8000-000000000001', 'test@example.com', 'unused')",
        )
        sql(
            url,
            "INSERT INTO connections (id, user_id, service, access_token, refresh_token, scopes) "
            "SELECT gen_random_uuid(), id, 'hub', 'legacy-access', 'legacy-refresh', '' FROM users",
        )
        assert sql(url, "SELECT access_token, refresh_token FROM connections") == [
            ("legacy-access", "legacy-refresh")
        ]
        command.upgrade(config, "head")
        ((access, refresh),) = sql(url, "SELECT access_token, refresh_token FROM connections")
        assert access != "legacy-access" and refresh != "legacy-refresh"
        old_cipher = token_cipher()
        assert old_cipher.decrypt(access.encode()) == b"legacy-access"
        assert old_cipher.decrypt(refresh.encode()) == b"legacy-refresh"
        new_key = Fernet.generate_key().decode()
        monkeypatch.setenv(
            "TOKEN_ENCRYPTION_KEYS", f"{new_key},{os.environ['TOKEN_ENCRYPTION_KEYS']}"
        )
        asyncio.run(rotate_tokens())
        monkeypatch.setenv("TOKEN_ENCRYPTION_KEYS", new_key)
        ((access, refresh),) = sql(url, "SELECT access_token, refresh_token FROM connections")
        assert token_cipher().decrypt(access.encode()) == b"legacy-access"
        assert token_cipher().decrypt(refresh.encode()) == b"legacy-refresh"
        with pytest.raises(InvalidToken):
            old_cipher.decrypt(access.encode())
