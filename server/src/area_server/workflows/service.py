"""Saving and loading workflows. Only this module writes `trigger_type` (copy of `trigger.type`)."""

from typing import Any
from uuid import UUID

from sqlalchemy import delete, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from area_server.catalogue.registry import NodeRegistry
from area_server.connections.service import connected_services
from area_server.errors import ApiError
from area_server.hooks.models import HookState, SeenEvent
from area_server.runs.models import Run
from area_server.workflows import models
from area_server.workflows.graph import compile_workflow
from area_server.workflows.schemas import Workflow, WorkflowInput, WorkflowSummary
from area_server.workflows.validation import ensure_connected, ensure_valid


def _definition(doc: WorkflowInput) -> dict[str, Any]:
    # `enabled` lives only in its column, so PATCH never rewrites the document
    return doc.model_dump(mode="json", by_alias=True, exclude={"enabled"})


def _to_schema(row: models.Workflow) -> Workflow:
    return Workflow.model_validate(
        row.definition
        | {
            "enabled": row.enabled,
            "id": row.id,
            "created_at": row.created_at,
            "updated_at": row.updated_at,
        }
    )


async def _owned(db: AsyncSession, user_id: UUID, workflow_id: UUID) -> models.Workflow:
    """Someone else's workflow is a 404 too, so ids can't be probed."""
    row = await db.scalar(
        select(models.Workflow).where(
            models.Workflow.id == workflow_id, models.Workflow.user_id == user_id
        )
    )
    if row is None:
        raise ApiError(404, "not_found", "Workflow not found")
    return row


async def _saved(db: AsyncSession, row: models.Workflow) -> Workflow:
    await db.commit()
    # Timestamps are set by the database
    await db.refresh(row)
    return _to_schema(row)


async def list_workflows(db: AsyncSession, user_id: UUID) -> list[WorkflowSummary]:
    last_run = (
        select(Run.status, Run.created_at)
        .where(Run.workflow_id == models.Workflow.id)
        .order_by(Run.created_at.desc(), Run.id.desc())
        .limit(1)
        .lateral()
    )
    rows = await db.execute(
        select(models.Workflow, last_run.c.status, last_run.c.created_at)
        .outerjoin(last_run, true())
        .where(models.Workflow.user_id == user_id, models.Workflow.archived.is_(False))
        .order_by(models.Workflow.updated_at.desc(), models.Workflow.id)
    )
    return [
        WorkflowSummary(
            id=row.id,
            name=row.definition["name"],
            enabled=row.enabled,
            trigger_type=row.trigger_type,
            updated_at=row.updated_at,
            last_run_status=status,
            last_run_at=run_at,
        )
        for row, status, run_at in rows
    ]


async def get(db: AsyncSession, user_id: UUID, workflow_id: UUID) -> Workflow:
    return _to_schema(await _owned(db, user_id, workflow_id))


async def create(
    db: AsyncSession, registry: NodeRegistry, user_id: UUID, doc: WorkflowInput
) -> Workflow:
    ensure_valid(compile_workflow(doc), registry, await connected_services(db, user_id))
    row = models.Workflow(
        user_id=user_id,
        enabled=doc.enabled,
        trigger_type=doc.trigger.type,
        definition=_definition(doc),
    )
    db.add(row)
    return await _saved(db, row)


async def replace(
    db: AsyncSession, registry: NodeRegistry, user_id: UUID, workflow_id: UUID, doc: WorkflowInput
) -> Workflow:
    row = await _owned(db, user_id, workflow_id)
    if row.archived:
        raise ApiError(409, "conflict", "Archived workflows cannot be edited")
    ensure_valid(compile_workflow(doc), registry, await connected_services(db, user_id))
    if row.definition["trigger"] != _definition(doc)["trigger"]:
        # A new trigger starts from scratch: events seen by the old one mean nothing now
        await db.execute(delete(HookState).where(HookState.workflow_id == row.id))
        await db.execute(delete(SeenEvent).where(SeenEvent.workflow_id == row.id))
    elif row.enabled != doc.enabled:
        await db.execute(delete(HookState).where(HookState.workflow_id == row.id))
    row.oauth_suspended = False
    row.enabled = doc.enabled
    row.trigger_type = doc.trigger.type
    row.definition = _definition(doc)
    return await _saved(db, row)


async def set_enabled(
    db: AsyncSession, registry: NodeRegistry, user_id: UUID, workflow_id: UUID, enabled: bool
) -> Workflow:
    row = await _owned(db, user_id, workflow_id)
    if row.archived and enabled:
        raise ApiError(409, "conflict", "Archived workflows cannot be enabled")
    if enabled:
        graph = compile_workflow(_to_schema(row))
        ensure_connected(graph, registry, await connected_services(db, user_id))
    if row.enabled != enabled:
        # Reactivation establishes a fresh baseline; keep seen ids as a deduplication guard.
        await db.execute(delete(HookState).where(HookState.workflow_id == row.id))
    row.oauth_suspended = False
    row.enabled = enabled
    return await _saved(db, row)


async def remove(db: AsyncSession, user_id: UUID, workflow_id: UUID) -> None:
    """Runs, steps and hook state go with it (`ON DELETE CASCADE`)."""
    await db.delete(await _owned(db, user_id, workflow_id))
    await db.commit()


async def archive(db: AsyncSession, user_id: UUID, workflow_id: UUID) -> None:
    row = await _owned(db, user_id, workflow_id)
    row.enabled = False
    row.oauth_suspended = False
    row.archived = True
    await db.commit()
