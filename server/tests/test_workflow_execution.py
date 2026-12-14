import asyncio
from copy import deepcopy
from typing import Any
from unittest.mock import AsyncMock, Mock
from uuid import uuid7

import pytest
from fake_nodes import HUB_OAUTH
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine

from area_server.auth.models import User
from area_server.catalogue.nodes import Event, NodeContext, ReactionDefinition
from area_server.catalogue.registry import NodeRegistry, ServiceDefinition, create_registry
from area_server.catalogue.schemas import OutputKey
from area_server.runs.models import Run, RunStep
from area_server.workflows.engine import execute_workflow
from area_server.workflows.graph import compile_workflow
from area_server.workflows.models import Workflow
from area_server.workflows.schemas import WorkflowInput


class EchoParams(BaseModel):
    message: str = Field(min_length=1)


class Echo(ReactionDefinition[EchoParams]):
    id = "fake.echo"
    name = "Echo"
    description = "Test-only reaction"
    params_model = EchoParams

    def __init__(self) -> None:
        self.outputs = [OutputKey(key="message", type="string", description="Resolved message")]
        self.calls: list[tuple[str, NodeContext]] = []

    async def execute(self, params: EchoParams, context: NodeContext) -> dict[str, Any]:
        self.calls.append((params.message, context))
        if params.message == "fail":
            raise RuntimeError("service unavailable")
        return {"message": params.message}


def registry_with_echo() -> tuple[NodeRegistry, Echo]:
    registry = create_registry()
    registry.register_service(ServiceDefinition("fake", "Fake", "Test-only service"))
    echo = Echo()
    registry.register_node(echo)
    return registry, echo


def reaction(node_id: str, message: str) -> dict[str, Any]:
    return {"id": node_id, "type": "fake.echo", "params": {"message": message}}


def document(
    *,
    condition: bool = False,
    empty_then: bool = False,
    empty_else: bool = False,
    message: str = "{{ trigger.title }}",
) -> WorkflowInput:
    doc: dict[str, Any] = {
        "name": "Test workflow",
        "trigger": {"type": "fake.event"},
        "steps": [reaction("first", message), reaction("second", "Copy: {{ first.message }}")],
    }
    if condition:
        doc["condition"] = {
            "id": "check",
            "left": "{{ second.message }}",
            "operator": "equals",
            "right": "Copy: bug",
            "then": [] if empty_then else [reaction("yes", "Then: {{ first.message }}")],
            "else": [] if empty_else else [reaction("no", "Else: {{ trigger.title }}")],
        }
    return WorkflowInput.model_validate(doc)


def workflow_for(doc: WorkflowInput) -> Workflow:
    return Workflow(
        id=uuid7(),
        user_id=uuid7(),
        enabled=True,
        trigger_type=doc.trigger.type,
        definition=doc.model_dump(by_alias=True, exclude={"enabled"}),
    )


@pytest.fixture
def db() -> Mock:
    # Keep committed snapshots, so assertions distinguish saved state from ORM mutations.
    session = Mock(spec=AsyncSession)
    session.rows = []
    session.history = []

    def add(row: Run | RunStep) -> None:
        if isinstance(row, Run):
            row.id = uuid7()
        session.rows.append(row)

    async def commit() -> None:
        session.history.append(deepcopy(session.rows))

    session.add.side_effect = add
    session.commit = AsyncMock(side_effect=commit)
    return session


@pytest.mark.parametrize(
    ("with_condition", "title", "empty_then", "empty_else", "expected_branch", "expected_nodes"),
    [
        (False, "bug", False, False, None, ["trigger", "first", "second"]),
        (True, "bug", False, False, "then", ["trigger", "first", "second", "check", "yes"]),
        (True, "feature", False, False, "else", ["trigger", "first", "second", "check", "no"]),
        (True, "bug", True, False, "then", ["trigger", "first", "second", "check"]),
        (True, "feature", False, True, "else", ["trigger", "first", "second", "check"]),
    ],
)
def test_execution_follows_one_path(
    db: Mock,
    with_condition: bool,
    title: str,
    empty_then: bool,
    empty_else: bool,
    expected_branch: str | None,
    expected_nodes: list[str],
) -> None:
    doc = document(condition=with_condition, empty_then=empty_then, empty_else=empty_else)
    workflow = workflow_for(doc)
    registry, echo = registry_with_echo()
    event = Event("event-1", {"title": title})
    context = NodeContext(access_token="test-token")
    run = asyncio.run(
        execute_workflow(db, workflow, compile_workflow(doc), event, registry, {"fake": context})
    )

    saved_run, *steps = db.history[-1]
    assert saved_run.status == run.status == "succeeded"
    assert saved_run.branch == expected_branch
    assert saved_run.error is None
    assert saved_run.started_at <= saved_run.finished_at
    assert saved_run.trigger_output == event.output
    assert [s.node_id for s in steps] == expected_nodes
    assert [s.position for s in steps] == list(range(len(steps)))
    assert all(s.status == "succeeded" and s.error is None for s in steps)
    assert all(saved_run.started_at <= s.started_at <= s.finished_at for s in steps)
    assert all(s.finished_at <= saved_run.finished_at for s in steps)
    assert steps[1].output == {"message": title}
    assert steps[2].output == {"message": f"Copy: {title}"}
    if with_condition:
        assert steps[3].output == {"result": expected_branch == "then"}
    assert all(c == context for _, c in echo.calls)
    assert len(echo.calls) == len([n for n in expected_nodes if n not in {"trigger", "check"}])
    assert db.history[0][0].status == "running"
    assert db.history[0][0].finished_at is None
    assert len(db.history) == len(steps) + 1
    assert all(rows[0].status == "running" for rows in db.history[:-1])

    workflow.definition["name"] = "Edited later"
    event.output["title"] = "Edited later"
    assert run.definition["name"] == "Test workflow"
    assert run.trigger_output == {"title": title}


