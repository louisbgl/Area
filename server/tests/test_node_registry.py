from collections.abc import Mapping
from typing import Any

import pytest
from pydantic import BaseModel

from area_server.catalogue.nodes import (
    ActionDefinition,
    EventBatch,
    NodeContext,
    ReactionDefinition,
)
from area_server.catalogue.registry import NodeRegistry, ServiceDefinition
from area_server.catalogue.schemas import OutputKey


class Params(BaseModel):
    message: str


class DummyAction(ActionDefinition[Params]):
    id = "dummy.event"
    name = "Dummy event"
    description = "Test action"
    params_model = Params

    def __init__(self) -> None:
        self.outputs: list[OutputKey] = []

    async def poll(
        self, params: Params, context: NodeContext, cursor: Mapping[str, Any] | None
    ) -> EventBatch:
        return EventBatch(events=[], cursor={})


class DummyReaction(ReactionDefinition[Params]):
    id = "dummy.send"
    name = "Dummy reaction"
    description = "Test reaction"
    params_model = Params

    def __init__(self) -> None:
        self.outputs: list[OutputKey] = []

    async def execute(self, params: Params, context: NodeContext) -> dict[str, Any]:
        return {}


class Equals:
    def evaluate(self, left: str, right: str) -> bool:
        return left == right


@pytest.fixture
def registry() -> NodeRegistry:
    registry = NodeRegistry()
    registry.register_service(ServiceDefinition("dummy", "Dummy", "Test service", "none"))
    return registry


def test_registered_definitions_are_available_by_id(registry: NodeRegistry) -> None:
    action, reaction, condition = DummyAction(), DummyReaction(), Equals()
    registry.register_node(action)
    registry.register_node(reaction)
    registry.register_condition("equals", condition)

    assert registry.services["dummy"].auth == "none"
    assert registry.actions[action.id] is action
    assert registry.reactions[reaction.id] is reaction
    assert registry.conditions["equals"] is condition


def test_duplicate_service_does_not_replace_original(registry: NodeRegistry) -> None:
    original = registry.services["dummy"]
    with pytest.raises(ValueError, match="Service already registered"):
        registry.register_service(ServiceDefinition("dummy", "Other", "Other", "oauth2"))
    assert registry.services["dummy"] is original


def test_node_id_is_unique_across_categories(registry: NodeRegistry) -> None:
    action = DummyAction()
    registry.register_node(action)
    reaction = DummyReaction()
    reaction.id = action.id

    with pytest.raises(ValueError, match="Node already registered"):
        registry.register_node(reaction)
    assert registry.actions[action.id] is action
    assert not registry.reactions


def test_duplicate_condition_is_rejected(registry: NodeRegistry) -> None:
    original = Equals()
    registry.register_condition("equals", original)
    with pytest.raises(ValueError, match="Condition already registered"):
        registry.register_condition("equals", Equals())
    assert registry.conditions["equals"] is original


def test_node_requires_a_registered_service() -> None:
    registry = NodeRegistry()
    with pytest.raises(ValueError, match="Unknown service"):
        registry.register_node(DummyAction())
    assert not registry.actions


@pytest.mark.parametrize("node_id", ["dummy", "dummy."])
def test_node_requires_a_service_and_name(registry: NodeRegistry, node_id: str) -> None:
    action = DummyAction()
    action.id = node_id
    with pytest.raises(ValueError, match="Node id must have the form"):
        registry.register_node(action)
    assert not registry.actions


def test_unknown_node_lookup_fails(registry: NodeRegistry) -> None:
    with pytest.raises(KeyError):
        registry.actions["dummy.unknown"]


def test_registries_are_independent(registry: NodeRegistry) -> None:
    other = NodeRegistry()
    registry.register_node(DummyAction())
    assert not other.services
    assert not other.actions
