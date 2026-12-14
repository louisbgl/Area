"""Read-only run history, scoped to the workflow owner."""

from base64 import b64decode, urlsafe_b64encode
from uuid import UUID

from pydantic import AwareDatetime, BaseModel
from sqlalchemy import select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from area_server.errors import ApiError, FieldError
from area_server.runs import models, schemas
from area_server.workflows.models import Workflow


class Cursor(BaseModel):
    workflow_id: UUID
    created_at: AwareDatetime
    id: UUID


def _decode_cursor(value: str, workflow_id: UUID) -> Cursor:
    try:
        cursor = Cursor.model_validate_json(b64decode(value, altchars=b"-_", validate=True))
        if cursor.workflow_id != workflow_id:
            raise ValueError("Cursor belongs to another workflow")
    except ValueError as exc:
        raise ApiError(
            422,
            "validation_failed",
            "Validation failed",
            errors=[FieldError(loc="cursor", code="invalid_cursor", message="Invalid run cursor")],
        ) from exc
    return cursor


async def list_runs(
    db: AsyncSession, user_id: UUID, workflow_id: UUID, limit: int, cursor: str | None
) -> schemas.RunPage:
    owned = await db.scalar(
        select(Workflow.id).where(Workflow.id == workflow_id, Workflow.user_id == user_id)
    )
    if owned is None:
        raise ApiError(404, "not_found", "Workflow not found")

    query = select(models.Run).where(models.Run.workflow_id == workflow_id)
    if cursor is not None:
        after = _decode_cursor(cursor, workflow_id)
        query = query.where(
            tuple_(models.Run.created_at, models.Run.id) < tuple_(after.created_at, after.id)
        )
    rows = list(
        await db.scalars(
            query.order_by(models.Run.created_at.desc(), models.Run.id.desc()).limit(limit + 1)
        )
    )
    next_cursor = None
    if len(rows) > limit:
        rows = rows[:limit]
        last = rows[-1]
        next_cursor = urlsafe_b64encode(
            Cursor(workflow_id=workflow_id, created_at=last.created_at, id=last.id)
            .model_dump_json()
            .encode()
        ).decode()
    return schemas.RunPage(
        items=[schemas.RunSummary.model_validate(row) for row in rows], next_cursor=next_cursor
    )


async def get_run(db: AsyncSession, user_id: UUID, run_id: UUID) -> schemas.Run:
    row = await db.scalar(
        select(models.Run)
        .join(Workflow, Workflow.id == models.Run.workflow_id)
        .where(models.Run.id == run_id, Workflow.user_id == user_id)
    )
    if row is None:
        raise ApiError(404, "not_found", "Run not found")
    steps = await db.scalars(
        select(models.RunStep)
        .where(models.RunStep.run_id == run_id)
        .order_by(models.RunStep.position)
    )
    return schemas.Run(
        **schemas.RunSummary.model_validate(row).model_dump(),
        error=row.error,
        trigger_output=row.trigger_output,
        branch=row.branch,
        steps=[schemas.Step.model_validate(step) for step in steps],
    )
