"""Workflow document, as clients send and receive it.

The shape itself enforces the subject's structure rules:
- the main chain is linear (`steps` is a list);
- at most one condition, always last, so branches end the workflow and never merge;
- branches hold reactions only, so conditions cannot nest;
- no maximum number of reactions.

Checks that need the catalogue (node types exist, params valid, key paths
point to declared outputs, services connected) run on save, server-side.
"""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator

from area_server.catalogue.schemas import ConditionOperator
from area_server.runs.schemas import RunStatus

NodeId = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{0,31}$")]
ParamValue = str | int | float | bool
"""Strings may contain key paths, e.g. `"New issue: {{ trigger.title }}"`."""

TRIGGER_ID = "trigger"


class _Strict(BaseModel):
    model_config = ConfigDict(extra="forbid")


class Trigger(_Strict):
    """The action. Its outputs are referenced as `{{ trigger.<key> }}`."""

    type: str
    params: dict[str, ParamValue] = {}


class Reaction(_Strict):
    id: NodeId
    type: str
    params: dict[str, ParamValue] = {}


class Condition(_Strict):
    model_config = ConfigDict(populate_by_name=True)

    id: NodeId
    left: str
    """Usually one key path, e.g. `{{ trigger.label }}`."""
    operator: ConditionOperator
    right: str
    then: list[Reaction]
    else_: list[Reaction] = Field(alias="else")


class WorkflowInput(_Strict):
    schema_version: Literal[1] = 1
    """Format of this document. Bumped when the shape changes, so old saved
    workflows can still be read and migrated."""
    name: str = Field(min_length=1, max_length=100)
    enabled: bool = True
    trigger: Trigger
    steps: list[Reaction]
    """Reactions run in order before the condition (if any)."""
    condition: Condition | None = None

    @model_validator(mode="after")
    def _check_structure(self) -> "WorkflowInput":
        ids = [s.id for s in self.steps]
        if self.condition:
            c = self.condition
            ids += [c.id] + [r.id for r in c.then] + [r.id for r in c.else_]
        if TRIGGER_ID in ids:
            raise ValueError(f"node id '{TRIGGER_ID}' is reserved")
        if len(ids) != len(set(ids)):
            raise ValueError("node ids must be unique")
        reactions = len(self.steps)
        if self.condition:
            reactions += len(self.condition.then) + len(self.condition.else_)
        if reactions == 0:
            raise ValueError("a workflow needs at least one reaction")
        return self


class Workflow(WorkflowInput):
    id: UUID
    created_at: datetime
    updated_at: datetime


class WorkflowSummary(BaseModel):
    id: UUID
    name: str
    enabled: bool
    trigger_type: str
    updated_at: datetime
    last_run_status: RunStatus | None
    last_run_at: datetime | None


class WorkflowPatch(_Strict):
    enabled: bool
