"""Connecting a service through the generic OAuth2 flow, against a fake provider ("hub")."""

import base64
import hashlib
import json
from collections.abc import AsyncIterator, Iterator
from typing import Any
from urllib.parse import parse_qs, urlsplit

import httpx2
import pytest
from fake_nodes import fake_registry
from fastapi.testclient import TestClient
from support import EMAIL, FakeMailer, headers_for, sql

from area_server.catalogue.registry import get_registry
from area_server.connections.crypto import token_cipher
from area_server.http import get_http
from area_server.main import app

WEB = "http://localhost:8081/services"
MOBILE = "area://connections"
CALLBACK = "https://area.example/connections/hub/callback"


class FakeHub:
    """Answers like an OAuth2 provider. Set an attribute to change one endpoint's answer."""

    def __init__(self) -> None:
        self.requests: list[httpx2.Request] = []
        self.token: tuple[int, dict[str, Any]] = (
            200,
            {
                "access_token": "hub-access",
                "refresh_token": "hub-refresh",
                "expires_in": 3600,
                "scope": "issues:read,comments:write",
            },
        )
        self.user: tuple[int, dict[str, Any]] = (200, {"login": "alice-hub"})
        self.revoke: tuple[int, dict[str, Any]] = (200, {})

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        endpoints = {"/token": self.token, "/user": self.user, "/revoke": self.revoke}
        status, body = endpoints[request.url.path]
        return httpx2.Response(status, json=body)

    def sent(self, path: str) -> list[httpx2.Request]:
        return [request for request in self.requests if request.url.path == path]


@pytest.fixture
def hub(monkeypatch: pytest.MonkeyPatch) -> Iterator[FakeHub]:
    fake = FakeHub()

    async def http() -> AsyncIterator[httpx2.AsyncClient]:
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(fake)) as client:
            yield client

    monkeypatch.setenv("HUB_CLIENT_ID", "hub-client")
    monkeypatch.setenv("HUB_CLIENT_SECRET", "hub-secret")
    monkeypatch.setenv("PUBLIC_URL", "https://area.example/")
    monkeypatch.setenv("REDIRECT_URIS", f"{WEB}, {MOBILE}")
    app.dependency_overrides[get_http] = http
    app.dependency_overrides[get_registry] = fake_registry
    yield fake
    app.dependency_overrides.pop(get_http, None)
    app.dependency_overrides.pop(get_registry, None)


@pytest.fixture
def alice(client: TestClient, mailer: FakeMailer, hub: FakeHub) -> dict[str, str]:
    return headers_for(client, mailer, EMAIL)


@pytest.fixture
def bob(client: TestClient, mailer: FakeMailer, alice: dict[str, str]) -> dict[str, str]:
    return headers_for(client, mailer, "bob@example.com")


def start(
    client: TestClient, headers: dict[str, str], service: str = "hub", redirect_uri: str = WEB
) -> httpx2.Response:
    return client.post(
        f"/connections/{service}/start", json={"redirect_uri": redirect_uri}, headers=headers
    )


def query(url: str) -> dict[str, str]:
    return {key: values[0] for key, values in parse_qs(urlsplit(url).query).items()}


def started_state(client: TestClient, headers: dict[str, str]) -> str:
    response = start(client, headers)
    assert response.status_code == 200
    return query(response.json()["authorize_url"])["state"]


def callback(client: TestClient, service: str = "hub", **params: str) -> httpx2.Response:
    return client.get(f"/connections/{service}/callback", params=params, follow_redirects=False)


def complete(
    client: TestClient, headers: dict[str, str], state: str, code: str = "the-code"
) -> httpx2.Response:
    return client.post(
        "/connections/hub/complete", json={"state": state, "code": code}, headers=headers
    )


