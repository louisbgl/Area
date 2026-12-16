import os
from collections.abc import AsyncIterator, Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from cryptography.fernet import Fernet
from fastapi.testclient import TestClient
from sqlalchemy import NullPool
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from support import FakeMailer, sql
from testcontainers.community.postgres import PostgresContainer

from area_server.db import get_session
from area_server.mail import Mailer, get_mailer
from area_server.main import app

ALEMBIC_INI = Path(__file__).parents[1] / "alembic.ini"

# Use an ephemeral test key, never the developer's configured encryption keys.
os.environ["TOKEN_ENCRYPTION_KEYS"] = Fernet.generate_key().decode()

# Routes open a session before the body is validated. It never connects unless a query
# runs, so tests that don't touch the database only need a URL to exist.
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://unused@127.0.0.1:1/unused")


@pytest.fixture(autouse=True)
def disable_background_hooks(monkeypatch: pytest.MonkeyPatch) -> None:
    # Tests control cycles explicitly and must never poll the developer's database.
    monkeypatch.setenv("HOOK_RUNNER_ENABLED", "false")


@pytest.fixture(scope="session")
def db_url() -> Iterator[str]:
    """A fresh Postgres, migrated with the real migrations (not `create_all`).

    One for the whole test session: starting a container takes most of the test time.
    Tests empty it themselves.
    """
    with PostgresContainer("postgres:17", driver="asyncpg") as pg:
        url = pg.get_connection_url()
        with pytest.MonkeyPatch.context() as mp:
            mp.setenv("DATABASE_URL", url)
            command.upgrade(Config(ALEMBIC_INI), "head")
        yield url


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
