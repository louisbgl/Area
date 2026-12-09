"""The database itself refuses impossible states, and deleting a user cleans up after them."""

import asyncio
from collections.abc import Callable, Coroutine, Iterator
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any
from uuid import uuid7

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import delete, func, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from testcontainers.community.postgres import PostgresContainer

from area_server.auth.models import AuthSession, EmailConfirmation, User
from area_server.connections.models import Connection, OAuthState
from area_server.db import Base
from area_server.hooks.models import HookState, SeenEvent
from area_server.runs.models import Run, RunStep
from area_server.workflows.models import Workflow

ALEMBIC_INI = Path(__file__).parents[1] / "alembic.ini"
LATER = datetime.now(UTC) + timedelta(hours=1)


@pytest.fixture(scope="module")
def db_url() -> Iterator[str]:
    """A fresh Postgres, migrated with the real migrations (not `create_all`)."""
    with PostgresContainer("postgres:17", driver="asyncpg") as pg:
        url = pg.get_connection_url()
        with pytest.MonkeyPatch.context() as mp:
            mp.setenv("DATABASE_URL", url)
            command.upgrade(Config(ALEMBIC_INI), "head")
        yield url


def run_in_db(url: str, scenario: Callable[[AsyncSession], Coroutine[Any, Any, None]]) -> None:
    async def main() -> None:
        engine = create_async_engine(url)
        try:
            async with AsyncSession(engine, expire_on_commit=False) as db:
                # Each test starts empty: users cascades to every other table.
                await db.execute(text("TRUNCATE users CASCADE"))
                await scenario(db)
        finally:
            await engine.dispose()

    asyncio.run(main())


async def add_user(db: AsyncSession, email: str) -> User:
    user = User(email=email, password_hash="x")
    db.add(user)
    await db.flush()
    return user


async def add_workflow(db: AsyncSession, user: User) -> Workflow:
    workflow = Workflow(user_id=user.id, enabled=True, trigger_type="t", definition={})
    db.add(workflow)
    await db.flush()
    return workflow


async def count(db: AsyncSession, model: type[Base]) -> int:
    return await db.scalar(select(func.count()).select_from(model)) or 0


OWNED_BY_USER: list[type[Base]] = [
    EmailConfirmation,
    AuthSession,
    OAuthState,
    Connection,
    Workflow,
    HookState,
    SeenEvent,
    Run,
    RunStep,
]


def test_deleting_a_user_deletes_everything_they_own(db_url: str) -> None:
    async def scenario(db: AsyncSession) -> None:
        user = await add_user(db, "owner@example.com")
        other = await add_user(db, "other@example.com")
        await add_workflow(db, other)  # must survive

        db.add_all(
            [
                EmailConfirmation(token_hash=b"confirm", user_id=user.id, expires_at=LATER),
                AuthSession(
                    user_id=user.id,
                    access_token_hash=b"access",
                    refresh_token_hash=b"refresh",
                    access_expires_at=LATER,
                    refresh_expires_at=LATER,
                ),
                OAuthState(
                    state_hash=b"state",
                    user_id=user.id,
                    service="github",
                    redirect_uri="http://localhost",
                    code_verifier="v",
                    expires_at=LATER,
                ),
                Connection(user_id=user.id, service="github", access_token="t", scopes=""),
            ]
        )
        workflow = await add_workflow(db, user)
        run = Run(workflow_id=workflow.id, definition={}, trigger_output={})
        db.add_all([run, HookState(workflow_id=workflow.id, cursor={})])
        db.add(SeenEvent(workflow_id=workflow.id, event_id="1"))
        await db.flush()
        db.add(
            RunStep(run_id=run.id, position=0, node_id="n", status="succeeded", started_at=LATER)
        )
        await db.commit()

        await db.execute(delete(User).where(User.id == user.id))
        await db.commit()

        left = {model.__tablename__: await count(db, model) for model in OWNED_BY_USER}
        assert left == {model.__tablename__: 0 for model in OWNED_BY_USER} | {"workflows": 1}

    run_in_db(db_url, scenario)


def test_new_run_is_pending(db_url: str) -> None:
    async def scenario(db: AsyncSession) -> None:
        workflow = await add_workflow(db, await add_user(db, "pending@example.com"))
        run = Run(workflow_id=workflow.id, definition={}, trigger_output={})
        db.add(run)
        await db.commit()
        assert run.status == "pending"

    run_in_db(db_url, scenario)


IMPOSSIBLE_ROWS: dict[str, Callable[[], Base]] = {
    "uppercase email": lambda: User(email="Upper@example.com", password_hash="x"),
    "run without workflow": lambda: Run(workflow_id=uuid7(), definition={}, trigger_output={}),
    "unknown run status": lambda: Run(
        workflow_id=uuid7(), status="exploded", definition={}, trigger_output={}
    ),
    "connection without user": lambda: Connection(
        user_id=uuid7(), service="github", access_token="t", scopes=""
    ),
}


@pytest.mark.parametrize("make_row", IMPOSSIBLE_ROWS.values(), ids=IMPOSSIBLE_ROWS.keys())
def test_database_refuses_impossible_rows(db_url: str, make_row: Callable[[], Base]) -> None:
    async def scenario(db: AsyncSession) -> None:
        db.add(make_row())
        with pytest.raises(IntegrityError):
            await db.commit()

    run_in_db(db_url, scenario)


def test_email_is_unique(db_url: str) -> None:
    async def scenario(db: AsyncSession) -> None:
        await add_user(db, "dup@example.com")
        await db.commit()
        db.add(User(email="dup@example.com", password_hash="x"))
        with pytest.raises(IntegrityError):
            await db.commit()

    run_in_db(db_url, scenario)


def test_one_connection_per_service_per_user(db_url: str) -> None:
    async def scenario(db: AsyncSession) -> None:
        user = await add_user(db, "twice@example.com")
        db.add(Connection(user_id=user.id, service="github", access_token="a", scopes=""))
        await db.commit()
        db.add(Connection(user_id=user.id, service="github", access_token="b", scopes=""))
        with pytest.raises(IntegrityError):
            await db.commit()

    run_in_db(db_url, scenario)


def test_same_event_is_seen_once(db_url: str) -> None:
    async def scenario(db: AsyncSession) -> None:
        workflow = await add_workflow(db, await add_user(db, "events@example.com"))
        db.add(SeenEvent(workflow_id=workflow.id, event_id="42"))
        await db.commit()
        db.add(SeenEvent(workflow_id=workflow.id, event_id="42"))
        with pytest.raises(IntegrityError):
            await db.commit()

    run_in_db(db_url, scenario)
