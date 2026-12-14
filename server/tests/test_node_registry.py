import asyncio
from collections.abc import Mapping
from typing import Any

import pytest
from fastapi.testclient import TestClient
from pydantic import BaseModel, ValidationError

from area_server.catalogue.nodes import (
    ActionDefinition,
    Event,
    EventBatch,
    NodeContext,
    ReactionDefinition,
)
from area_server.catalogue.registry import NodeRegistry, ServiceDefinition
from area_server.catalogue.schemas import About, OutputKey
from area_server.connections.oauth2 import OAuth2Config
from area_server.main import app

OAUTH = OAuth2Config("https://dummy.example/authorize", "https://dummy.example/token", ())


class Params(BaseModel):
    message: str


class DummyAction(ActionDefinition[Params]):
    id = "dummy.event"
    name = "Dummy event"
    description = "Test action"
    params_model = Params

    def __init__(self) -> None:
        self.outputs = [OutputKey(key="message", type="string", description="Event message")]

    async def poll(
        self, params: Params, context: NodeContext, cursor: Mapping[str, Any] | None
    ) -> EventBatch:
        events = [] if cursor is None else [Event(id="event-1", output={"message": params.message})]
        return EventBatch(events=events, cursor={"after": "event-1"})


class DummyReaction(ReactionDefinition[Params]):
    id = "dummy.send"
    name = "Dummy reaction"
    description = "Test reaction"
    params_model = Params

    def __init__(self) -> None:
        self.outputs = [OutputKey(key="message", type="string", description="Sent message")]

    async def execute(self, params: Params, context: NodeContext) -> dict[str, Any]:
        return {"message": params.message}


class Equals:
    def evaluate(self, left: str, right: str) -> bool:
        return left == right


@pytest.fixture
def registry() -> NodeRegistry:
    registry = NodeRegistry()
    registry.register_service(ServiceDefinition("dummy", "Dummy", "Test service"))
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
        registry.register_service(ServiceDefinition("dummy", "Other", "Other", OAUTH))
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


@pytest.mark.parametrize("node_type", [DummyAction, DummyReaction])
@pytest.mark.parametrize("values", [{}, {"message": None}, {"message": 123}])
def test_invalid_params_are_rejected(
    node_type: type[DummyAction] | type[DummyReaction], values: dict[str, Any]
) -> None:
    with pytest.raises(ValidationError) as error:
        node_type().validate_params(values)
    assert error.value.errors()[0]["loc"] == ("message",)


def test_reaction_executes_with_validated_params_through_registry(registry: NodeRegistry) -> None:
    registry.register_node(DummyReaction())
    reaction = registry.reactions["dummy.send"]
    params = reaction.validate_params({"message": "Hello"})

    result = asyncio.run(reaction.execute(params, NodeContext()))

    assert isinstance(params, Params)
    assert result == {"message": "Hello"}
    assert set(result) == {output.key for output in reaction.outputs}


def test_action_initializes_then_polls_through_registry(registry: NodeRegistry) -> None:
    registry.register_node(DummyAction())
    action = registry.actions["dummy.event"]
    params = action.validate_params({"message": "New event"})

    baseline = asyncio.run(action.poll(params, NodeContext(), None))
    batch = asyncio.run(action.poll(params, NodeContext(), baseline.cursor))

    assert baseline.events == []
    assert batch.events == [Event(id="event-1", output={"message": "New event"})]
    assert batch.cursor == {"after": "event-1"}
    assert set(batch.events[0].output) == {output.key for output in action.outputs}


def test_reaction_failure_reaches_the_caller(registry: NodeRegistry) -> None:
    class FailingReaction(DummyReaction):
        async def execute(self, params: Params, context: NodeContext) -> dict[str, Any]:
            raise RuntimeError("Service unavailable")

    registry.register_node(FailingReaction())
    reaction = registry.reactions["dummy.send"]
    params = reaction.validate_params({"message": "Hello"})

    with pytest.raises(RuntimeError, match="Service unavailable"):
        asyncio.run(reaction.execute(params, NodeContext()))


def test_about_is_public_and_lists_only_available_features() -> None:
    with TestClient(app) as client:
        response = client.get("/about.json")

    assert response.status_code == 200
    about = About.model_validate(response.json())
    registry: NodeRegistry = app.state.node_registry
    assert about.version == 1
    assert [service.id for service in about.services] == list(registry.services)
    assert about.oidc_providers == []
    assert about.condition_operators == ["equals", "not_equals", "contains", "not_contains"]


def test_registered_nodes_appear_in_about_without_changing_the_route() -> None:
    with TestClient(app) as client:
        registry: NodeRegistry = app.state.node_registry
        registry.register_service(ServiceDefinition("dummy", "Dummy", "Test service"))
        registry.register_service(ServiceDefinition("other", "Other", "Empty service", OAUTH))
        action, reaction = DummyAction(), DummyReaction()
        action.outputs = [OutputKey(key="title", type="string", description="Event title")]
        registry.register_node(action)
        registry.register_node(reaction)
        response = client.get("/about.json")

    assert response.status_code == 200
    about = About.model_validate(response.json())
    services = {service.id: service for service in about.services}
    service, other = services["dummy"], services["other"]
    assert service.actions == [action.to_catalogue()]
    assert service.reactions == [reaction.to_catalogue()]
    assert service.actions[0].params["required"] == ["message"]
    assert service.actions[0].params["properties"]["message"]["type"] == "string"
    assert service.actions[0].outputs[0].key == "title"
    assert other.actions == []
    assert other.reactions == []
    assert "access_token" not in response.text


def test_startup_creates_a_fresh_registry() -> None:
    with TestClient(app):
        first: NodeRegistry = app.state.node_registry
        first.register_service(ServiceDefinition("dummy", "Dummy", "Test service"))

    with TestClient(app) as client:
        assert app.state.node_registry is not first
        services = client.get("/about.json").json()["services"]
        assert "dummy" not in [service["id"] for service in services]


@pytest.mark.parametrize(
    ("operator", "left", "right", "expected"),
    [
        ("equals", "bug", "bug", True),
        ("equals", "Bug", "bug", False),
        ("not_equals", "bug", "bug", False),
        ("not_equals", "feature", "bug", True),
        ("contains", "a bug report", "bug", True),
        ("contains", "feature", "bug", False),
        ("not_contains", "a bug report", "bug", False),
        ("not_contains", "feature", "bug", True),
    ],
)
def test_advertised_conditions_can_be_evaluated(
    operator: str, left: str, right: str, expected: bool
) -> None:
    with TestClient(app):
        registry: NodeRegistry = app.state.node_registry
        conditions = {str(key): value for key, value in registry.conditions.items()}
        assert conditions[operator].evaluate(left, right) is expected
