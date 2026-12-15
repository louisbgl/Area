import asyncio
from collections.abc import Iterator, Mapping
from copy import deepcopy
from typing import Any
from unittest.mock import patch
from uuid import uuid7

import pytest
from fake_nodes import NewIssue, Send, SendParams, fake_registry
from sqlalchemy import NullPool, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from support import sql

from area_server.auth.models import User
from area_server.catalogue.nodes import Event, EventBatch, NodeContext
from area_server.catalogue.registry import NodeRegistry
from area_server.connections.models import Connection
from area_server.hooks import runner
from area_server.hooks.models import HookState, SeenEvent
from area_server.runs.models import Run, RunStep
from area_server.workflows import service
from area_server.workflows.models import Workflow


class PagedAction(NewIssue):
    def __init__(self) -> None:
        super().__init__()
        self.pages: list[list[Event]] = []
        self.pages_read: list[int] = []
        self.calls: list[tuple[str, Mapping[str, Any] | None, NodeContext]] = []
        self.fail_page: int | None = None
        self.blocked: asyncio.Event | None = None
        self.release: asyncio.Event | None = None

    async def poll(
        self, params: Any, context: NodeContext, cursor: Mapping[str, Any] | None
    ) -> EventBatch:
        self.calls.append((params.repo, deepcopy(cursor), context))
        if self.blocked is not None and self.release is not None:
            self.blocked.set()
            await self.release.wait()
        after = cursor["after"] if cursor else 0
        high = after
        events = []
        for page_number, page in enumerate(self.pages):
            self.pages_read.append(page_number)
            if self.fail_page == page_number or params.repo == "broken/repo":
                raise RuntimeError("provider failure with secret-token")
            for event in page:
                high = max(high, int(event.id))
                if cursor is not None and int(event.id) > after:
                    events.append(event)
        return EventBatch(events, {"after": high})


class RecordingSend(Send):
    def __init__(self) -> None:
        super().__init__()
        self.messages: list[str] = []
        self.interrupt = False
        self.delivered = asyncio.Event()

    async def execute(self, params: SendParams, context: NodeContext) -> dict[str, Any]:
        self.messages.append(params.message)
        self.delivered.set()
        if self.interrupt:
            self.interrupt = False
            raise asyncio.CancelledError
        if params.message == "fail":
            raise RuntimeError("reaction unavailable")
        return {"id": str(len(self.messages))}


@pytest.fixture
def nodes() -> tuple[NodeRegistry, PagedAction, RecordingSend]:
    registry = fake_registry()
    action, send = PagedAction(), RecordingSend()
    registry.actions[action.id] = action
    registry.reactions[send.id] = send
    return registry, action, send


@pytest.fixture
def sessions(db_url: str) -> Iterator[async_sessionmaker[AsyncSession]]:
    sql(db_url, "TRUNCATE users CASCADE")
    engine = create_async_engine(db_url, poolclass=NullPool)
    yield async_sessionmaker(engine, expire_on_commit=False)
    asyncio.run(engine.dispose())


def events(*ids: int, title: str | None = None) -> list[Event]:
    return [Event(str(i), {"title": title or f"Issue {i}", "label": "bug"}) for i in ids]


async def add_workflow(
    sessions: async_sessionmaker[AsyncSession], *, enabled: bool = True, repo: str = "team/repo"
) -> Workflow:
    async with sessions() as db:
        user = User(email=f"owner-{uuid7()}@example.com", password_hash="x")
        db.add(user)
        await db.flush()
        db.add(Connection(user_id=user.id, service="hub", access_token="secret-token", scopes=""))
        workflow = Workflow(
            user_id=user.id,
            enabled=enabled,
            trigger_type="hub.new_issue",
            definition={
                "schema_version": 1,
                "name": "Notifications",
                "trigger": {"type": "hub.new_issue", "params": {"repo": repo}},
                "steps": [
                    {
                        "id": "notify",
                        "type": "local.send",
                        "params": {"message": "{{ trigger.title }}"},
                    }
                ],
            },
        )
        db.add(workflow)
        await db.commit()
        return workflow


async def history(sessions: async_sessionmaker[AsyncSession]) -> list[Run]:
    async with sessions() as db:
        return list(await db.scalars(select(Run).order_by(Run.created_at, Run.id)))