def connect(client: TestClient, headers: dict[str, str]) -> httpx2.Response:
    """The whole flow, as the client and the browser run it."""
    state = started_state(client, headers)
    back = query(callback(client, state=state, code="the-code").headers["location"])
    return complete(client, headers, back["state"], back["code"])


def connections(db_url: str) -> list[Any]:
    return sql(db_url, "SELECT * FROM connections")


def states(db_url: str) -> list[Any]:
    return sql(db_url, "SELECT * FROM oauth_states")


def test_a_connected_service_is_listed(client: TestClient, alice: dict[str, str]) -> None:
    connected = connect(client, alice)

    assert connected.status_code == 200
    assert connected.json()["service"] == "hub"
    assert connected.json()["account"] == "alice-hub"
    listed = client.get("/connections", headers=alice)
    assert listed.status_code == 200
    assert listed.json() == [connected.json()]


def test_tokens_are_stored_for_the_user(
    client: TestClient, db_url: str, alice: dict[str, str]
) -> None:
    connect(client, alice)

    ((user_email, access, refresh, expires_at, scopes),) = sql(
        db_url,
        "SELECT u.email, c.access_token, c.refresh_token, c.expires_at, c.scopes "
        "FROM connections c JOIN users u ON u.id = c.user_id",
    )
    assert user_email == EMAIL.lower()
    assert access != "hub-access" and refresh != "hub-refresh"
    assert token_cipher().decrypt(access.encode()) == b"hub-access"
    assert token_cipher().decrypt(refresh.encode()) == b"hub-refresh"
    assert expires_at is not None
    # The provider separated them with commas: stored space-separated, as RFC 6749 does
    assert scopes == "issues:read comments:write"


def test_scopes_left_out_by_the_provider_are_the_ones_asked(
    client: TestClient, db_url: str, alice: dict[str, str], hub: FakeHub
) -> None:
    hub.token = (200, {"access_token": "hub-access"})

    assert connect(client, alice).status_code == 200

    assert sql(db_url, "SELECT scopes, refresh_token, expires_at FROM connections") == [
        ("issues:read comments:write", None, None)
    ]


def test_authorize_url_asks_for_a_code_with_pkce(client: TestClient, alice: dict[str, str]) -> None:
    url = start(client, alice).json()["authorize_url"]

    assert url.startswith("https://hub.example/authorize?")
    params = query(url)
    assert params["response_type"] == "code"
    assert params["client_id"] == "hub-client"
    assert params["redirect_uri"] == CALLBACK
    assert params["scope"] == "issues:read comments:write"
    assert params["code_challenge_method"] == "S256"
    assert len(params["state"]) >= 43  # 32 random bytes


def test_code_is_exchanged_with_the_verifier_of_the_challenge(
    client: TestClient, alice: dict[str, str], hub: FakeHub
) -> None:
    url = start(client, alice).json()["authorize_url"]
    challenge, state = query(url)["code_challenge"], query(url)["state"]

    complete(client, alice, state)

    (request,) = hub.sent("/token")
    form = query(f"?{request.content.decode()}")
    digest = hashlib.sha256(form["code_verifier"].encode()).digest()
    assert base64.urlsafe_b64encode(digest).rstrip(b"=").decode() == challenge
    assert form["grant_type"] == "authorization_code"
    assert form["code"] == "the-code"
    assert form["redirect_uri"] == CALLBACK
    assert (form["client_id"], form["client_secret"]) == ("hub-client", "hub-secret")


def test_only_the_state_hash_is_stored(
    client: TestClient, db_url: str, alice: dict[str, str]
) -> None:
    state = started_state(client, alice)

    ((state_hash,),) = sql(db_url, "SELECT state_hash FROM oauth_states")
    assert bytes(state_hash) == hashlib.sha256(state.encode()).digest()


