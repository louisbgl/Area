from typing import Any

from fastapi import APIRouter, status
from fastapi.responses import RedirectResponse

from area_server.auth.schemas import AuthorizeUrl, StartRequest
from area_server.connections.schemas import Connection
from area_server.errors import not_implemented, problems
from area_server.security import CurrentUser

router = APIRouter(tags=["connections"])

_REDIRECT: dict[int | str, dict[str, Any]] = {
    302: {
        "description": "Redirect to `redirect_uri?status=connected` or `?status=error&error=<code>`"
    }
}


@router.get("/connections", responses=problems(401), summary="Services the user connected")
async def list_connections(user: CurrentUser) -> list[Connection]:
    raise not_implemented()


@router.post(
    "/connections/{service}/start",
    responses=problems(400, 401, 404, 422),
    summary="Start the service's OAuth2 flow for the logged-in user",
)
async def start_connection(service: str, body: StartRequest, user: CurrentUser) -> AuthorizeUrl:
    raise not_implemented()


@router.get(
    "/connections/{service}/callback",
    response_class=RedirectResponse,
    status_code=status.HTTP_302_FOUND,
    responses=_REDIRECT | problems(400, 404, 422),
    summary="Service redirects here after the user consents",
)
async def connection_callback(
    service: str, state: str, code: str | None = None, error: str | None = None
) -> RedirectResponse:
    raise not_implemented()


@router.delete(
    "/connections/{service}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=problems(401, 404, 422),
    summary="Revoke and forget the service's tokens. Workflows using it are disabled.",
)
async def delete_connection(service: str, user: CurrentUser) -> None:
    raise not_implemented()
