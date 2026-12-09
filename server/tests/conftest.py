import os
from collections.abc import Iterator
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from testcontainers.community.postgres import PostgresContainer

ALEMBIC_INI = Path(__file__).parents[1] / "alembic.ini"

# Routes open a session before the body is validated. It never connects unless a query
# runs, so tests that don't touch the database only need a URL to exist.
os.environ.setdefault("DATABASE_URL", "postgresql+asyncpg://unused@127.0.0.1:1/unused")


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
