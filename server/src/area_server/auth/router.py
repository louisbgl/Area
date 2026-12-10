from typing import Any

from fastapi import APIRouter, status
from fastapi.responses import RedirectResponse

from area_server.auth import models, service
from area_server.auth.schemas import (
    AuthorizeUrl,
    ConfirmRequest,
    Credentials,
    ExchangeRequest,
    RefreshRequest,
    StartRequest,
    TokenPair,
    User,
)
from area_server.db import Session
from area_server.errors import not_implemented, problems
from area_server.mail import MailerDep
from area_server.security import AccessToken, CurrentUser

router = APIRouter(tags=["auth"])


def _public(user: models.User) -> User:
    return User(
        id=user.id,
        email=user.email,
        confirmed=user.email_confirmed_at is not None,
        created_at=user.created_at,
    )


_REDIRECT: dict[int | str, dict[str, Any]] = {
    302: {"description": "Redirect to the client's `redirect_uri`"}
}


@router.post(
    "/auth/register",
    status_code=status.HTTP_201_CREATED,
    responses=problems(409, 422, 503),
    summary="Create a local account and send the confirmation email",
)
async def register(body: Credentials, db: Session, mailer: MailerDep) -> User:
    user = await service.register(db, mailer, body.email, body.password.get_secret_value())
    return _public(user)


@router.post(
    "/auth/confirm",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=problems(400, 422),
    summary="Confirm an account with the emailed token",
)
async def confirm(body: ConfirmRequest, db: Session) -> None:
    await service.confirm(db, body.token)


@router.post(
    "/auth/login",
    responses=problems(401, 403, 422),
    summary="Log in with email and password",
)
async def login(body: Credentials, db: Session) -> TokenPair:
    return await service.login(db, body.email, body.password.get_secret_value())


@router.post(
    "/auth/refresh",
    responses=problems(401, 422),
    summary="Trade a refresh token for a new pair (the old one is revoked)",
)
async def refresh(body: RefreshRequest, db: Session) -> TokenPair:
    return await service.refresh(db, body.refresh_token)


@router.post(
    "/auth/logout",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=problems(401),
    summary="Revoke the current session",
)
async def logout(token: AccessToken, db: Session) -> None:
    await service.logout(db, token)


@router.get("/me", responses=problems(401), summary="The logged-in user")
async def me(user: CurrentUser) -> User:
    return _public(user)


@router.post(
    "/auth/oidc/{provider}/start",
    responses=problems(400, 404, 422),
    summary="Start an OIDC login",
)
async def oidc_start(provider: str, body: StartRequest) -> AuthorizeUrl:
    raise not_implemented()


@router.get(
    "/auth/oidc/{provider}/callback",
    response_class=RedirectResponse,
    status_code=status.HTTP_302_FOUND,
    responses=_REDIRECT | problems(400, 404, 422),
    summary="Provider redirects here. Redirects to `redirect_uri?code=...` or `?error=...`",
)
async def oidc_callback(
    provider: str, state: str, code: str | None = None, error: str | None = None
) -> RedirectResponse:
    raise not_implemented()


@router.post(
    "/auth/oidc/exchange",
    responses=problems(400, 422),
    summary="Trade the one-time code from the OIDC redirect for tokens",
)
async def oidc_exchange(body: ExchangeRequest) -> TokenPair:
    raise not_implemented()
