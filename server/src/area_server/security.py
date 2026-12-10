from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy import func, select

from area_server.auth.models import AuthSession, User
from area_server.auth.service import hash_token
from area_server.db import Session
from area_server.errors import ApiError

_bearer = HTTPBearer(
    auto_error=False,
    description="Opaque access token returned by `/auth/login`, `/auth/refresh` "
    "or `/auth/oidc/exchange`.",
)


async def access_token(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> str:
    if credentials is None:
        raise ApiError(401, "unauthenticated", "Missing access token")
    return credentials.credentials


AccessToken = Annotated[str, Depends(access_token)]


async def current_user(token: AccessToken, db: Session) -> User:
    """The owner of a live session with this access token. One query per request."""
    user = await db.scalar(
        select(User)
        .join(AuthSession, AuthSession.user_id == User.id)
        .where(
            AuthSession.access_token_hash == hash_token(token),
            AuthSession.access_expires_at > func.now(),
        )
    )
    if user is None:
        raise ApiError(401, "unauthenticated", "Invalid or expired access token")
    return user


CurrentUser = Annotated[User, Depends(current_user)]