def test_callback_sends_the_browser_back_without_saving_tokens(
    client: TestClient, db_url: str, alice: dict[str, str], hub: FakeHub
) -> None:
    state = started_state(client, alice)

    response = callback(client, state=state, code="the-code")

    assert response.status_code == 302
    assert response.headers["location"].startswith(f"{WEB}?")
    assert query(response.headers["location"]) == {"state": state, "code": "the-code"}
    assert connections(db_url) == []
    assert hub.requests == []


def test_mobile_deep_link_is_allowed(client: TestClient, alice: dict[str, str]) -> None:
    response = start(client, alice, redirect_uri=MOBILE)
    state = query(response.json()["authorize_url"])["state"]

    location = callback(client, state=state, code="the-code").headers["location"]

    assert location.startswith(f"{MOBILE}?")


def test_another_users_state_is_refused(
    client: TestClient, db_url: str, alice: dict[str, str], bob: dict[str, str], hub: FakeHub
) -> None:
    # Bob started, then sent Alice his authorize URL: her code must not land on his account
    state = started_state(client, bob)

    response = complete(client, alice, state)

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_state"
    assert hub.sent("/token") == []
    # Used up: Bob can't try again with another victim
    assert complete(client, bob, state).status_code == 400
    assert connections(db_url) == []


def test_a_state_works_once(client: TestClient, alice: dict[str, str]) -> None:
    state = started_state(client, alice)
    assert complete(client, alice, state).status_code == 200

    response = complete(client, alice, state)

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_state"


def test_unknown_state_is_refused(client: TestClient, alice: dict[str, str]) -> None:
    assert callback(client, state="made-up", code="the-code").json()["code"] == "invalid_state"
    assert complete(client, alice, "made-up").json()["code"] == "invalid_state"


def test_expired_state_is_refused(client: TestClient, db_url: str, alice: dict[str, str]) -> None:
    state = started_state(client, alice)
    sql(db_url, "UPDATE oauth_states SET expires_at = now() - interval '1 second'")

    assert callback(client, state=state, code="the-code").status_code == 400
    assert complete(client, alice, state).status_code == 400


def test_state_of_another_service_is_refused(client: TestClient, alice: dict[str, str]) -> None:
    state = started_state(client, alice)

    response = callback(client, "local", state=state, code="the-code")

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_state"


def test_starting_again_deletes_the_users_expired_states(
    client: TestClient, db_url: str, alice: dict[str, str]
) -> None:
    started_state(client, alice)
    sql(db_url, "UPDATE oauth_states SET expires_at = now() - interval '1 second'")

    started_state(client, alice)

    assert len(states(db_url)) == 1


@pytest.mark.parametrize(
    "redirect_uri",
    [
        "https://evil.example/connections",
        f"{WEB}.evil.io",  # a prefix match would let this through
        f"{WEB}/more",
        "",
    ],
)
def test_redirect_uri_outside_the_allow_list_is_refused(
    client: TestClient, db_url: str, alice: dict[str, str], redirect_uri: str
) -> None:
    response = start(client, alice, redirect_uri=redirect_uri)

    assert response.status_code == 400
    assert response.json()["code"] == "redirect_uri_not_allowed"
    assert states(db_url) == []


@pytest.mark.parametrize(
    ("params", "reason"),
    [
        ({"error": "access_denied"}, "access_denied"),
        ({"error": "server_error"}, "provider_error"),
        ({}, "provider_error"),
    ],
)
def test_a_failed_consent_ends_the_flow(
    client: TestClient,
    db_url: str,
    alice: dict[str, str],
    params: dict[str, str],
    reason: str,
) -> None:
    state = started_state(client, alice)

    response = callback(client, state=state, **params)

    assert response.status_code == 302
    assert query(response.headers["location"]) == {"error": reason}
    assert states(db_url) == []