def test_baseline_and_new_events_cover_all_pages(
    sessions: async_sessionmaker[AsyncSession],
    nodes: tuple[NodeRegistry, PagedAction, RecordingSend],
) -> None:
    registry, action, send = nodes

    async def scenario() -> None:
        workflow = await add_workflow(sessions)
        action.pages = [events(1, 2), events(3, 4), events(5, 6)]
        await runner.poll_once(sessions, registry)
        assert action.pages_read == [0, 1, 2]
        assert await history(sessions) == []
        async with sessions() as db:
            state = await db.get(HookState, workflow.id)
            assert state is not None and state.cursor == {"after": 6}

        action.pages += [events(7, 8), events(9, 10), events(11, 12)]
        await runner.poll_once(sessions, registry)
        await runner.poll_once(sessions, registry)
        runs = await history(sessions)
        assert len(runs) == 6
        assert send.messages == [f"Issue {i}" for i in range(7, 13)]
        assert all(r.status == "succeeded" for r in runs)
        assert action.calls[-1][1] == {"after": 12}
        assert all(c.access_token == "secret-token" for _, _, c in action.calls)
        async with sessions() as db:
            assert await db.scalar(select(func.count()).select_from(SeenEvent)) == 6
            assert await db.scalar(select(func.count()).select_from(RunStep)) == 12

    asyncio.run(scenario())


def test_overlapping_pages_and_repeated_batches_create_one_run_per_event(
    sessions: async_sessionmaker[AsyncSession],
    nodes: tuple[NodeRegistry, PagedAction, RecordingSend],
) -> None:
    registry, action, send = nodes

    async def scenario() -> None:
        workflow = await add_workflow(sessions)
        await runner.poll_once(sessions, registry)
        action.pages = [events(1, 2), events(2, 3)]
        await runner.poll_once(sessions, registry)
        # Simulate the same batch being delivered after a restart with an older cursor.
        async with sessions() as db:
            state = await db.get(HookState, workflow.id)
            assert state is not None
            state.cursor = {"after": 0}
            await db.commit()
        await runner.poll_once(sessions, registry)
        assert len(await history(sessions)) == 3
        assert send.messages == ["Issue 1", "Issue 2", "Issue 3"]

    asyncio.run(scenario())


def test_two_workflows_each_receive_the_same_event(
    sessions: async_sessionmaker[AsyncSession],
    nodes: tuple[NodeRegistry, PagedAction, RecordingSend],
) -> None:
    registry, action, send = nodes

    async def scenario() -> None:
        first = await add_workflow(sessions)
        second = await add_workflow(sessions)
        await runner.poll_once(sessions, registry)
        action.pages = [events(1)]
        await runner.poll_once(sessions, registry)
        runs = await history(sessions)
        assert {r.workflow_id for r in runs} == {first.id, second.id}
        assert send.messages == ["Issue 1", "Issue 1"]

    asyncio.run(scenario())


def test_disabled_and_reenabled_workflows_establish_a_new_baseline(
    sessions: async_sessionmaker[AsyncSession],
    nodes: tuple[NodeRegistry, PagedAction, RecordingSend],
) -> None:
    registry, action, send = nodes

    async def scenario() -> None:
        workflow = await add_workflow(sessions, enabled=False)
        action.pages = [events(1)]
        await runner.poll_once(sessions, registry)
        assert action.calls == []
        async with sessions() as db:
            await service.set_enabled(db, registry, workflow.user_id, workflow.id, True)
        await runner.poll_once(sessions, registry)
        assert send.messages == []
        action.pages += [events(2)]
        await runner.poll_once(sessions, registry)
        async with sessions() as db:
            await service.set_enabled(db, registry, workflow.user_id, workflow.id, False)
        action.pages += [events(3, 4)]
        async with sessions() as db:
            await service.set_enabled(db, registry, workflow.user_id, workflow.id, True)
        await runner.poll_once(sessions, registry)
        action.pages += [events(5)]
        await runner.poll_once(sessions, registry)
        assert send.messages == ["Issue 2", "Issue 5"]

    asyncio.run(scenario())


def test_page_failure_keeps_cursor_and_does_not_block_other_workflows(
    sessions: async_sessionmaker[AsyncSession],
    nodes: tuple[NodeRegistry, PagedAction, RecordingSend],
    caplog: pytest.LogCaptureFixture,
) -> None:
    registry, action, send = nodes

    async def scenario() -> None:
        workflow = await add_workflow(sessions)
        await runner.poll_once(sessions, registry)
        action.pages = [events(1, 2), events(3, 4)]
        action.fail_page = 1
        await runner.poll_once(sessions, registry)
        assert await history(sessions) == []
        async with sessions() as db:
            state = await db.get(HookState, workflow.id)
            assert state is not None and state.cursor == {"after": 0}
        action.fail_page = None
        await add_workflow(sessions, repo="broken/repo")
        await runner.poll_once(sessions, registry)
        assert send.messages == [f"Issue {i}" for i in range(1, 5)]
        assert "secret-token" not in caplog.text

    asyncio.run(scenario())


