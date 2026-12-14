"""The web client's session: refresh token in an httpOnly cookie, never in a body."""

from collections.abc import Iterator
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from support import EMAIL, PASSWORD, FakeMailer, registered_and_confirmed

from area_server.main import app

COOKIE = "area_refresh"


@pytest.fixture
def web(client: TestClient, mailer: FakeMailer) -> Iterator[TestClient]:
    """Over HTTPS: the cookie is `Secure`, so the client only sends it back over HTTPS."""
    registered_and_confirmed(client, mailer)
    with TestClient(app, base_url="https://testserver") as https:
        yield https


def web_login(web: TestClient) -> httpx2.Response:
    return web.post(
        "/auth/login",
        json={"email": EMAIL, "password": PASSWORD, "token_delivery": "cookie"},
    )


def set_cookie(response: httpx2.Response) -> str:
    (header,) = [value for name, value in response.headers.multi_items() if name == "set-cookie"]
    return header


def attributes(header: str) -> dict[str, str]:
    parts = [part.strip() for part in header.split(";")]
    return {part.split("=")[0].lower(): part.partition("=")[2] for part in parts[1:]}


def refresh_with(web: TestClient, cookie: str) -> httpx2.Response:
    """Refresh as a browser still holding `cookie`."""
    web.cookies.clear()
    web.cookies.set(COOKIE, cookie)
    return web.post("/auth/refresh", json={})


def me(web: TestClient, body: dict[str, Any]) -> httpx2.Response:
    return web.get("/me", headers={"Authorization": f"Bearer {body['access_token']}"})


def test_web_login_puts_the_refresh_token_in_a_cookie_only(web: TestClient) -> None:
    response = web_login(web)

    assert response.status_code == 200
    assert response.json()["refresh_token"] is None
    assert me(web, response.json()).status_code == 200
    assert web.cookies.get(COOKIE)


def test_cookie_cant_be_read_by_scripts_or_sent_by_other_sites(web: TestClient) -> None:
    cookie = attributes(set_cookie(web_login(web)))

    assert "httponly" in cookie
    assert "secure" in cookie
    assert cookie["samesite"].lower() == "strict"
    # Only the routes that need it receive it
    assert cookie["path"] == "/auth"
    assert cookie["max-age"] == str(30 * 24 * 3600)


def test_mobile_login_is_unchanged(web: TestClient) -> None:
    response = web.post("/auth/login", json={"email": EMAIL, "password": PASSWORD})

    assert response.json()["refresh_token"]
    assert "set-cookie" not in response.headers


def test_refresh_with_the_cookie_rotates_it(web: TestClient) -> None:
    web_login(web)
    old = web.cookies[COOKIE]

    response = web.post("/auth/refresh", json={})

    assert response.status_code == 200
    assert me(web, response.json()).status_code == 200
    new = web.cookies[COOKIE]
    assert new != old
    # The old one is dead
    assert refresh_with(web, old).status_code == 401


def test_a_cookie_token_never_comes_back_in_the_body(web: TestClient) -> None:
    web_login(web)

    response = web.post("/auth/refresh", json={})

    assert response.json()["refresh_token"] is None


def test_refresh_without_token_is_refused(web: TestClient) -> None:
    response = web.post("/auth/refresh", json={})

    assert response.status_code == 401
    assert response.json()["code"] == "invalid_token"


def test_unknown_cookie_is_refused(web: TestClient) -> None:
    response = refresh_with(web, "made-up")

    assert response.status_code == 401
    assert response.json()["code"] == "invalid_token"


def test_logout_deletes_the_cookie_and_the_session(web: TestClient) -> None:
    body = web_login(web).json()
    old = web.cookies[COOKIE]

    response = web.post("/auth/logout", headers={"Authorization": f"Bearer {body['access_token']}"})

    assert response.status_code == 204
    assert attributes(set_cookie(response))["max-age"] == "0"
    assert COOKIE not in web.cookies
    assert refresh_with(web, old).status_code == 401