@pytest.mark.parametrize(
    "token",
    [
        (400, {"error": "invalid_grant"}),
        # GitHub's way: 200, with an error instead of a token
        (200, {"error": "bad_verification_code"}),
    ],
)
def test_a_code_the_provider_refuses_saves_nothing(
    client: TestClient,
    db_url: str,
    alice: dict[str, str],
    hub: FakeHub,
    token: tuple[int, dict[str, Any]],
) -> None:
    hub.token = token

    response = connect(client, alice)

    assert response.status_code == 502
    assert response.json()["code"] == "provider_error"
    assert connections(db_url) == []


def test_unreachable_provider_is_a_provider_error(
    client: TestClient, alice: dict[str, str], hub: FakeHub
) -> None:
    def down(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError("unreachable", request=request)

    async def http() -> AsyncIterator[httpx2.AsyncClient]:
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(down)) as client:
            yield client

    app.dependency_overrides[get_http] = http

    assert connect(client, alice).json()["code"] == "provider_error"


def test_account_name_is_optional(client: TestClient, alice: dict[str, str], hub: FakeHub) -> None:
    hub.user = (500, {})

    response = connect(client, alice)

    assert response.status_code == 200
    assert response.json()["account"] is None


def test_connecting_again_replaces_the_tokens(
    client: TestClient, db_url: str, alice: dict[str, str], hub: FakeHub
) -> None:
    connect(client, alice)
    hub.token = (200, {"access_token": "new-access"})

    assert connect(client, alice).status_code == 200

    ((access, refresh),) = sql(db_url, "SELECT access_token, refresh_token FROM connections")
    assert token_cipher().decrypt(access.encode()) == b"new-access"
    assert refresh is None


@pytest.mark.parametrize("service", ["nope", "local"])
def test_only_oauth2_services_can_be_connected(
    client: TestClient, alice: dict[str, str], service: str
) -> None:
    response = start(client, alice, service=service)

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