@pytest.mark.parametrize("after_execution", [False, True])
def test_restart_before_or_after_execution_does_not_duplicate_runs(
    sessions: async_sessionmaker[AsyncSession],
    nodes: tuple[NodeRegistry, PagedAction, RecordingSend],
    after_execution: bool,
) -> None:
    registry, action, send = nodes

    async def scenario() -> None:
        workflow = await add_workflow(sessions)
        await runner.poll_once(sessions, registry)
        action.pages = [events(1)]
        execute_pending = runner._execute_pending
        calls = 0

        async def interrupt(*args: Any) -> None:
            nonlocal calls
            calls += 1
            if calls == 2 and not after_execution:
                raise asyncio.CancelledError
            await execute_pending(*args)
            if calls == 2:
                raise asyncio.CancelledError

        with (
            patch.object(runner, "_execute_pending", interrupt),
            pytest.raises(asyncio.CancelledError),
        ):
            await runner.poll_once(sessions, registry)

        runs = await history(sessions)
        assert len(runs) == 1
        assert runs[0].status == ("succeeded" if after_execution else "pending")
        async with sessions() as db:
            state = await db.get(HookState, workflow.id)
            assert state is not None and state.cursor == {"after": 0}
            assert await db.get(SeenEvent, (workflow.id, "1")) is not None
        await runner.poll_once(sessions, registry)
        assert len(await history(sessions)) == 1
        assert send.messages == ["Issue 1"]

    asyncio.run(scenario())


def test_restart_during_external_effect_fails_run_without_replaying_it(
    sessions: async_sessionmaker[AsyncSession],
    nodes: tuple[NodeRegistry, PagedAction, RecordingSend],
) -> None:
    registry, action, send = nodes

    async def scenario() -> None:
        await add_workflow(sessions)
        await runner.poll_once(sessions, registry)
        action.pages = [events(1, 2)]
        send.interrupt = True
        with pytest.raises(asyncio.CancelledError):
            await runner.poll_once(sessions, registry)
        assert [r.status for r in await history(sessions)] == ["running", "pending"]
        await runner.poll_once(sessions, registry)
        runs = await history(sessions)
        assert [r.status for r in runs] == ["failed", "succeeded"]
        assert runs[0].error == runner.INTERRUPTED
        assert runs[0].finished_at is not None
        assert send.messages == ["Issue 1", "Issue 2"]

    asyncio.run(scenario())


def test_seen_event_is_rolled_back_when_pending_run_cannot_be_saved(
    sessions: async_sessionmaker[AsyncSession],
    nodes: tuple[NodeRegistry, PagedAction, RecordingSend],
) -> None:
    registry, action, send = nodes

    class FailingSession(AsyncSession):
        fail_once = True

        async def commit(self) -> None:
            if self.fail_once and any(isinstance(row, Run) for row in self.new):
                type(self).fail_once = False
                raise RuntimeError("crash before commit")
            await super().commit()

    async def scenario() -> None:
        workflow = await add_workflow(sessions)
        await runner.poll_once(sessions, registry)
        action.pages = [events(1)]
        failing_sessions = async_sessionmaker[AsyncSession](
            sessions.kw["bind"], class_=FailingSession, expire_on_commit=False
        )
        await runner.poll_once(failing_sessions, registry)
        assert await history(sessions) == []
        async with sessions() as db:
            assert await db.get(SeenEvent, (workflow.id, "1")) is None
            state = await db.get(HookState, workflow.id)
            assert state is not None and state.cursor == {"after": 0}
        await runner.poll_once(sessions, registry)
        assert len(await history(sessions)) == 1
        assert send.messages == ["Issue 1"]

    asyncio.run(scenario())


