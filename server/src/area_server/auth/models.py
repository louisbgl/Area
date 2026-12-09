from datetime import datetime

from sqlalchemy import CheckConstraint, String
from sqlalchemy.orm import Mapped, mapped_column

from area_server.db import Base, CreatedAt, UserFk, UuidPk


class User(Base):
    __tablename__ = "users"
    __table_args__ = (CheckConstraint("email = lower(email)", name="email_lowercase"),)

    id: Mapped[UuidPk]
    email: Mapped[str] = mapped_column(String(320), unique=True)
    password_hash: Mapped[str]
    email_confirmed_at: Mapped[datetime | None]
    created_at: Mapped[CreatedAt]


class EmailConfirmation(Base):
    __tablename__ = "email_confirmations"

    token_hash: Mapped[bytes] = mapped_column(primary_key=True)
    user_id: Mapped[UserFk]
    expires_at: Mapped[datetime]


class AuthSession(Base):
    __tablename__ = "auth_sessions"

    id: Mapped[UuidPk]
    user_id: Mapped[UserFk]
    access_token_hash: Mapped[bytes] = mapped_column(unique=True)
    refresh_token_hash: Mapped[bytes] = mapped_column(unique=True)
    access_expires_at: Mapped[datetime]
    refresh_expires_at: Mapped[datetime]
    created_at: Mapped[CreatedAt]
