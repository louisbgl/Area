from collections.abc import Mapping
from typing import Any, Literal

import pytest
from pydantic import BaseModel, ConfigDict

from area_server.catalogue.nodes import (
    ActionDefinition,
    EventBatch,
    NodeContext,
    ReactionDefinition,
)
from area_server.catalogue.registry import NodeRegistry, ServiceDefinition
from area_server.catalogue.schemas import OutputKey
from area_server.errors import ApiError
from area_server.workflows.graph import compile_workflow
from area_server.workflows.schemas import WorkflowInput
from area_server.workflows.validation import ensure_valid, validate_workflow


class IssueParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    repo: str


class NewIssue(ActionDefinition[IssueParams]):
    id = "hub.new_issue"
    name = "New issue"
    description = "Test action"
    params_model = IssueParams

    def __init__(self) -> None:
        self.outputs = [
            OutputKey(key="title", type="string", description="Issue title"),
            OutputKey(key="label", type="string", description="First label"),
        ]

    async def poll(
        self, params: IssueParams, context: NodeContext, cursor: Mapping[str, Any] | None
    ) -> EventBatch:
        raise NotImplementedError


class SendParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str
    count: int = 1
    level: Literal["low", "high"] = "low"


class Send(ReactionDefinition[SendParams]):
    id = "local.send"
    name = "Send"
    description = "Test reaction"
    params_model = SendParams

    def __init__(self) -> None:
        self.outputs = [OutputKey(key="id", type="string", description="Sent id")]

    async def execute(self, params: SendParams, context: NodeContext) -> dict[str, Any]:
        raise NotImplementedError


class Comment(Send):
    id = "hub.comment"


@pytest.fixture
def registry() -> NodeRegistry:
    registry = NodeRegistry()
    registry.register_service(ServiceDefinition("hub", "Hub", "OAuth service", "oauth2"))
    registry.register_service(ServiceDefinition("local", "Local", "No auth", "none"))
    registry.register_node(NewIssue())
    registry.register_node(Send())
    registry.register_node(Comment())
    return registry


def send(node_id: str, message: str = "Hello", **params: Any) -> dict[str, Any]:
    return {"id": node_id, "type": "local.send", "params": {"message": message, **params}}


def document(**changes: Any) -> dict[str, Any]:
    """Valid workflow: trigger, a step, a condition with a reaction in each branch."""
    doc: dict[str, Any] = {
        "name": "Bug alerts",
        "trigger": {"type": "hub.new_issue", "params": {"repo": "team/area"}},
        "steps": [send("first", "New issue: {{ trigger.title }}")],
        "condition": {
            "id": "cond",
            "left": "{{ trigger.label }}",
            "operator": "equals",
            "right": "bug",
            "then": [send("alert", "Bug {{ first.id }}"), send("again", "{{ alert.id }}")],
            "else": [send("other", "Not a bug: {{ trigger.title }}")],
        },
    }
    return doc | changes


def errors(
    registry: NodeRegistry, doc: dict[str, Any], connected: tuple[str, ...] = ("hub",)
) -> list[tuple[str, str]]:
    graph = compile_workflow(WorkflowInput.model_validate(doc))
    return [(error.loc, error.code) for error in validate_workflow(graph, registry, connected)]


def test_valid_workflow_passes(registry: NodeRegistry) -> None:
    assert errors(registry, document()) == []


def test_unknown_types_are_refused(registry: NodeRegistry) -> None:
    doc = document(trigger={"type": "hub.new_issu"})
    doc["condition"]["else"][0]["type"] = "local.sned"

    assert errors(registry, doc) == [
        ("trigger.type", "unknown_node_type"),
        ("condition.else.0.type", "unknown_node_type"),
    ]


def test_action_and_reaction_cannot_swap_places(registry: NodeRegistry) -> None:
    doc = document(trigger={"type": "local.send", "params": {"message": "x"}})
    doc["steps"][0]["type"] = "hub.new_issue"

    assert errors(registry, doc) == [
        ("trigger.type", "wrong_node_kind"),
        ("steps.0.type", "wrong_node_kind"),
    ]