def test_pending_run_keeps_its_snapshot_after_workflow_edit(
    sessions: async_sessionmaker[AsyncSession],
    nodes: tuple[NodeRegistry, PagedAction, RecordingSend],
) -> None:
    registry, action, send = nodes

    async def scenario() -> None:
        workflow = await add_workflow(sessions)
        await runner.poll_once(sessions, registry)
        action.pages = [events(1)]
        execute_pending = runner._execute_pending
        calls = 0

        async def interrupt(*args: Any) -> None:
            nonlocal calls
            calls += 1
            if calls == 2:
                raise asyncio.CancelledError
            await execute_pending(*args)

        with (
            patch.object(runner, "_execute_pending", interrupt),
            pytest.raises(asyncio.CancelledError),
        ):
            await runner.poll_once(sessions, registry)
        async with sessions() as db:
            row = await db.get(Workflow, workflow.id)
            assert row is not None
            edited = deepcopy(row.definition)
            edited["steps"][0]["params"]["message"] = "Changed after detection"
            row.definition = edited
            await db.commit()
        await runner.poll_once(sessions, registry)
        assert send.messages == ["Issue 1"]
        assert len(await history(sessions)) == 1

    asyncio.run(scenario())


def test_reactivation_during_execution_does_not_restore_stale_cursor(
    sessions: async_sessionmaker[AsyncSession],
    nodes: tuple[NodeRegistry, PagedAction, RecordingSend],
) -> None:
    registry, action, send = nodes

    async def scenario() -> None:
        workflow = await add_workflow(sessions)
        await runner.poll_once(sessions, registry)
        action.pages = [events(1)]
        execute_pending = runner._execute_pending
        calls = 0

        async def reactivate(*args: Any) -> None:
            nonlocal calls
            calls += 1
            await execute_pending(*args)
            if calls == 2:
                async with sessions() as db:
                    await service.set_enabled(db, registry, workflow.user_id, workflow.id, False)
                    await service.set_enabled(db, registry, workflow.user_id, workflow.id, True)

        with patch.object(runner, "_execute_pending", reactivate):
            await runner.poll_once(sessions, registry)
        async with sessions() as db:
            assert await db.get(HookState, workflow.id) is None
        action.pages += [events(2)]
        await runner.poll_once(sessions, registry)
        assert send.messages == ["Issue 1"]
        action.pages += [events(3)]
        await runner.poll_once(sessions, registry)
        assert send.messages == ["Issue 1", "Issue 3"]

    asyncio.run(scenario())


def test_failed_reaction_is_not_retried_and_cursor_advances(
    sessions: async_sessionmaker[AsyncSession],
    nodes: tuple[NodeRegistry, PagedAction, RecordingSend],
) -> None:
    registry, action, send = nodes

    async def scenario() -> None:
        workflow = await add_workflow(sessions)
        await runner.poll_once(sessions, registry)
        action.pages = [events(1, title="fail"), events(2)]
        await runner.poll_once(sessions, registry)
        await runner.poll_once(sessions, registry)
        assert [r.status for r in await history(sessions)] == ["failed", "succeeded"]
        assert send.messages == ["fail", "Issue 2"]
        async with sessions() as db:
            state = await db.get(HookState, workflow.id)
            assert state is not None and state.cursor == {"after": 2}

    asyncio.run(scenario())


def test_two_runners_do_not_poll_concurrently(
    sessions: async_sessionmaker[AsyncSession],
    nodes: tuple[NodeRegistry, PagedAction, RecordingSend],
) -> None:
    registry, action, _ = nodes

    async def scenario() -> None:
        await add_workflow(sessions)
        action.blocked, action.release = asyncio.Event(), asyncio.Event()
        first = asyncio.create_task(runner.poll_once(sessions, registry))
        try:
            async with asyncio.timeout(5):
                await action.blocked.wait()
                await runner.poll_once(sessions, registry)
            assert len(action.calls) == 1
        finally:
            action.release.set()
            await first

    asyncio.run(scenario())


def test_background_loop_runs_without_a_client(
    sessions: async_sessionmaker[AsyncSession],
    nodes: tuple[NodeRegistry, PagedAction, RecordingSend],
) -> None:
    registry, action, send = nodes

    async def scenario() -> None:
        await add_workflow(sessions)
        await runner.poll_once(sessions, registry)
        action.pages = [events(1)]
        task = asyncio.create_task(runner.run_hooks(sessions, registry, interval=0.01))
        try:
            async with asyncio.timeout(5):
                await send.delivered.wait()
            assert send.messages == ["Issue 1"]
        finally:
            task.cancel()
            with pytest.raises(asyncio.CancelledError):
                await task

    asyncio.run(scenario())


