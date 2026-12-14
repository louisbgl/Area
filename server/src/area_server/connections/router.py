from typing import Any

from fastapi import APIRouter, status
from fastapi.responses import RedirectResponse

from area_server.auth.schemas import AuthorizeUrl, StartRequest
from area_server.catalogue.registry import RegistryDep
from area_server.connections import service as connections
from area_server.connections.schemas import CompleteRequest, Connection
from area_server.db import Session
from area_server.errors import problems
from area_server.http import HttpClient
from area_server.security import CurrentUser

router = APIRouter(tags=["connections"])

_REDIRECT: dict[int | str, dict[str, Any]] = {
    302: {
        "description": "Redirect to `redirect_uri?state=...&code=...`, "
        "or `redirect_uri?error=access_denied|provider_error`"
    }
}


@router.get("/connections", responses=problems(401), summary="Services the user connected")
async def list_connections(user: CurrentUser, db: Session) -> list[Connection]:
    return await connections.list_connections(db, user.id)


@router.post(
    "/connections/{service}/start",
    responses=problems(400, 401, 404, 422, 503),
    summary="Start the service's OAuth2 flow for the logged-in user",
)
async def start_connection(
    service: str, body: StartRequest, user: CurrentUser, db: Session, registry: RegistryDep
) -> AuthorizeUrl:
    url = await connections.start(db, registry, user.id, service, body.redirect_uri)
    return AuthorizeUrl(authorize_url=url)


@router.get(
    "/connections/{service}/callback",
    response_class=RedirectResponse,
    status_code=status.HTTP_302_FOUND,
    responses=_REDIRECT | problems(400, 422),
    summary="Service redirects here after the user consents. Sends the browser to the client.",
)
async def connection_callback(
    service: str, state: str, db: Session, code: str | None = None, error: str | None = None
) -> RedirectResponse:
    url = await connections.callback(db, service, state, code, error)
    return RedirectResponse(url, status_code=status.HTTP_302_FOUND)


@router.post(
    "/connections/{service}/complete",
    responses=problems(400, 401, 404, 422, 502, 503),
    summary="Finish the flow with the `state` and `code` the callback sent back",
)
async def complete_connection(
    service: str,
    body: CompleteRequest,
    user: CurrentUser,
    db: Session,
    http: HttpClient,
    registry: RegistryDep,
) -> Connection:
    return await connections.complete(db, http, registry, user.id, service, body.state, body.code)


@router.delete(
    "/connections/{service}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=problems(401, 404, 422),
    summary="Revoke and forget the service's tokens. Workflows using it are disabled.",
)
async def delete_connection(
    service: str, user: CurrentUser, db: Session, http: HttpClient, registry: RegistryDep
) -> None:
    await connections.disconnect(db, http, registry, user.id, service)
