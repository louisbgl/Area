"""What `/health` checks: the database, the hook runner, and each OAuth2 provider.

Every check runs at the same time, with its own timeout, so the answer comes in under a
second even when a dependency hangs. A check reports a short error code, never a message:
the endpoint is public.
"""

import asyncio
import time
from collections.abc import Awaitable

import httpx2
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from area_server.catalogue.registry import NodeRegistry, ServiceDefinition
from area_server.connections import oauth2
from area_server.health.schemas import Check, Health, OverallStatus
from area_server.hooks.runner import Heartbeat

CHECK_TIMEOUT = 0.8
"""Seconds. Leaves room under the one-second answer for the rest of the request."""
PROVIDER_TTL = 30.0
"""Seconds a provider's result is reused. Without it, anyone calling this public route
would make the server call GitHub as often as they like."""


class _ProbeFailed(Exception):
    def __init__(self, code: str) -> None:
        self.code = code


class ProviderCache:
    """Recent provider results, by service id."""

    def __init__(self, ttl: float = PROVIDER_TTL) -> None:
        self.ttl = ttl
        self._checks: dict[str, tuple[float, Check]] = {}

    def get(self, service_id: str) -> Check | None:
        cached = self._checks.get(service_id)
        if cached is None or time.monotonic() - cached[0] > self.ttl:
            return None
        return cached[1]

    def put(self, service_id: str, check: Check) -> None:
        self._checks[service_id] = (time.monotonic(), check)


async def _probe(probe: Awaitable[None], required: bool) -> Check:
    start = time.perf_counter()
    try:
        await asyncio.wait_for(probe, CHECK_TIMEOUT)
    except TimeoutError:
        return Check(status="down", required=required, error="timeout")
    except _ProbeFailed as exc:
        return Check(status="down", required=required, error=exc.code)
    # A health check must report the failure, whatever it is, never fail itself
    except Exception:
        return Check(status="down", required=required, error="unreachable")
    latency_ms = round((time.perf_counter() - start) * 1000)
    return Check(status="up", required=required, latency_ms=latency_ms)


async def _select_one(db: AsyncSession) -> None:
    await db.execute(text("SELECT 1"))


async def _reach(http: httpx2.AsyncClient, url: str) -> None:
    """Any answer but a server error means the provider is there."""
    response = await http.head(url)
    if response.status_code >= 500:
        raise _ProbeFailed(f"http_{response.status_code}")


def _hook_runner(heartbeat: Heartbeat | None) -> Check:
    if heartbeat is None:
        return Check(status="disabled", required=True)
    if heartbeat.is_stale():
        return Check(status="down", required=True, error="stale")
    return Check(status="up", required=True)


async def _provider(
    http: httpx2.AsyncClient, cache: ProviderCache, service: ServiceDefinition, url: str
) -> Check:
    if oauth2.credentials(service.id) is None:
        return Check(status="not_configured", required=False)
    check = cache.get(service.id)
    if check is None:
        check = await _probe(_reach(http, url), required=False)
        cache.put(service.id, check)
    return check


def _overall(checks: list[Check]) -> OverallStatus:
    if any(check.required and check.status == "down" for check in checks):
        return "down"
    if any(check.status == "down" for check in checks):
        return "degraded"
    return "ok"


async def health(
    db: AsyncSession,
    http: httpx2.AsyncClient,
    registry: NodeRegistry,
    heartbeat: Heartbeat | None,
    cache: ProviderCache,
) -> Health:
    providers = {
        service.id: (service, service.oauth.authorize_url)
        for service in registry.services.values()
        if service.oauth is not None
    }
    database, *provider_checks = await asyncio.gather(
        _probe(_select_one(db), required=True),
        *(_provider(http, cache, service, url) for service, url in providers.values()),
    )
    hook_runner = _hook_runner(heartbeat)
    auth_providers = dict(zip(providers, provider_checks, strict=True))
    return Health(
        status=_overall([database, hook_runner, *provider_checks]),
        database=database,
        hook_runner=hook_runner,
        auth_providers=auth_providers,
    )
