from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from testcontainers.community.postgres import PostgresContainer

ALEMBIC_INI = Path(__file__).parents[1] / "alembic.ini"


def test_migrations_match_models(monkeypatch: pytest.MonkeyPatch) -> None:
    """An empty database, once migrated, has the schema the models describe."""
    with PostgresContainer("postgres:17", driver="asyncpg") as pg:
        monkeypatch.setenv("DATABASE_URL", pg.get_connection_url())
        config = Config(ALEMBIC_INI)
        command.upgrade(config, "head")
        command.check(config)  # fails if the models differ from the migrations
        command.downgrade(config, "base")
        command.upgrade(config, "head")
