from datetime import datetime

from sqlalchemy import UniqueConstraint, false
from sqlalchemy.orm import Mapped, mapped_column

from area_server.connections.crypto import EncryptedToken
from area_server.db import Base, CreatedAt, UpdatedAt, UserFk, UuidPk


class OAuthState(Base):
    __tablename__ = "oauth_states"

    state_hash: Mapped[bytes] = mapped_column(primary_key=True)
    user_id: Mapped[UserFk]
    service: Mapped[str]
    redirect_uri: Mapped[str]
    code_verifier: Mapped[str]
    expires_at: Mapped[datetime]


class Connection(Base):
    __tablename__ = "connections"
    __table_args__ = (UniqueConstraint("user_id", "service", name="uq_connections_user_service"),)

    id: Mapped[UuidPk]
    user_id: Mapped[UserFk]
    service: Mapped[str]
    access_token: Mapped[str] = mapped_column(EncryptedToken())
    refresh_token: Mapped[str | None] = mapped_column(EncryptedToken())
    expires_at: Mapped[datetime | None]
    broken: Mapped[bool] = mapped_column(server_default=false())
    scopes: Mapped[str]
    account_label: Mapped[str | None]
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]
