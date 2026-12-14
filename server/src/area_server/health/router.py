from typing import Annotated

from fastapi import APIRouter, Depends, Request, Response, status

from area_server.catalogue.registry import RegistryDep
from area_server.db import Session
from area_server.health import service
from area_server.health.schemas import Health
from area_server.health.service import ProviderCache
from area_server.hooks.runner import Heartbeat
from area_server.http import HttpClient

router = APIRouter(tags=["health"])


def get_heartbeat(request: Request) -> Heartbeat | None:
    """The runner's heartbeat `main.py` creates at startup. `None`: the runner is disabled."""
    heartbeat: Heartbeat | None = getattr(request.app.state, "hook_heartbeat", None)
    return heartbeat


def get_provider_cache(request: Request) -> ProviderCache:
    """One cache for the whole app, created on first use. Tests override this dependency."""
    if not hasattr(request.app.state, "provider_health"):
        request.app.state.provider_health = ProviderCache()
    cache: ProviderCache = request.app.state.provider_health
    return cache


@router.get(
    "/health",
    responses={
        503: {
            "model": Health,
            "description": "A required dependency is down. Same body: a report, not an error.",
        }
    },
    summary="Which dependency is down. Public, answers in under a second.",
)
async def health(
    response: Response,
    db: Session,
    http: HttpClient,
    registry: RegistryDep,
    heartbeat: Annotated[Heartbeat | None, Depends(get_heartbeat)],
    cache: Annotated[ProviderCache, Depends(get_provider_cache)],
) -> Health:
    report = await service.health(db, http, registry, heartbeat, cache)
    if report.status == "down":
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE
    return report