def test_broken_connection_suspends_polling_until_reconnected(
    sessions: async_sessionmaker[AsyncSession],
    nodes: tuple[NodeRegistry, PagedAction, RecordingSend],
) -> None:
    registry, action, send = nodes

    async def scenario() -> None:
        workflow = await add_workflow(sessions)
        action.pages = [events(1)]
        await runner.poll_once(sessions, registry)
        calls = len(action.calls)
        async with sessions() as db:
            connection = await db.scalar(select(Connection))
            assert connection is not None
            connection.broken = True
            await db.commit()
        action.pages = [events(1, 2)]
        await runner.poll_once(sessions, registry)
        assert len(action.calls) == calls
        assert send.messages == []
        async with sessions() as db:
            saved = await db.get(Workflow, workflow.id)
            assert saved is not None and saved.enabled
            connection = await db.scalar(select(Connection))
            assert connection is not None
            connection.broken = False
            await db.commit()
        await runner.poll_once(sessions, registry)
        assert send.messages == ["Issue 2"]

    asyncio.run(scenario())


def test_broken_reaction_connection_also_suspends_a_public_trigger(
    sessions: async_sessionmaker[AsyncSession],
    nodes: tuple[NodeRegistry, PagedAction, RecordingSend],
) -> None:
    from area_server.catalogue.registry import ServiceDefinition

    registry, action, send = nodes
    registry.register_service(ServiceDefinition("public", "Public", "No credentials"))
    registry.actions["public.new_issue"] = action
    send.id = "hub.comment"
    registry.reactions[send.id] = send

    async def scenario() -> None:
        workflow = await add_workflow(sessions)
        async with sessions() as db:
            saved = await db.get(Workflow, workflow.id)
            assert saved is not None
            definition = deepcopy(saved.definition)
            definition["trigger"]["type"] = "public.new_issue"
            definition["steps"][0]["type"] = "hub.comment"
            saved.definition = definition
            saved.trigger_type = "public.new_issue"
            connection = await db.scalar(select(Connection))
            assert connection is not None
            connection.broken = True
            db.add(
                Run(
                    workflow_id=workflow.id,
                    status="pending",
                    definition=definition,
                    trigger_output={"title": "Waiting"},
                )
            )
            await db.commit()
        await runner.poll_once(sessions, registry)
        assert action.calls == []
        assert send.messages == []
        assert [run.status for run in await history(sessions)] == ["pending"]

    asyncio.run(scenario())


def test_token_expiring_between_reactions_is_refreshed_before_use(
    sessions: async_sessionmaker[AsyncSession],
    nodes: tuple[NodeRegistry, PagedAction, RecordingSend],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    import httpx2
    from sqlalchemy import text

    registry, action, _ = nodes
    tokens: list[str | None] = []
    refresh_requests: list[httpx2.Request] = []
    original_client = httpx2.AsyncClient

    def provider(request: httpx2.Request) -> httpx2.Response:
        refresh_requests.append(request)
        return httpx2.Response(200, json={"access_token": "renewed", "expires_in": 3600})

    monkeypatch.setenv("HUB_CLIENT_ID", "client")
    monkeypatch.setenv("HUB_CLIENT_SECRET", "secret")
    monkeypatch.setattr(
        httpx2,
        "AsyncClient",
        lambda **kwargs: original_client(transport=httpx2.MockTransport(provider), **kwargs),
    )

    class ExpireToken(RecordingSend):
        async def execute(self, params: SendParams, context: NodeContext) -> dict[str, Any]:
            if params.message == "expire":
                async with sessions() as db:
                    await db.execute(
                        text("UPDATE connections SET expires_at = now() - interval '1 second'")
                    )
                    await db.commit()
            else:
                tokens.append(context.access_token)
            return {"id": "sent"}

    reaction = ExpireToken()
    registry.reactions["local.send"] = reaction
    oauth_reaction = ExpireToken()
    oauth_reaction.id = "hub.comment"
    registry.reactions["hub.comment"] = oauth_reaction

    async def scenario() -> None:
        workflow = await add_workflow(sessions)
        async with sessions() as db:
            saved = await db.get(Workflow, workflow.id)
            assert saved is not None
            definition = deepcopy(saved.definition)
            definition["steps"] = [
                {"id": "expire", "type": "local.send", "params": {"message": "expire"}},
                {"id": "send", "type": "hub.comment", "params": {"message": "deliver"}},
            ]
            saved.definition = definition
            connection = await db.scalar(select(Connection))
            assert connection is not None
            connection.refresh_token = "refresh"
            await db.commit()
        await runner.poll_once(sessions, registry)
        action.pages = [events(1)]
        await runner.poll_once(sessions, registry)
        assert tokens == ["renewed"]
        assert len(refresh_requests) == 1
        assert [run.status for run in await history(sessions)] == ["succeeded"]

    asyncio.run(scenario())