def test_service_without_client_credentials_is_unavailable(
    client: TestClient, alice: dict[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.delenv("HUB_CLIENT_SECRET")

    response = start(client, alice)

    assert response.status_code == 503
    assert response.json()["code"] == "service_unavailable"


def test_disconnect_revokes_and_deletes_the_tokens(
    client: TestClient, db_url: str, alice: dict[str, str], hub: FakeHub
) -> None:
    connect(client, alice)

    response = client.delete("/connections/hub", headers=alice)

    assert response.status_code == 204
    (request,) = hub.sent("/revoke")
    assert query(f"?{request.content.decode()}")["token"] == "hub-access"
    expected = base64.b64encode(b"hub-client:hub-secret").decode()
    assert request.headers["authorization"] == f"Basic {expected}"
    assert connections(db_url) == []
    assert client.get("/connections", headers=alice).json() == []


def test_disconnect_deletes_even_when_revocation_fails(
    client: TestClient, db_url: str, alice: dict[str, str], hub: FakeHub
) -> None:
    connect(client, alice)
    hub.revoke = (503, {})

    response = client.delete("/connections/hub", headers=alice)

    assert response.status_code == 204
    assert connections(db_url) == []


def test_disconnecting_a_service_not_connected_is_404(
    client: TestClient, alice: dict[str, str]
) -> None:
    response = client.delete("/connections/hub", headers=alice)

    assert response.status_code == 404
    assert response.json()["code"] == "not_found"


def add_workflow(db_url: str, email: str, trigger: str, reaction: str) -> None:
    definition = {
        "schema_version": 1,
        "name": f"{trigger} to {reaction}",
        "trigger": {"type": trigger, "params": {}},
        "steps": [{"id": "send", "type": reaction, "params": {}}],
        "condition": None,
    }
    sql(
        db_url,
        "INSERT INTO workflows (id, user_id, enabled, trigger_type, definition) "
        f"SELECT gen_random_uuid(), id, true, '{trigger}', '{json.dumps(definition)}' "
        f"FROM users WHERE email = '{email.lower()}'",
    )


def test_disconnect_disables_only_the_workflows_using_the_service(
    client: TestClient, db_url: str, alice: dict[str, str], bob: dict[str, str]
) -> None:
    connect(client, alice)
    add_workflow(db_url, EMAIL, "hub.new_issue", "local.send")
    add_workflow(db_url, EMAIL, "local.tick", "hub.comment")
    add_workflow(db_url, EMAIL, "local.tick", "local.send")
    add_workflow(db_url, "bob@example.com", "hub.new_issue", "local.send")

    client.delete("/connections/hub", headers=alice)

    rows = sql(
        db_url,
        "SELECT u.email, w.definition->>'name', w.enabled FROM workflows w "
        "JOIN users u ON u.id = w.user_id ORDER BY 1, 2",
    )
    assert rows == [
        (EMAIL.lower(), "hub.new_issue to local.send", False),
        (EMAIL.lower(), "local.tick to hub.comment", False),
        (EMAIL.lower(), "local.tick to local.send", True),
        ("bob@example.com", "hub.new_issue to local.send", True),
    ]


def refresh_connections(db_url: str, hub: FakeHub) -> None:
    import asyncio

    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from area_server.connections.service import refresh_expired

    async def run() -> None:
        engine = create_async_engine(db_url)
        try:
            async with (
                async_sessionmaker(engine)() as db,
                httpx2.AsyncClient(transport=httpx2.MockTransport(hub)) as http,
            ):
                await refresh_expired(db, http, fake_registry())
        finally:
            await engine.dispose()

    asyncio.run(run())


def test_expired_token_refresh_preserves_optional_fields(
    client: TestClient, db_url: str, alice: dict[str, str], hub: FakeHub
) -> None:
    connect(client, alice)
    sql(db_url, "UPDATE connections SET expires_at = now() - interval '1 second'")
    hub.token = (200, {"access_token": "renewed", "expires_in": 3600})
    refresh_connections(db_url, hub)
    ((access, refresh, scopes, broken),) = sql(
        db_url, "SELECT access_token, refresh_token, scopes, broken FROM connections"
    )
    assert token_cipher().decrypt(access.encode()) == b"renewed"
    assert token_cipher().decrypt(refresh.encode()) == b"hub-refresh"
    assert (scopes, broken) == ("issues:read comments:write", False)
    assert parse_qs(hub.sent("/token")[-1].content.decode())["grant_type"] == ["refresh_token"]
    count = len(hub.sent("/token"))
    refresh_connections(db_url, hub)
    assert len(hub.sent("/token")) == count


@pytest.mark.parametrize("response", [(400, {"error": "invalid_grant"}), (200, {})])
def test_failed_refresh_is_visible_and_reconnection_recovers(
    client: TestClient,
    db_url: str,
    alice: dict[str, str],
    hub: FakeHub,
    response: tuple[int, dict[str, Any]],
) -> None:
    connect(client, alice)
    original = hub.token
    sql(db_url, "UPDATE connections SET expires_at = now() - interval '1 second'")
    hub.token = response
    refresh_connections(db_url, hub)
    assert client.get("/connections", headers=alice).json()[0]["status"] == "broken"
    count = len(hub.sent("/token"))
    refresh_connections(db_url, hub)
    assert len(hub.sent("/token")) == count
    hub.token = original
    assert connect(client, alice).json()["status"] == "connected"


def test_refresh_rotates_refresh_token(
    client: TestClient, db_url: str, alice: dict[str, str], hub: FakeHub
) -> None:
    connect(client, alice)
    sql(db_url, "UPDATE connections SET expires_at = now() - interval '1 second'")
    hub.token = (
        200,
        {"access_token": "new-access", "refresh_token": "new-refresh", "expires_in": 3600},
    )
    refresh_connections(db_url, hub)
    ((access, refresh),) = sql(db_url, "SELECT access_token, refresh_token FROM connections")
    assert token_cipher().decrypt(access.encode()) == b"new-access"
    assert token_cipher().decrypt(refresh.encode()) == b"new-refresh"


def test_expired_token_without_refresh_requires_reconnection(
    client: TestClient, db_url: str, alice: dict[str, str], hub: FakeHub
) -> None:
    connect(client, alice)
    sql(
        db_url,
        "UPDATE connections SET expires_at = now() - interval '1 second', refresh_token = NULL",
    )
    count = len(hub.sent("/token"))
    refresh_connections(db_url, hub)
    assert client.get("/connections", headers=alice).json()[0]["status"] == "broken"
    assert len(hub.sent("/token")) == count


@pytest.mark.parametrize("cancel_recovery", [False, True])
def test_failed_refresh_disables_workflows_and_reconnect_respects_user_choice(
    client: TestClient, db_url: str, alice: dict[str, str], hub: FakeHub, cancel_recovery: bool
) -> None:
    connect(client, alice)
    add_workflow(db_url, EMAIL, "hub.new_issue", "local.send")
    add_workflow(db_url, EMAIL, "local.tick", "hub.comment")
    add_workflow(db_url, EMAIL, "local.tick", "local.send")
    sql(db_url, "UPDATE workflows SET enabled = false WHERE trigger_type = 'hub.new_issue'")
    sql(db_url, "UPDATE connections SET expires_at = now() - interval '1 second'")
    original = hub.token
    hub.token = (400, {"error": "invalid_grant"})
    refresh_connections(db_url, hub)
    assert sql(
        db_url, "SELECT enabled, oauth_suspended FROM workflows ORDER BY definition->>'name'"
    ) == [(False, False), (False, True), (True, False)]
    listed = client.get("/workflows", headers=alice).json()
    assert any(not item["enabled"] for item in listed)
    if cancel_recovery:
        suspended = next(item for item in listed if item["name"] == "local.tick to hub.comment")
        response = client.patch(
            f"/workflows/{suspended['id']}", json={"enabled": False}, headers=alice
        )
        assert response.status_code == 200
    hub.token = original
    connect(client, alice)
    assert sql(
        db_url, "SELECT enabled, oauth_suspended FROM workflows ORDER BY definition->>'name'"
    ) == [(False, False), (not cancel_recovery, False), (True, False)]


@pytest.mark.parametrize("column", ["access_token", "refresh_token"])
def test_tampered_stored_tokens_are_refused_before_provider_call(
    client: TestClient, db_url: str, alice: dict[str, str], hub: FakeHub, column: str
) -> None:
    connect(client, alice)
    ((stored,),) = sql(db_url, f"SELECT {column} FROM connections")
    changed = bytearray(base64.urlsafe_b64decode(stored))
    changed[30] ^= 1
    damaged = base64.urlsafe_b64encode(changed).decode()
    sql(db_url, f"UPDATE connections SET {column} = '{damaged}'")
    count = len(hub.requests)
    with pytest.raises(ValueError, match="failed authentication"):
        client.delete("/connections/hub", headers=alice)
    assert len(hub.requests) == count


def test_full_token_lifecycle_does_not_log_secrets(
    client: TestClient,
    db_url: str,
    alice: dict[str, str],
    hub: FakeHub,
    caplog: pytest.LogCaptureFixture,
) -> None:
    import logging

    caplog.set_level(logging.DEBUG)
    connected = connect(client, alice)
    assert connected.status_code == 200
    sql(db_url, "UPDATE connections SET expires_at = now() - interval '1 second'")
    hub.token = (200, {"access_token": "renewed-secret", "refresh_token": "rotated-secret"})
    refresh_connections(db_url, hub)
    listed = client.get("/connections", headers=alice)
    assert listed.status_code == 200
    disconnected = client.delete("/connections/hub", headers=alice)
    assert disconnected.status_code == 204
    for secret in ("hub-access", "hub-refresh", "renewed-secret", "rotated-secret", "hub-secret"):
        assert secret not in caplog.text
