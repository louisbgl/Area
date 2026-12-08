from typing import Any

import pytest
from pydantic import ValidationError

from area_server.workflows.schemas import WorkflowInput

TRIGGER = {"type": "github.new_issue", "params": {"repo": "owner/repo"}}


def reaction(node_id: str) -> dict[str, Any]:
    return {"id": node_id, "type": "ntfy.send", "params": {"message": "{{ trigger.title }}"}}


def condition(then: list[Any], else_: list[Any], node_id: str = "cond") -> dict[str, Any]:
    return {
        "id": node_id,
        "left": "{{ trigger.label }}",
        "operator": "equals",
        "right": "bug",
        "then": then,
        "else": else_,
    }


def test_single_reaction_area_is_valid() -> None:
    WorkflowInput.model_validate({"name": "a", "trigger": TRIGGER, "steps": [reaction("n1")]})


def test_condition_with_empty_branch_is_valid() -> None:
    WorkflowInput.model_validate(
        {
            "name": "a",
            "trigger": TRIGGER,
            "steps": [reaction("n1")],
            "condition": condition([reaction("n2")], []),
        }
    )


def test_else_round_trips_under_its_json_name() -> None:
    wf = WorkflowInput.model_validate(
        {"name": "a", "trigger": TRIGGER, "steps": [], "condition": condition([], [reaction("n")])}
    )
    assert wf.model_dump(by_alias=True)["condition"]["else"][0]["id"] == "n"


def test_many_reactions_are_valid() -> None:
    steps = [reaction(f"n{i}") for i in range(10)]
    WorkflowInput.model_validate({"name": "a", "trigger": TRIGGER, "steps": steps})


@pytest.mark.parametrize(
    ("steps", "cond", "message"),
    [
        ([], None, "at least one reaction"),
        ([], condition([], []), "at least one reaction"),
        ([reaction("n1"), reaction("n1")], None, "unique"),
        ([reaction("n1")], condition([reaction("n1")], []), "unique"),
        ([reaction("trigger")], None, "reserved"),
        ([reaction("Bad-Id")], None, "pattern"),
        ([], condition([condition([reaction("n")], [], "c2")], []), "Extra inputs"),
    ],
)
def test_invalid_structures_are_rejected(
    steps: list[Any], cond: dict[str, Any] | None, message: str
) -> None:
    with pytest.raises(ValidationError, match=message):
        WorkflowInput.model_validate(
            {"name": "a", "trigger": TRIGGER, "steps": steps, "condition": cond}
        )
