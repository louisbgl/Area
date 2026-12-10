"""Local accounts: register, confirm the email, log in.

Passwords are hashed with argon2id. Tokens (confirmation, access, refresh) are random,
so a plain SHA-256 is enough to store them: only the hash is saved.
"""

import asyncio
import hashlib
import os
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any

from argon2 import PasswordHasher
from argon2.exceptions import VerificationError
from sqlalchemy import delete, func, select, update
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from area_server.auth.models import AuthSession, EmailConfirmation, User
from area_server.auth.schemas import TokenPair
from area_server.errors import ApiError
from area_server.mail import Mailer

CONFIRM_TTL = timedelta(hours=24)
ACCESS_TTL = timedelta(minutes=15)
REFRESH_TTL = timedelta(days=30)

_hasher = PasswordHasher()  # argon2id, RFC 9106 low-memory parameters
# Checked when the email is unknown, so that case takes as long as a wrong password
_DUMMY_HASH = _hasher.hash(secrets.token_urlsafe(16))


def _invalid_credentials() -> ApiError:
    return ApiError(401, "invalid_credentials", "Wrong email or password")


def hash_token(token: str) -> bytes:
    return hashlib.sha256(token.encode()).digest()


def _new_token() -> tuple[str, bytes]:
    token = secrets.token_urlsafe(32)
    return token, hash_token(token)


async def _password_matches(password_hash: str, password: str) -> bool:
    # Hashing takes ~100 ms of CPU: run it in a thread so other requests aren't blocked
    try:
        return await asyncio.to_thread(_hasher.verify, password_hash, password)
    except VerificationError:
        return False


async def register(db: AsyncSession, mailer: Mailer, email: str, password: str) -> User:
    user = User(
        email=email.lower(),
        password_hash=await asyncio.to_thread(_hasher.hash, password),
    )
    db.add(user)
    try:
        await db.flush()
    except IntegrityError:
        raise ApiError(409, "email_taken", "Email already used") from None

    token, token_hash = _new_token()
    db.add(
        EmailConfirmation(
            token_hash=token_hash,
            user_id=user.id,
            expires_at=datetime.now(UTC) + CONFIRM_TTL,
        )
    )
    confirm_url = os.getenv("CONFIRM_URL", "http://localhost:8081/confirm")
    # Sent before the commit: if it fails, no account is left that can never be confirmed
    try:
        await mailer.send(
            user.email,
            "Confirm your AREA account",
            f"Open this link to confirm your account:\n\n{confirm_url}?token={token}\n\n"
            f"It expires in {CONFIRM_TTL // timedelta(hours=1)} hours.",
        )
    except OSError:
        raise ApiError(
            503, "email_unavailable", "The confirmation email could not be sent"
        ) from None
    await db.commit()
    await db.refresh(user)  # loads created_at, set by the database
    return user


async def confirm(db: AsyncSession, token: str) -> None:
    # One statement: two confirms at once can't both find the token
    user_id = await db.scalar(
        delete(EmailConfirmation)
        .where(
            EmailConfirmation.token_hash == hash_token(token),
            EmailConfirmation.expires_at > func.now(),
        )
        .returning(EmailConfirmation.user_id)
    )
    if user_id is None:
        raise ApiError(400, "invalid_token", "Invalid or expired confirmation token")
    await db.execute(update(User).where(User.id == user_id).values(email_confirmed_at=func.now()))
    await db.commit()


async def login(db: AsyncSession, email: str, password: str) -> TokenPair:
    user = await db.scalar(select(User).where(User.email == email.lower()))
    if user is None:
        await _password_matches(_DUMMY_HASH, password)
        raise _invalid_credentials()
    # Password first: only someone who knows it learns that the account is unconfirmed
    if not await _password_matches(user.password_hash, password):
        raise _invalid_credentials()
    if user.email_confirmed_at is None:
        raise ApiError(403, "account_not_confirmed", "Confirm your email before logging in")
    return await create_session(db, user)


def _new_pair() -> tuple[TokenPair, dict[str, Any]]:
    """A fresh token pair, and the `auth_sessions` columns that store it."""
    access, access_hash = _new_token()
    refresh, refresh_hash = _new_token()
    now = datetime.now(UTC)
    pair = TokenPair(
        access_token=access,
        refresh_token=refresh,
        expires_in=int(ACCESS_TTL.total_seconds()),
    )
    columns = {
        "access_token_hash": access_hash,
        "refresh_token_hash": refresh_hash,
        "access_expires_at": now + ACCESS_TTL,
        "refresh_expires_at": now + REFRESH_TTL,
    }
    return pair, columns


async def create_session(db: AsyncSession, user: User) -> TokenPair:
    pair, columns = _new_pair()
    db.add(AuthSession(user_id=user.id, **columns))
    await db.commit()
    return pair


async def refresh(db: AsyncSession, refresh_token: str) -> TokenPair:
    """Rotation: the new pair overwrites the old hashes, so the old tokens stop working.

    One statement: two refreshes with the same token can't both succeed.
    """
    pair, columns = _new_pair()
    session_id = await db.scalar(
        update(AuthSession)
        .where(
            AuthSession.refresh_token_hash == hash_token(refresh_token),
            AuthSession.refresh_expires_at > func.now(),
        )
        .values(**columns)
        .returning(AuthSession.id)
    )
    if session_id is None:
        raise ApiError(401, "invalid_token", "Invalid or expired refresh token")
    await db.commit()
    return pair


async def logout(db: AsyncSession, access_token: str) -> None:
    session_id = await db.scalar(
        delete(AuthSession)
        .where(
            AuthSession.access_token_hash == hash_token(access_token),
            AuthSession.access_expires_at > func.now(),
        )
        .returning(AuthSession.id)
    )
    if session_id is None:
        raise ApiError(401, "unauthenticated", "Invalid or expired access token")
    await db.commit()
