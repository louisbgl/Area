"""`/health`: each dependency on its own, a required one down makes the server down,
and the answer comes in under a second even when one hangs."""

import asyncio
import time
from collections.abc import AsyncIterator, Callable, Iterator
from datetime import UTC, datetime, timedelta
from typing import Any
from unittest.mock import patch

import httpx2
import pytest
from fake_nodes import fake_registry
from fastapi.testclient import TestClient
from sqlalchemy import NullPool
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from area_server.catalogue.registry import NodeRegistry, get_registry
from area_server.db import get_session
from area_server.health.router import get_heartbeat, get_provider_cache
from area_server.health.service import ProviderCache
from area_server.hooks import runner
from area_server.hooks.runner import Heartbeat
from area_server.http import get_http
from area_server.main import app

Handler = Callable[[httpx2.Request], Any]


class Setup:
    """What each test changes: the runner's heartbeat, and how the provider answers."""

    def __init__(self) -> None:
        self.heartbeat: Heartbeat | None = Heartbeat(interval=30)
        self.requests: list[httpx2.Request] = []
        self.provider: Handler = lambda request: httpx2.Response(200)
        self.cache = ProviderCache()

    def handle(self, request: httpx2.Request) -> Any:
        self.requests.append(request)
        return self.provider(request)