def test_params_are_checked_against_the_node_schema(registry: NodeRegistry) -> None:
    doc = document(
        trigger={"type": "hub.new_issue", "params": {}},
        steps=[{"id": "first", "type": "local.send", "params": {"count": "many", "nope": 1}}],
    )

    assert errors(registry, doc) == [
        ("trigger.params.repo", "missing"),
        ("steps.0.params.message", "missing"),
        ("steps.0.params.count", "int_parsing"),
        ("steps.0.params.nope", "extra_forbidden"),
    ]


def test_param_holding_a_key_path_is_checked_at_run_time(registry: NodeRegistry) -> None:
    doc = document(steps=[send("first", count="{{ trigger.title }}", level="{{ trigger.label }}")])

    assert errors(registry, doc) == []


def test_unknown_param_holding_a_key_path_is_still_refused(registry: NodeRegistry) -> None:
    doc = document(steps=[send("first", nope="{{ trigger.title }}")])

    assert errors(registry, doc) == [("steps.0.params.nope", "extra_forbidden")]


@pytest.mark.parametrize(
    ("message", "code"),
    [
        ("{{ ghost.id }}", "unknown_key_path"),
        ("{{ trigger.body }}", "unknown_key_path"),
        ("{{ trigger }}", "invalid_key_path"),
        ("{{ first.id }}", "unavailable_key_path"),
        ("{{ again.id }}", "unavailable_key_path"),
        ("{{ other.id }}", "unavailable_key_path"),
    ],
    ids=["unknown node", "undeclared key", "malformed", "itself", "later", "branch"],
)
def test_bad_key_paths_are_refused(registry: NodeRegistry, message: str, code: str) -> None:
    doc = document(steps=[send("first", message)])

    assert errors(registry, doc) == [("steps.0.params.message", code)]


def test_branch_cannot_use_the_other_branch(registry: NodeRegistry) -> None:
    doc = document()
    doc["condition"]["then"][0]["params"]["message"] = "{{ other.id }}"

    assert errors(registry, doc) == [("condition.then.0.params.message", "unavailable_key_path")]


def test_condition_has_no_outputs(registry: NodeRegistry) -> None:
    doc = document()
    doc["condition"]["then"][0]["params"]["message"] = "{{ cond.result }}"

    assert errors(registry, doc) == [("condition.then.0.params.message", "unknown_key_path")]


def test_condition_operands_are_checked(registry: NodeRegistry) -> None:
    doc = document()
    doc["condition"]["left"] = "{{ alert.id }}"
    doc["condition"]["right"] = "{{ trigger.nope }}"

    assert errors(registry, doc) == [
        ("condition.left", "unavailable_key_path"),
        ("condition.right", "unknown_key_path"),
    ]


def test_key_path_to_a_node_of_unknown_type_only_reports_the_type(registry: NodeRegistry) -> None:
    doc = document()
    doc["steps"][0]["type"] = "local.nope"

    assert errors(registry, doc) == [("steps.0.type", "unknown_node_type")]


def test_services_must_be_connected(registry: NodeRegistry) -> None:
    doc = document()
    doc["condition"]["then"][1]["type"] = "hub.comment"

    assert errors(registry, doc, connected=()) == [
        ("trigger.type", "service_not_connected"),
        ("condition.then.1.type", "service_not_connected"),
    ]


def test_services_without_auth_need_no_connection(registry: NodeRegistry) -> None:
    doc = document(trigger={"type": "hub.new_issue", "params": {"repo": "x"}})

    assert ("steps.0.type", "service_not_connected") not in errors(registry, doc, connected=())


def test_ensure_valid_raises_a_422_with_every_error(registry: NodeRegistry) -> None:
    doc = document(trigger={"type": "hub.new_issu"}, steps=[send("first", "{{ ghost.id }}")])
    graph = compile_workflow(WorkflowInput.model_validate(doc))

    with pytest.raises(ApiError) as error:
        ensure_valid(graph, registry, ["hub"])

    problem = error.value.problem
    assert (problem.status, problem.code) == (422, "validation_failed")
    assert [e.loc for e in problem.errors] == ["trigger.type", "steps.0.params.message"]


def test_ensure_valid_accepts_a_valid_workflow(registry: NodeRegistry) -> None:
    ensure_valid(compile_workflow(WorkflowInput.model_validate(document())), registry, ["hub"])
