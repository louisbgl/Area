from typing import Any

from sqlalchemy.orm import Mapped, mapped_column

from area_server.db import Base, CreatedAt, UpdatedAt, WorkflowFk


class HookState(Base):
    __tablename__ = "hook_states"

    workflow_id: Mapped[WorkflowFk] = mapped_column(primary_key=True)
    cursor: Mapped[dict[str, Any]]
    updated_at: Mapped[UpdatedAt]


class SeenEvent(Base):
    __tablename__ = "seen_events"

    workflow_id: Mapped[WorkflowFk] = mapped_column(primary_key=True)
    event_id: Mapped[str] = mapped_column(primary_key=True)
    seen_at: Mapped[CreatedAt]
