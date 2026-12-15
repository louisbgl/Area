"""Connecting third-party services: the OAuth2 flow, the stored tokens, disconnecting.

The flow (docs/API.md, "Connect a service"):

1. `start` binds a random `state` to the logged-in user, and returns the provider's URL.
2. The provider sends the browser to `callback`, which sends it on to the client.
3. The client calls `complete` with its access token. Only the user who started gets the tokens.
"""

import logging
import os
import secrets
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import httpx2
from sqlalchemy import ColumnElement, delete, func, select, true
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from area_server.auth.service import hash_token
from area_server.catalogue.registry import NodeRegistry
from area_server.connections import oauth2, schemas
from area_server.connections.models import Connection, OAuthState
from area_server.connections.oauth2 import ClientCredentials, OAuth2Config, ProviderError
from area_server.errors import ApiError
from area_server.redirects import ensure_allowed, with_params
from area_server.workflows.graph import compile_workflow, services_used
from area_server.workflows.models import Workflow
from area_server.workflows.schemas import WorkflowInput

STATE_TTL = timedelta(minutes=10)
DEFAULT_PUBLIC_URL = "http://localhost:8080"

_log = logging.getLogger(__name__)


def _invalid_state() -> ApiError:
    return ApiError(400, "invalid_state", "Unknown, expired or already used state")


def _connectable(registry: NodeRegistry, service_id: str) -> tuple[str, OAuth2Config]:
    """The registered service's own id, and its config. Code past this point uses that id,
    never the one from the URL: it can be logged safely."""
    service = registry.services.get(service_id)
    if service is None or service.oauth is None:
        raise ApiError(404, "not_found", "No service to connect with this id")
    return service.id, service.oauth


def _credentials(service_id: str) -> ClientCredentials:
    client = oauth2.credentials(service_id)
    if client is None:
        raise ApiError(503, "service_unavailable", "This service is not configured on the server")
    return client


def _callback_url(service_id: str) -> str:
    """Registered at the provider. The same one is sent at `start` and at `complete`."""
    public_url = os.getenv("PUBLIC_URL", DEFAULT_PUBLIC_URL).rstrip("/")
    return f"{public_url}/connections/{service_id}/callback"


def _live_state(state: str, service_id: str) -> tuple[ColumnElement[bool], ...]:
    """A state of this service that has not expired."""
    return (
        OAuthState.state_hash == hash_token(state),
        OAuthState.service == service_id,
        OAuthState.expires_at > func.now(),
    )


def _to_schema(row: Connection) -> schemas.Connection:
    return schemas.Connection(
        service=row.service,
        account=row.account_label,
        connected_at=row.created_at,
        status="broken" if row.broken else "connected",
    )


async def connected_services(db: AsyncSession, user_id: UUID) -> set[str]:
    """Ids of the services the user connected, e.g. `{"github"}`."""
    return set(
        await db.scalars(
            select(Connection.service).where(Connection.user_id == user_id, ~Connection.broken)
        )
    )


async def list_connections(db: AsyncSession, user_id: UUID) -> list[schemas.Connection]:
    rows = await db.scalars(
        select(Connection).where(Connection.user_id == user_id).order_by(Connection.service)
    )
    return [_to_schema(row) for row in rows]


async def start(
    db: AsyncSession, registry: NodeRegistry, user_id: UUID, service_id: str, redirect_uri: str
) -> str:
    """The provider's authorize URL, for the client to open in a browser."""
    service_id, config = _connectable(registry, service_id)
    ensure_allowed(redirect_uri)
    client = _credentials(service_id)
    state = secrets.token_urlsafe(32)
    verifier, challenge = oauth2.new_pkce()
    # Flows the user never finished: nothing else deletes them
    await db.execute(
        delete(OAuthState).where(OAuthState.user_id == user_id, OAuthState.expires_at <= func.now())
    )
    db.add(
        OAuthState(
            state_hash=hash_token(state),
            user_id=user_id,
            service=service_id,
            redirect_uri=redirect_uri,
            code_verifier=verifier,
            expires_at=datetime.now(UTC) + STATE_TTL,
        )
    )
    await db.commit()
    return oauth2.authorize_url(config, client, _callback_url(service_id), state, challenge)


