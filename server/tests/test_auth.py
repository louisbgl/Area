"""Register, confirm the email, log in: against a real database, with a fake mailer."""

import asyncio
import hashlib
import logging
import re
from collections.abc import AsyncIterator, Iterator
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import NullPool, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from area_server.db import get_session
from area_server.mail import Mailer, get_mailer
from area_server.main import app

EMAIL = "Alice@Example.com"
PASSWORD = "correct horse battery staple"


class FakeMailer:
    def __init__(self) -> None:
        self.sent: list[tuple[str, str, str]] = []
        self.down = False

    async def send(self, to: str, subject: str, body: str) -> None:
        if self.down:
            raise ConnectionRefusedError("mail server down")
        self.sent.append((to, subject, body))

    def last_token(self) -> str:
        match = re.search(r"\?token=([\w-]+)", self.sent[-1][2])
        assert match is not None
        return match.group(1)


def sql(url: str, statement: str) -> list[Any]:
    async def main() -> list[Any]:
        engine = create_async_engine(url, poolclass=NullPool)
        try:
            async with engine.begin() as conn:
                result = await conn.execute(text(statement))
                return list(result) if result.returns_rows else []
        finally:
            await engine.dispose()

    return asyncio.run(main())


@pytest.fixture
def mailer() -> FakeMailer:
    return FakeMailer()


@pytest.fixture
def client(db_url: str, mailer: FakeMailer) -> Iterator[TestClient]:
    sql(db_url, "TRUNCATE users CASCADE")
    # NullPool: each request runs in its own event loop, so no connection may outlive it
    sessions = async_sessionmaker(
        create_async_engine(db_url, poolclass=NullPool), expire_on_commit=False
    )

    async def session() -> AsyncIterator[AsyncSession]:
        async with sessions() as db:
            yield db

    def fake_mailer() -> Mailer:
        return mailer

    app.dependency_overrides[get_session] = session
    app.dependency_overrides[get_mailer] = fake_mailer
    yield TestClient(app)
    app.dependency_overrides.clear()


def register(client: TestClient, email: str = EMAIL) -> httpx2.Response:
    return client.post("/auth/register", json={"email": email, "password": PASSWORD})


def confirm(client: TestClient, token: str) -> httpx2.Response:
    return client.post("/auth/confirm", json={"token": token})


def login(client: TestClient, email: str = EMAIL, password: str = PASSWORD) -> httpx2.Response:
    return client.post("/auth/login", json={"email": email, "password": password})


def registered_and_confirmed(client: TestClient, mailer: FakeMailer) -> None:
    assert register(client).status_code == 201
    assert confirm(client, mailer.last_token()).status_code == 204


def test_register_sends_the_confirmation_email(client: TestClient, mailer: FakeMailer) -> None:
    response = register(client)

    assert response.status_code == 201
    user = response.json()
    assert user.keys() == {"id", "email", "confirmed", "created_at"}
    assert user["email"] == "alice@example.com"
    assert user["confirmed"] is False
    [(to, _, body)] = mailer.sent
    assert to == "alice@example.com"
    assert "http://localhost:8081/confirm?token=" in body


def test_email_is_taken_whatever_its_case(client: TestClient) -> None:
    register(client)

    response = register(client, "ALICE@example.COM")

    assert response.status_code == 409
    assert response.json()["code"] == "email_taken"


def test_password_is_stored_with_argon2id(client: TestClient, db_url: str) -> None:
    register(client)

    [(password_hash,)] = sql(db_url, "SELECT password_hash FROM users")
    assert password_hash.startswith("$argon2id$")


def test_login_before_confirming_is_refused(client: TestClient) -> None:
    register(client)

    response = login(client)

    assert response.status_code == 403
    assert response.json()["code"] == "account_not_confirmed"


def test_unconfirmed_account_with_wrong_password_is_401_not_403(client: TestClient) -> None:
    register(client)

    response = login(client, password="wrong password, long enough")

    assert response.status_code == 401
    assert response.json()["code"] == "invalid_credentials"


def test_confirmed_user_logs_in_and_gets_tokens(
    client: TestClient, mailer: FakeMailer, db_url: str
) -> None:
    registered_and_confirmed(client, mailer)

    response = login(client, email="alice@EXAMPLE.com")

    assert response.status_code == 200
    tokens = response.json()
    assert tokens["token_type"] == "bearer"
    assert tokens["expires_in"] == 15 * 60
    # Only hashes are stored: a database dump gives no usable token
    [(access_hash, refresh_hash)] = sql(
        db_url, "SELECT access_token_hash, refresh_token_hash FROM auth_sessions"
    )
    assert access_hash == hashlib.sha256(tokens["access_token"].encode()).digest()
    assert refresh_hash == hashlib.sha256(tokens["refresh_token"].encode()).digest()


def test_confirming_twice_is_refused(client: TestClient, mailer: FakeMailer) -> None:
    register(client)
    token = mailer.last_token()
    confirm(client, token)

    response = confirm(client, token)

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_token"


def test_wrong_confirmation_token_is_refused(client: TestClient) -> None:
    register(client)

    response = confirm(client, "not-a-real-token")

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_token"


def test_expired_confirmation_token_is_refused(
    client: TestClient, mailer: FakeMailer, db_url: str
) -> None:
    register(client)
    sql(db_url, "UPDATE email_confirmations SET expires_at = now() - interval '1 second'")

    response = confirm(client, mailer.last_token())

    assert response.status_code == 400
    assert response.json()["code"] == "invalid_token"
    assert login(client).status_code == 403


def test_wrong_password_and_unknown_email_get_the_same_answer(
    client: TestClient, mailer: FakeMailer
) -> None:
    registered_and_confirmed(client, mailer)

    wrong_password = login(client, password="wrong password, long enough")
    unknown_email = login(client, email="nobody@example.com")

    assert wrong_password.status_code == unknown_email.status_code == 401
    assert wrong_password.json() == unknown_email.json()
    assert wrong_password.json()["code"] == "invalid_credentials"


def test_no_account_is_left_when_the_email_cannot_be_sent(
    client: TestClient, mailer: FakeMailer
) -> None:
    mailer.down = True

    response = register(client)

    assert response.status_code == 503
    assert response.json()["code"] == "email_unavailable"
    mailer.down = False
    assert register(client).status_code == 201


def test_password_never_leaves_the_server(
    client: TestClient, mailer: FakeMailer, caplog: pytest.LogCaptureFixture
) -> None:
    caplog.set_level(logging.DEBUG)
    too_long = PASSWORD * 10

    responses = [
        register(client),
        confirm(client, mailer.last_token()),
        login(client),
        login(client, password=PASSWORD + "!"),
        client.post("/auth/register", json={"email": "bob@example.com", "password": too_long}),
    ]

    for secret in (PASSWORD, too_long):
        assert all(secret not in r.text for r in responses)
        assert all(secret not in body for _, _, body in mailer.sent)
        assert secret not in caplog.text