@pytest.mark.parametrize(
    ("message", "expected_error", "call_count"),
    [
        ("fail", "RuntimeError: service unavailable", 1),
        ("{{ trigger.missing }}", "Missing key path value: trigger.missing", 0),
        ("", "ValidationError", 0),
    ],
)
def test_failure_stops_before_later_nodes(
    db: Mock, message: str, expected_error: str, call_count: int
) -> None:
    doc = document(condition=True, message=message)
    registry, echo = registry_with_echo()
    run = asyncio.run(
        execute_workflow(
            db, workflow_for(doc), compile_workflow(doc), Event("1", {"title": "bug"}), registry
        )
    )
    saved_run, trigger, failed = db.history[-1]
    assert saved_run.status == run.status == "failed"
    assert saved_run.branch is None
    assert expected_error in saved_run.error
    assert trigger.status == "succeeded"
    assert failed.node_id == "first"
    assert failed.status == "failed"
    assert failed.output is None
    assert failed.error == saved_run.error
    assert failed.started_at <= failed.finished_at == saved_run.finished_at
    assert len(echo.calls) == call_count  # No retry, no second reaction or condition.


def test_condition_failure_is_saved(db: Mock) -> None:
    doc = document(condition=True)
    assert doc.condition is not None
    doc.condition.left = "{{ trigger.missing }}"
    registry, echo = registry_with_echo()
    run = asyncio.run(
        execute_workflow(
            db, workflow_for(doc), compile_workflow(doc), Event("1", {"title": "bug"}), registry
        )
    )
    assert run.status == "failed"
    assert run.branch is None
    assert db.history[-1][-1].node_id == "check"
    assert db.history[-1][-1].status == "failed"
    assert len(echo.calls) == 2


def test_failure_keeps_previous_successes(db: Mock) -> None:
    doc = document(condition=True)
    doc.steps[1].params["message"] = "fail"
    registry, echo = registry_with_echo()
    run = asyncio.run(
        execute_workflow(
            db, workflow_for(doc), compile_workflow(doc), Event("1", {"title": "bug"}), registry
        )
    )
    assert run.status == "failed"
    _, trigger, first, second = db.history[-1]
    assert trigger.status == first.status == "succeeded"
    assert first.output == {"message": "bug"}
    assert second.status == "failed"
    assert [message for message, _ in echo.calls] == ["bug", "fail"]
    assert db.history[-2][-1].output == {"message": "bug"}


def test_missing_credentials_fail_before_service_call(db: Mock) -> None:
    doc = document()
    registry, echo = registry_with_echo()
    registry.services["fake"] = ServiceDefinition("fake", "Fake", "Test-only service", HUB_OAUTH)
    run = asyncio.run(
        execute_workflow(
            db, workflow_for(doc), compile_workflow(doc), Event("1", {"title": "bug"}), registry
        )
    )
    assert run.status == "failed"
    assert run.error == "ValueError: Missing credentials for service: fake"
    assert echo.calls == []


def test_database_failure_propagates(db: Mock) -> None:
    db.commit.side_effect = RuntimeError("database unavailable")
    doc = document()
    registry, echo = registry_with_echo()
    with pytest.raises(RuntimeError, match="database unavailable"):
        asyncio.run(
            execute_workflow(db, workflow_for(doc), compile_workflow(doc), Event("1", {}), registry)
        )
    assert echo.calls == []


@pytest.mark.parametrize("message", ["bug", "fail"])
def test_history_is_persisted_in_postgres(db_url: str, message: str) -> None:
    async def scenario() -> None:
        engine = create_async_engine(db_url)
        try:
            async with AsyncSession(engine, expire_on_commit=False) as session:
                user = User(email=f"engine-{uuid7()}@example.com", password_hash="x")
                session.add(user)
                await session.flush()
                doc = document(condition=True, message=message)
                workflow = workflow_for(doc)
                workflow.user_id = user.id
                session.add(workflow)
                await session.commit()
                registry, _ = registry_with_echo()
                run = await execute_workflow(
                    session, workflow, compile_workflow(doc), Event("1", {"title": "bug"}), registry
                )
                run_id = run.id

            # A different session must see the final history, including a failed step.
            async with AsyncSession(engine) as session:
                saved = await session.get(Run, run_id)
                assert saved is not None
                assert saved.status == ("failed" if message == "fail" else "succeeded")
                assert saved.definition == workflow.definition
                assert saved.trigger_output == {"title": "bug"}
                assert saved.started_at is not None and saved.finished_at is not None
                steps = list(
                    await session.scalars(
                        select(RunStep).where(RunStep.run_id == run_id).order_by(RunStep.position)
                    )
                )
                assert [s.node_id for s in steps] == (
                    ["trigger", "first"]
                    if message == "fail"
                    else ["trigger", "first", "second", "check", "yes"]
                )
                assert steps[-1].status == saved.status
                assert steps[-1].error == saved.error
                assert all(s.finished_at is not None for s in steps)
                assert steps[-1].output == (None if message == "fail" else {"message": "Then: bug"})
        finally:
            await engine.dispose()

    asyncio.run(scenario())