async def callback(
    db: AsyncSession, service_id: str, state: str, code: str | None, error: str | None
) -> str:
    """Where to send the browser back: the client, with what it needs to call `complete`.

    Saves no token: a browser redirect doesn't say which user is at the browser.
    """
    redirect_uri = await db.scalar(
        select(OAuthState.redirect_uri).where(*_live_state(state, service_id))
    )
    if redirect_uri is None:
        raise _invalid_state()
    if error is None and code:
        return with_params(redirect_uri, state=state, code=code)
    # The user refused, or the provider failed: this flow is over
    await db.execute(delete(OAuthState).where(*_live_state(state, service_id)))
    await db.commit()
    reason = "access_denied" if error == "access_denied" else "provider_error"
    return with_params(redirect_uri, error=reason)


async def complete(
    db: AsyncSession,
    http: httpx2.AsyncClient,
    registry: NodeRegistry,
    user_id: UUID,
    service_id: str,
    state: str,
    code: str,
) -> schemas.Connection:
    """Exchanges the code and saves the tokens, for the user who started the flow only."""
    service_id, config = _connectable(registry, service_id)
    client = _credentials(service_id)
    # One statement, committed before anything can fail: a state is tried once
    started = (
        await db.execute(
            delete(OAuthState)
            .where(*_live_state(state, service_id))
            .returning(OAuthState.user_id, OAuthState.code_verifier)
        )
    ).one_or_none()
    await db.commit()
    # Another user's state: they sent this user their authorize URL (docs/API.md)
    if started is None or started.user_id != user_id:
        raise _invalid_state()

    try:
        tokens = await oauth2.exchange_code(
            http, config, client, _callback_url(service_id), code, started.code_verifier
        )
    except ProviderError as exc:
        _log.warning("%s: %s", service_id, exc)
        raise ApiError(502, "provider_error", "The service refused the connection") from None

    columns: dict[str, Any] = {
        "broken": False,
        "access_token": tokens.access_token,
        "refresh_token": tokens.refresh_token,
        "expires_at": tokens.expires_at,
        "scopes": tokens.scopes,
        "account_label": await _account(http, config, service_id, tokens.access_token),
    }
    # Connecting again replaces the tokens: the old ones may be dead
    row = await db.scalar(
        insert(Connection)
        .values(user_id=user_id, service=service_id, **columns)
        .on_conflict_do_update(
            constraint="uq_connections_user_service",
            set_=columns | {"created_at": func.now(), "updated_at": func.now()},
        )
        .returning(Connection)
    )
    await _resume_workflows(db, registry, user_id)
    await db.commit()
    assert row is not None  # noqa: S101 - an upsert always returns its row
    return _to_schema(row)


async def _account(
    http: httpx2.AsyncClient, config: OAuth2Config, service_id: str, access_token: str
) -> str | None:
    """Display only: the connection works without it."""
    if config.fetch_account is None:
        return None
    try:
        return await config.fetch_account(http, access_token)
    except ProviderError as exc:
        _log.warning("%s: account name unavailable: %s", service_id, exc)
        return None


async def disconnect(
    db: AsyncSession,
    http: httpx2.AsyncClient,
    registry: NodeRegistry,
    user_id: UUID,
    service_id: str,
) -> None:
    """Revokes the tokens at the provider when it can, deletes them, disables the
    workflows that need them."""
    row = await db.scalar(
        select(Connection).where(Connection.user_id == user_id, Connection.service == service_id)
    )
    if row is None:
        raise ApiError(404, "not_found", "Service not connected")
    await _revoke(http, registry, row)
    await db.delete(row)
    await _disable_workflows_using(db, user_id, service_id)
    await db.commit()


