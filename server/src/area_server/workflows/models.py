from typing import Any

from sqlalchemy import Index
from sqlalchemy.orm import Mapped

from area_server.db import Base, CreatedAt, UpdatedAt, UserFk, UuidPk


class Workflow(Base):
    __tablename__ = "workflows"
    __table_args__ = (
        Index("ix_workflows_trigger_type_enabled", "trigger_type", postgresql_where="enabled"),
    )

    id: Mapped[UuidPk]
    user_id: Mapped[UserFk]
    enabled: Mapped[bool]
    trigger_type: Mapped[str]
    definition: Mapped[dict[str, Any]]
    created_at: Mapped[CreatedAt]
    updated_at: Mapped[UpdatedAt]
