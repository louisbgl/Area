"""Session tokens: protected routes, refresh with rotation, logout."""

import hashlib
import re
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from support import FakeMailer, login, registered_and_confirmed, sql

from area_server.main import app


@pytest.fixture
def tokens(client: TestClient, mailer: FakeMailer) -> dict[str, Any]:
    registered_and_confirmed(client, mailer)
    response = login(client)
    assert response.status_code == 200
    tokens: dict[str, Any] = response.json()
    return tokens


def me(client: TestClient, access_token: str) -> httpx2.Response:
    return client.get("/me", headers={"Authorization": f"Bearer {access_token}"})


def refresh(client: TestClient, refresh_token: str) -> httpx2.Response:
    return client.post("/auth/refresh", json={"refresh_token": refresh_token})


def logout(client: TestClient, access_token: str) -> httpx2.Response:
    return client.post("/auth/logout", headers={"Authorization": f"Bearer {access_token}"})


def _protected_operations() -> list[tuple[str, str]]:
    return [
        (method, re.sub(r"\{[^}]+\}", "0190f2b0-0000-7000-8000-000000000000", path))
        for path, ops in app.openapi()["paths"].items()
        for method, op in ops.items()
        if op.get("security")
    ]


def test_access_token_gives_the_user(client: TestClient, tokens: dict[str, Any]) -> None:
    response = me(client, tokens["access_token"])

    assert response.status_code == 200
    assert response.json()["email"] == "alice@example.com"
    assert response.json()["confirmed"] is True


@pytest.mark.parametrize(("method", "path"), _protected_operations())
def test_every_protected_route_refuses_a_wrong_token(
    client: TestClient, method: str, path: str
) -> None:
    response = client.request(method, path, headers={"Authorization": "Bearer not-a-token"})

    assert response.status_code == 401
    assert response.json()["code"] == "unauthenticated"


def test_a_valid_token_gets_past_the_auth_check(client: TestClient, tokens: dict[str, Any]) -> None:
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}

    # Not built yet: 501 means the request got through authentication
    assert client.get("/connections", headers=headers).status_code == 501


def test_expired_access_token_is_refused(
    client: TestClient, tokens: dict[str, Any], db_url: str
) -> None:
    sql(db_url, "UPDATE auth_sessions SET access_expires_at = now() - interval '1 second'")

    response = me(client, tokens["access_token"])

    assert response.status_code == 401
    assert response.json()["code"] == "unauthenticated"


def test_refresh_returns_a_new_pair_and_retires_the_old_one(
    client: TestClient, tokens: dict[str, Any], db_url: str
) -> None:
    response = refresh(client, tokens["refresh_token"])

    assert response.status_code == 200
    new = response.json()
    assert new["access_token"] != tokens["access_token"]
    assert new["refresh_token"] != tokens["refresh_token"]
    assert me(client, new["access_token"]).status_code == 200
    assert me(client, tokens["access_token"]).status_code == 401
    # Still only hashes in the database
    [(access_hash, refresh_hash)] = sql(
        db_url, "SELECT access_token_hash, refresh_token_hash FROM auth_sessions"
    )
    assert access_hash == hashlib.sha256(new["access_token"].encode()).digest()
    assert refresh_hash == hashlib.sha256(new["refresh_token"].encode()).digest()


def test_rotated_refresh_token_cannot_be_reused(client: TestClient, tokens: dict[str, Any]) -> None:
    refresh(client, tokens["refresh_token"])

    response = refresh(client, tokens["refresh_token"])

    assert response.status_code == 401
    assert response.json()["code"] == "invalid_token"


def test_expired_refresh_token_is_refused(
    client: TestClient, tokens: dict[str, Any], db_url: str
) -> None:
    sql(db_url, "UPDATE auth_sessions SET refresh_expires_at = now() - interval '1 second'")

    response = refresh(client, tokens["refresh_token"])

    assert response.status_code == 401
    assert response.json()["code"] == "invalid_token"


def test_logout_revokes_both_tokens_of_that_session(
    client: TestClient, tokens: dict[str, Any]
) -> None:
    other = login(client).json()

    assert logout(client, tokens["access_token"]).status_code == 204

    assert me(client, tokens["access_token"]).status_code == 401
    assert refresh(client, tokens["refresh_token"]).status_code == 401
    # Logging out on one device keeps the others
    assert me(client, other["access_token"]).status_code == 200


def test_logout_twice_is_refused(client: TestClient, tokens: dict[str, Any]) -> None:
    logout(client, tokens["access_token"])

    response = logout(client, tokens["access_token"])

    assert response.status_code == 401
    assert response.json()["code"] == "unauthenticated"