async def _revoke(http: httpx2.AsyncClient, registry: NodeRegistry, row: Connection) -> None:
    """Best effort: the user asked us to forget the tokens, a provider error can't stop that."""
    service = registry.services.get(row.service)
    revoke = service.oauth.revoke if service is not None and service.oauth is not None else None
    if revoke is None:
        return
    client = oauth2.credentials(row.service)
    if client is None:
        _log.warning("%s: token not revoked: service not configured", row.service)
        return
    try:
        await revoke(http, client, row.access_token)
    except ProviderError as exc:
        _log.warning("%s: token not revoked: %s", row.service, exc)


async def _disable_workflows_using(db: AsyncSession, user_id: UUID, service_id: str) -> None:
    """They can't run without the tokens. `PATCH` enables them again once it's reconnected."""
    rows = await db.scalars(select(Workflow).where(Workflow.user_id == user_id))
    for row in rows:
        graph = compile_workflow(WorkflowInput.model_validate(row.definition))
        if service_id in services_used(graph):
            row.enabled = False
            row.oauth_suspended = False


async def refresh_expired(
    db: AsyncSession,
    http: httpx2.AsyncClient,
    registry: NodeRegistry,
    user_id: UUID | None = None,
    service_id: str | None = None,
) -> None:
    """Refresh before a runner cycle. Row locks serialize rotating refresh tokens."""
    ids = list(
        await db.scalars(
            select(Connection.id)
            .where(
                ~Connection.broken,
                true() if user_id is None else Connection.user_id == user_id,
                true() if service_id is None else Connection.service == service_id,
                Connection.expires_at <= datetime.now(UTC) + timedelta(seconds=60),
            )
            .order_by(Connection.id)
        )
    )
    for connection_id in ids:
        row = await db.scalar(
            select(Connection)
            .where(Connection.id == connection_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if row is None or row.broken or row.expires_at is None:
            await db.commit()
            continue
        if row.expires_at > datetime.now(UTC) + timedelta(seconds=60):
            await db.commit()
            continue
        service = registry.services.get(row.service)
        client = oauth2.credentials(row.service)
        if service is None or service.oauth is None or client is None:
            # Server configuration may be repaired without user intervention.
            await db.commit()
            continue
        try:
            if not row.refresh_token:
                raise ProviderError("Expired token has no refresh token")
            tokens = await oauth2.refresh(
                http, service.oauth, client, row.refresh_token, row.scopes
            )
        except ProviderError as exc:
            _log.warning("%s: %s", row.service, exc)
            row.broken = True
            await _suspend_workflows(db, row.user_id, row.service)
        else:
            row.access_token = tokens.access_token
            row.refresh_token = tokens.refresh_token or row.refresh_token
            row.expires_at = tokens.expires_at
            row.scopes = tokens.scopes
        await db.commit()


async def _suspend_workflows(db: AsyncSession, user_id: UUID, service_id: str) -> None:
    rows = await db.scalars(select(Workflow).where(Workflow.user_id == user_id, Workflow.enabled))
    for workflow in rows:
        graph = compile_workflow(WorkflowInput.model_validate(workflow.definition))
        if service_id in services_used(graph):
            workflow.enabled = False
            workflow.oauth_suspended = True


async def _resume_workflows(db: AsyncSession, registry: NodeRegistry, user_id: UUID) -> None:
    available = await connected_services(db, user_id)
    rows = await db.scalars(
        select(Workflow).where(Workflow.user_id == user_id, Workflow.oauth_suspended)
    )
    for workflow in rows:
        graph = compile_workflow(WorkflowInput.model_validate(workflow.definition))
        required = {s for s in services_used(graph) if registry.services[s].auth == "oauth2"}
        if required <= available:
            workflow.enabled = True
            workflow.oauth_suspended = False