@pytest.fixture
def setup(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> Iterator[Setup]:
    state = Setup()

    async def http() -> AsyncIterator[httpx2.AsyncClient]:
        transport = httpx2.MockTransport(state.handle)
        async with httpx2.AsyncClient(transport=transport) as client:
            yield client

    monkeypatch.setenv("HUB_CLIENT_ID", "hub-client")
    monkeypatch.setenv("HUB_CLIENT_SECRET", "hub-secret")
    app.dependency_overrides[get_registry] = fake_registry
    app.dependency_overrides[get_http] = http
    app.dependency_overrides[get_heartbeat] = lambda: state.heartbeat
    app.dependency_overrides[get_provider_cache] = lambda: state.cache
    yield state


def stale() -> Heartbeat:
    heartbeat = Heartbeat(interval=30)
    heartbeat.last_beat = datetime.now(UTC) - timedelta(minutes=5)
    return heartbeat


def test_everything_up(client: TestClient, setup: Setup) -> None:
    response = client.get("/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"]["status"] == "up"
    assert body["database"]["required"] is True
    assert isinstance(body["database"]["latency_ms"], int)
    assert body["hook_runner"] == {
        "status": "up",
        "required": True,
        "latency_ms": None,
        "error": None,
    }
    assert body["auth_providers"]["hub"]["status"] == "up"
    assert body["auth_providers"]["hub"]["required"] is False


def test_provider_is_probed_at_its_authorize_url(client: TestClient, setup: Setup) -> None:
    client.get("/health")

    (request,) = setup.requests
    assert request.method == "HEAD"
    assert str(request.url) == "https://hub.example/authorize"


def test_only_oauth2_services_are_auth_providers(client: TestClient, setup: Setup) -> None:
    assert set(client.get("/health").json()["auth_providers"]) == {"hub"}


def test_disabled_runner_is_not_a_failure(client: TestClient, setup: Setup) -> None:
    setup.heartbeat = None

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "ok"
    assert response.json()["hook_runner"]["status"] == "disabled"


def test_stale_runner_makes_the_server_down(client: TestClient, setup: Setup) -> None:
    setup.heartbeat = stale()

    response = client.get("/health")

    assert response.status_code == 503
    assert response.json()["status"] == "down"
    assert response.json()["hook_runner"]["error"] == "stale"


def test_stopped_database_makes_the_server_down(client: TestClient, setup: Setup) -> None:
    # Nothing listens on port 1: like a stopped database container
    sessions = async_sessionmaker(
        create_async_engine("postgresql+asyncpg://area:x@127.0.0.1:1/area", poolclass=NullPool)
    )

    async def down() -> AsyncIterator[AsyncSession]:
        async with sessions() as db:
            yield db

    app.dependency_overrides[get_session] = down

    response = client.get("/health")

    assert response.status_code == 503
    body = response.json()
    assert body["status"] == "down"
    assert body["database"] == {
        "status": "down",
        "required": True,
        "latency_ms": None,
        "error": "unreachable",
    }
    # Each dependency on its own: the others are still reported
    assert body["auth_providers"]["hub"]["status"] == "up"


class HangingSession:
    async def execute(self, *args: object, **kwargs: object) -> None:
        await asyncio.sleep(10)


def test_answers_in_under_a_second_when_everything_hangs(client: TestClient, setup: Setup) -> None:
    async def hang(request: httpx2.Request) -> httpx2.Response:
        await asyncio.sleep(10)
        return httpx2.Response(200)

    async def hanging() -> AsyncIterator[Any]:
        yield HangingSession()

    app.dependency_overrides[get_session] = hanging
    setup.provider = hang

    start = time.perf_counter()
    response = client.get("/health")
    elapsed = time.perf_counter() - start

    assert elapsed < 1
    assert response.status_code == 503
    assert response.json()["database"]["error"] == "timeout"
    assert response.json()["auth_providers"]["hub"]["error"] == "timeout"


@pytest.mark.parametrize(
    ("provider", "error"),
    [
        (lambda request: httpx2.Response(503), "http_503"),
        (lambda request: (_ for _ in ()).throw(httpx2.ConnectError("refused")), "unreachable"),
    ],
)
def test_provider_down_only_degrades(
    client: TestClient, setup: Setup, provider: Handler, error: str
) -> None:
    setup.provider = provider

    response = client.get("/health")

    assert response.status_code == 200
    assert response.json()["status"] == "degraded"
    assert response.json()["auth_providers"]["hub"] == {
        "status": "down",
        "required": False,
        "latency_ms": None,
        "error": error,
    }


def test_a_redirect_or_client_error_still_means_reachable(client: TestClient, setup: Setup) -> None:
    setup.provider = lambda request: httpx2.Response(404)

    assert client.get("/health").json()["auth_providers"]["hub"]["status"] == "up"


def test_provider_without_credentials_is_not_probed(
    client: TestClient, setup: Setup, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("HUB_CLIENT_SECRET")

    response = client.get("/health")

    assert response.json()["status"] == "ok"
    assert response.json()["auth_providers"]["hub"]["status"] == "not_configured"
    assert setup.requests == []


def test_provider_result_is_reused_for_a_while(client: TestClient, setup: Setup) -> None:
    client.get("/health")
    client.get("/health")

    assert len(setup.requests) == 1


def test_provider_is_probed_again_once_the_result_is_old(client: TestClient, setup: Setup) -> None:
    setup.cache = ProviderCache(ttl=0)

    client.get("/health")
    client.get("/health")

    assert len(setup.requests) == 2


def test_report_holds_no_secret(client: TestClient, setup: Setup, db_url: str) -> None:
    setup.heartbeat = stale()
    setup.provider = lambda request: httpx2.Response(500, text="hub-secret leaked")

    text = client.get("/health").text

    assert "hub-secret" not in text
    assert "hub-client" not in text
    assert db_url.split("@")[0] not in text


def test_route_is_public(client: TestClient, setup: Setup) -> None:
    assert client.get("/health").status_code == 200


def test_fresh_heartbeat_is_not_stale() -> None:
    assert not Heartbeat(interval=30).is_stale()


@pytest.mark.parametrize(("age", "is_stale"), [(69, False), (71, True)])
def test_heartbeat_allows_two_intervals_and_some_grace(age: int, is_stale: bool) -> None:
    heartbeat = Heartbeat(interval=30)
    heartbeat.last_beat = datetime.now(UTC) - timedelta(seconds=age)

    assert heartbeat.is_stale() is is_stale


def test_runner_beats_only_after_a_cycle_that_finished() -> None:
    heartbeat = Heartbeat(interval=30)
    heartbeat.last_beat = datetime.now(UTC) - timedelta(days=1)
    beats: list[datetime] = []

    async def cycle(*args: object) -> None:
        beats.append(heartbeat.last_beat)
        if len(beats) == 1:
            raise RuntimeError("database unavailable")
        if len(beats) == 3:
            raise asyncio.CancelledError

    async def scenario() -> None:
        with (
            patch.object(runner, "poll_once", side_effect=cycle),
            pytest.raises(asyncio.CancelledError),
        ):
            await runner.run_hooks(None, NodeRegistry(), 0, heartbeat)  # type: ignore[arg-type]

    asyncio.run(scenario())

    failed, after_failure, after_success = beats
    assert after_failure == failed  # the failed cycle didn't beat
    assert after_success > after_failure
