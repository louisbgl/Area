"""Helpers shared by the API tests: a fake mailer, raw SQL, and the auth calls."""

import asyncio
import re
from typing import Any

import httpx2
from fastapi.testclient import TestClient
from sqlalchemy import NullPool, text
from sqlalchemy.ext.asyncio import create_async_engine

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


def register(client: TestClient, email: str = EMAIL) -> httpx2.Response:
    return client.post("/auth/register", json={"email": email, "password": PASSWORD})


def confirm(client: TestClient, token: str) -> httpx2.Response:
    return client.post("/auth/confirm", json={"token": token})


def login(client: TestClient, email: str = EMAIL, password: str = PASSWORD) -> httpx2.Response:
    return client.post("/auth/login", json={"email": email, "password": password})


def registered_and_confirmed(client: TestClient, mailer: FakeMailer) -> None:
    assert register(client).status_code == 201
    assert confirm(client, mailer.last_token()).status_code == 204


def headers_for(client: TestClient, mailer: FakeMailer, email: str) -> dict[str, str]:
    """Registers, confirms and logs in `email`, and returns its `Authorization` header."""
    if email == EMAIL:
        registered_and_confirmed(client, mailer)
    else:
        assert register(client, email).status_code == 201
        assert confirm(client, mailer.last_token()).status_code == 204
    response = login(client, email)
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}
