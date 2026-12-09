from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import BaseModel

RunStatus = Literal["pending", "running", "succeeded", "failed"]
StepStatus = Literal["succeeded", "failed", "skipped"]


class RunSummary(BaseModel):
    id: UUID
    workflow_id: UUID
    status: RunStatus
    started_at: datetime
    finished_at: datetime | None


class Step(BaseModel):
    node_id: str
    status: StepStatus
    started_at: datetime
    finished_at: datetime | None
    output: dict[str, Any]
    """The keys the node published."""
    error: str | None


class Run(RunSummary):
    trigger_output: dict[str, Any]
    branch: Literal["then", "else"] | None
    """Branch taken at the condition, if the workflow has one and reached it."""
    steps: list[Step]


class RunPage(BaseModel):
    items: list[RunSummary]
    next_cursor: str | None
    """Pass as `cursor` to get older runs. `null` on the last page."""
