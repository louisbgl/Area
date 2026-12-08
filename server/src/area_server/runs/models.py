from datetime import datetime
from typing import Any, Literal, get_args
from uuid import UUID

from sqlalchemy import Enum, ForeignKey, Index
from sqlalchemy.orm import Mapped, mapped_column

from area_server.db import Base, CreatedAt, UuidPk, WorkflowFk
from area_server.runs.schemas import RunStatus, StepStatus

Branch = Literal["then", "else"]


def _text_enum(literal: Any, name: str) -> Enum:
    """`text` + CHECK, not a postgres enum: Alembic handles them badly."""
    return Enum(*get_args(literal), name=name, native_enum=False, create_constraint=True)


class Run(Base):
    __tablename__ = "runs"
    __table_args__ = (
        Index("ix_runs_workflow_id_created_at", "workflow_id", "created_at", "id"),
        Index("ix_runs_pending", "created_at", postgresql_where="status = 'pending'"),
    )

    id: Mapped[UuidPk]
    workflow_id: Mapped[WorkflowFk]
    status: Mapped[str] = mapped_column(_text_enum(RunStatus, "run_status"), default="pending")
    definition: Mapped[dict[str, Any]]
    trigger_output: Mapped[dict[str, Any]]
    branch: Mapped[str | None] = mapped_column(_text_enum(Branch, "branch"))
    error: Mapped[str | None]
    created_at: Mapped[CreatedAt]
    started_at: Mapped[datetime | None]
    finished_at: Mapped[datetime | None]


class RunStep(Base):
    __tablename__ = "run_steps"

    run_id: Mapped[UUID] = mapped_column(
        ForeignKey("runs.id", ondelete="CASCADE"), primary_key=True
    )
    position: Mapped[int] = mapped_column(primary_key=True)
    node_id: Mapped[str]
    status: Mapped[str] = mapped_column(_text_enum(StepStatus, "step_status"))
    output: Mapped[dict[str, Any] | None]
    error: Mapped[str | None]
    started_at: Mapped[datetime]
    finished_at: Mapped[datetime | None]
