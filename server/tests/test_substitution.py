from copy import deepcopy
from typing import Any

import pytest
from pydantic import BaseModel

from area_server.workflows.schemas import ParamValue
from area_server.workflows.substitution import key_paths, substitute_params


def test_multiple_references_preserve_surrounding_text_and_inputs() -> None:
    params = {
        "topic": "alerts",
        "message": "#{{trigger.number}}: {{ trigger.title }} / {{ notify.message }}",
    }
    outputs: dict[str, dict[str, Any]] = {
        "trigger": {"number": 42, "title": "Login broken"},
        "notify": {"message": "Sent"},
    }
    original_params, original_outputs = deepcopy(params), deepcopy(outputs)

    result = substitute_params(params, outputs)

    assert result == {"topic": "alerts", "message": "#42: Login broken / Sent"}
    assert result is not params
    assert params == original_params
    assert outputs == original_outputs


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("Hello", "Hello"),
        ("", ""),
        (0, "0"),
        (-2, "-2"),
        (1.5, "1.5"),
        (True, "true"),
        (False, "false"),
    ],
)
def test_output_scalars_become_text(value: ParamValue, expected: str) -> None:
    assert substitute_params({"value": "{{ trigger.value }}"}, {"trigger": {"value": value}}) == {
        "value": expected
    }


def test_literal_scalars_keep_their_types() -> None:
    params: dict[str, ParamValue] = {"count": 0, "ratio": 1.5, "enabled": False, "text": "Hello"}
    result = substitute_params(params, {})
    assert result == params
    assert {key: type(value) for key, value in result.items()} == {
        key: type(value) for key, value in params.items()
    }


@pytest.mark.parametrize("outputs", [{}, {"trigger": {}}, {"trigger": {"title": None}}])
def test_missing_node_key_or_null_fails(outputs: dict[str, dict[str, Any]]) -> None:
    with pytest.raises(ValueError, match=r"Missing key path value: trigger\.title"):
        substitute_params({"message": "{{ trigger.title }}"}, outputs)


@pytest.mark.parametrize("value", [["hello"], {"title": "hello"}])
def test_non_scalar_output_is_rejected(value: Any) -> None:
    with pytest.raises(ValueError, match="must be a string, number or boolean"):
        substitute_params({"message": "{{ trigger.title }}"}, {"trigger": {"title": value}})


@pytest.mark.parametrize("value", [float("nan"), float("inf"), float("-inf")])
def test_non_finite_numbers_are_rejected(value: float) -> None:
    with pytest.raises(ValueError):
        substitute_params({"message": "{{ trigger.number }}"}, {"trigger": {"number": value}})


@pytest.mark.parametrize(
    "value",
    [
        "{{ trigger.other }}",
        "{{ missing.value }}",
        "{{ 1 + 1 }}",
        "__import__('os').system('false')",
        "\\1\\g<title>\nUnicode: été 🔔",
    ],
)
def test_inserted_values_are_literal_and_never_resolved_again(value: str) -> None:
    result = substitute_params(
        {"message": "Value: {{ trigger.title }}"},
        {"trigger": {"title": value, "other": "Do not substitute"}},
    )
    assert result == {"message": f"Value: {value}"}


@pytest.mark.parametrize(
    "template",
    ["{{ 1 + 1 }}", "{{ trigger.title.upper() }}", "{{ trigger.title | upper }}", "{{ }}"],
)
def test_expressions_are_refused(template: str) -> None:
    with pytest.raises(ValueError, match="Invalid key path"):
        substitute_params({"message": template}, {"trigger": {"title": "hello"}})


def test_repeated_references_and_whitespace() -> None:
    assert substitute_params(
        {"message": "{{\n trigger.title\t}} / {{trigger.title}}"}, {"trigger": {"title": "Hello"}}
    ) == {"message": "Hello / Hello"}


def test_incomplete_delimiters_are_literal_text() -> None:
    assert substitute_params({"message": "Hello {{ trigger.title"}, {}) == {
        "message": "Hello {{ trigger.title"
    }


def test_resolved_params_can_be_validated_for_a_reaction() -> None:
    class NotificationParams(BaseModel):
        topic: str
        message: str

    resolved = substitute_params(
        {"topic": "alerts", "message": "New issue: {{ trigger.title }}"},
        {"trigger": {"title": "Login broken"}},
    )
    params = NotificationParams.model_validate(resolved)
    assert params.topic == "alerts"
    assert params.message == "New issue: Login broken"


def test_key_paths_lists_every_reference() -> None:
    assert key_paths("{{ trigger.title }} by {{a.user}}, plain") == [
        ("trigger", "title"),
        ("a", "user"),
    ]
    assert key_paths("no reference") == []
    with pytest.raises(ValueError, match="Invalid key path"):
        key_paths("{{ trigger }}")
