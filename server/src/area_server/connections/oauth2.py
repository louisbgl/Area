"""The generic OAuth2 authorization code flow, with PKCE (RFC 6749, RFC 7636).

A service plugs in with an `OAuth2Config` on its `ServiceDefinition`. Its client id and
secret come from `<SERVICE>_CLIENT_ID` and `<SERVICE>_CLIENT_SECRET`, never from code.
"""

import base64
import hashlib
import os
import secrets
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta

import httpx2
from pydantic import BaseModel, Field, ValidationError


class ProviderError(Exception):
    """The provider refused a request or answered something unexpected.
    The message is safe to log: it never contains a token or a secret."""


@dataclass(frozen=True)
class ClientCredentials:
    client_id: str
    client_secret: str


FetchAccount = Callable[[httpx2.AsyncClient, str], Awaitable[str | None]]
"""Gets the account name shown as "connected as ...", from an access token."""

Revoke = Callable[[httpx2.AsyncClient, ClientCredentials, str], Awaitable[None]]
"""Revokes an access token at the provider. Raises `ProviderError` if it can't."""


@dataclass(frozen=True)
class OAuth2Config:
    authorize_url: str
    token_url: str
    scopes: tuple[str, ...]
    """The narrowest that work: users see them on the consent screen."""
    revoke: Revoke | None = None
    """`None` if the provider has no way to revoke a token."""
    fetch_account: FetchAccount | None = None
    authorize_params: Mapping[str, str] = field(default_factory=dict)
    """Provider-specific additions to the authorize URL. Google only grants a refresh token
    with `access_type=offline`, and only on the first consent unless `prompt=consent`."""


@dataclass(frozen=True)
class TokenSet:
    access_token: str
    refresh_token: str | None
    expires_at: datetime | None
    scopes: str
    """Space-separated, as RFC 6749 sends them."""


class _TokenResponse(BaseModel):
    access_token: str = Field(min_length=1)
    refresh_token: str | None = None
    expires_in: int | None = None
    scope: str | None = None


def credentials(service_id: str) -> ClientCredentials | None:
    """The server's client id and secret for this service, or `None` if not configured."""
    prefix = service_id.upper()
    client_id = os.getenv(f"{prefix}_CLIENT_ID")
    client_secret = os.getenv(f"{prefix}_CLIENT_SECRET")
    if not client_id or not client_secret:
        return None
    return ClientCredentials(client_id, client_secret)


def new_pkce() -> tuple[str, str]:
    """A PKCE verifier, kept by the server, and its S256 challenge, sent to the provider."""
    verifier = secrets.token_urlsafe(48)
    digest = hashlib.sha256(verifier.encode()).digest()
    challenge = base64.urlsafe_b64encode(digest).rstrip(b"=").decode()
    return verifier, challenge


def authorize_url(
    config: OAuth2Config,
    client: ClientCredentials,
    callback_url: str,
    state: str,
    code_challenge: str,
) -> str:
    params = {
        **config.authorize_params,
        "response_type": "code",
        "client_id": client.client_id,
        "redirect_uri": callback_url,
        "state": state,
        "code_challenge": code_challenge,
        "code_challenge_method": "S256",
    }
    # No scope at all is how some providers (GitHub) say "public data only"
    if config.scopes:
        params["scope"] = " ".join(config.scopes)
    return str(httpx2.URL(config.authorize_url).copy_merge_params(params))


async def exchange_code(
    http: httpx2.AsyncClient,
    config: OAuth2Config,
    client: ClientCredentials,
    callback_url: str,
    code: str,
    code_verifier: str,
) -> TokenSet:
    try:
        response = await http.post(
            config.token_url,
            data={
                "grant_type": "authorization_code",
                "code": code,
                "redirect_uri": callback_url,
                "client_id": client.client_id,
                "client_secret": client.client_secret,
                "code_verifier": code_verifier,
            },
            # GitHub answers form-encoded without it
            headers={"Accept": "application/json"},
        )
    except httpx2.HTTPError as exc:
        raise ProviderError(f"Token endpoint unreachable: {type(exc).__name__}") from None
    if response.is_error:
        raise ProviderError(f"Token endpoint refused the code: {response.status_code}")
    return _tokens(response, " ".join(config.scopes))


def _tokens(response: httpx2.Response, scopes: str) -> TokenSet:
    try:
        # Some providers (GitHub) answer 200 with an `error` field: no access_token then
        tokens = _TokenResponse.model_validate_json(response.content)
    except ValidationError:
        raise ProviderError("Token endpoint sent an unexpected response") from None
    # RFC 6749 lets the provider leave it out when it granted what was asked.
    # GitHub separates scopes with commas, not spaces.
    granted = tokens.scope if tokens.scope is not None else scopes
    return TokenSet(
        access_token=tokens.access_token,
        refresh_token=tokens.refresh_token,
        expires_at=(
            datetime.now(UTC) + timedelta(seconds=tokens.expires_in)
            if tokens.expires_in is not None
            else None
        ),
        scopes=" ".join(granted.replace(",", " ").split()),
    )


def rfc7009(revoke_url: str) -> Revoke:
    """Revocation as RFC 7009 defines it. Use it when the provider follows the standard."""

    async def revoke(http: httpx2.AsyncClient, client: ClientCredentials, token: str) -> None:
        try:
            response = await http.post(
                revoke_url,
                data={"token": token, "token_type_hint": "access_token"},
                auth=(client.client_id, client.client_secret),
            )
        except httpx2.HTTPError as exc:
            raise ProviderError(f"Revocation endpoint unreachable: {type(exc).__name__}") from None
        if response.is_error:
            raise ProviderError(f"Revocation refused: {response.status_code}")

    return revoke


async def refresh(
    http: httpx2.AsyncClient,
    config: OAuth2Config,
    client: ClientCredentials,
    refresh_token: str,
    scopes: str,
) -> TokenSet:
    """Refresh a grant; omitted scopes and refresh token retain their previous values."""
    try:
        response = await http.post(
            config.token_url,
            data={
                "grant_type": "refresh_token",
                "refresh_token": refresh_token,
                "client_id": client.client_id,
                "client_secret": client.client_secret,
            },
            headers={"Accept": "application/json"},
        )
    except httpx2.HTTPError as exc:
        raise ProviderError(f"Token endpoint unreachable: {type(exc).__name__}") from None
    if response.is_error:
        raise ProviderError(f"Token refresh refused: {response.status_code}")
    return _tokens(response, scopes)
