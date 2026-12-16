"""Authenticated encryption for persisted OAuth tokens, never for Area session hashes."""

import asyncio
import os

from cryptography.fernet import Fernet, InvalidToken, MultiFernet
from sqlalchemy import String, text
from sqlalchemy.engine import Dialect
from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy.types import TypeDecorator


def token_cipher() -> MultiFernet:
    """The first key encrypts; the remaining keys only read older data."""
    keys = os.getenv("TOKEN_ENCRYPTION_KEYS", "")
    try:
        return MultiFernet([Fernet(key.strip()) for key in keys.split(",")])
    except ValueError, TypeError:
        raise ValueError("TOKEN_ENCRYPTION_KEYS must contain Fernet keys") from None


class EncryptedToken(TypeDecorator[str]):
    impl = String
    cache_ok = True

    def process_bind_param(self, value: str | None, dialect: Dialect) -> str | None:
        return token_cipher().encrypt(value.encode()).decode() if value is not None else None

    def process_result_value(self, value: str | None, dialect: Dialect) -> str | None:
        if value is None:
            return None
        try:
            return token_cipher().decrypt(value.encode()).decode()
        except InvalidToken:
            raise ValueError("Stored OAuth token failed authentication") from None


async def rotate_tokens() -> None:
    """Re-encrypt every stored token with the first configured key, atomically."""
    cipher = token_cipher()
    engine = create_async_engine(os.environ["DATABASE_URL"], hide_parameters=True)
    try:
        async with engine.begin() as conn:
            rows = await conn.execute(
                text("SELECT id, access_token, refresh_token FROM connections FOR UPDATE")
            )
            for row in rows:
                await conn.execute(
                    text(
                        "UPDATE connections SET access_token = :access, refresh_token = :refresh "
                        "WHERE id = :id"
                    ),
                    {
                        "id": row.id,
                        "access": cipher.rotate(row.access_token.encode()).decode(),
                        "refresh": (
                            cipher.rotate(row.refresh_token.encode()).decode()
                            if row.refresh_token is not None
                            else None
                        ),
                    },
                )
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(rotate_tokens())
