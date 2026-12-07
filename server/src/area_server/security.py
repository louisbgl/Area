from typing import Annotated

from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from area_server.auth.schemas import User
from area_server.errors import ApiError, not_implemented

_bearer = HTTPBearer(
    auto_error=False,
    description="Opaque access token returned by `/auth/login`, `/auth/refresh` "
    "or `/auth/oidc/exchange`.",
)


async def current_user(
    credentials: Annotated[HTTPAuthorizationCredentials | None, Depends(_bearer)],
) -> User:
    if credentials is None:
        raise ApiError(401, "unauthenticated", "Missing access token")
    raise not_implemented()


CurrentUser = Annotated[User, Depends(current_user)]
