"""Contracts for node implementations, independent of HTTP routes and database models."""

from abc import ABC, abstractmethod
from collections.abc import Mapping
from dataclasses import dataclass, field
from typing import Any, Protocol

from pydantic import BaseModel

from area_server.catalogue.schemas import NodeType, OutputKey


@dataclass(frozen=True)
class NodeContext:
    # Credentials are supplied by the caller, never by workflow parameters.
    access_token: str | None = field(default=None, repr=False)


@dataclass(frozen=True)
class Event:
    id: str
    """Stable service event id, used by the hook runner to prevent duplicate runs."""
    output: dict[str, Any]


@dataclass(frozen=True)
class EventBatch:
    events: list[Event]
    cursor: dict[str, Any]
    """Next hook state. The caller saves it only after processing all events."""


class NodeDefinition[Params: BaseModel](ABC):
    id: str
    name: str
    description: str
    params_model: type[Params]
    outputs: list[OutputKey]

    def validate_params(self, values: Mapping[str, Any]) -> Params:
        return self.params_model.model_validate(values)

    def to_catalogue(self) -> NodeType:
        return NodeType(
            id=self.id,
            name=self.name,
            description=self.description,
            params=self.params_model.model_json_schema(),
            outputs=self.outputs,
        )


class ActionDefinition[Params: BaseModel](NodeDefinition[Params]):
    @abstractmethod
    async def poll(
        self, params: Params, context: NodeContext, cursor: Mapping[str, Any] | None
    ) -> EventBatch:
        """Return detected events and next state; do not persist or start runs.

        A missing cursor means initialization: establish a baseline without
        emitting existing events. The baseline covers every existing event and each
        check every new one; return one batch only after all pages succeed. Event
        ids must remain stable across pages and checks for the same trigger.
        Polling is the initial detection contract.
        """


class ReactionDefinition[Params: BaseModel](NodeDefinition[Params]):
    @abstractmethod
    async def execute(self, params: Params, context: NodeContext) -> dict[str, Any]:
        """Return the declared outputs, or raise on failure.

        The caller resolves key paths before validating and executing parameters.
        """


class ConditionDefinition(Protocol):
    def evaluate(self, left: str, right: str) -> bool:
        """Evaluate resolved operands; the registry will key conditions by operator."""
