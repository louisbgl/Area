from graphlib import CycleError
from typing import Any

import pytest

from area_server.workflows.graph import Edge, Graph, Node, compile_workflow, ran_before
from area_server.workflows.schemas import WorkflowInput


def reaction(node_id: str) -> dict[str, Any]:
    return {"id": node_id, "type": "ntfy.send", "params": {}}


def workflow(
    steps: list[str], then: list[str] | None = None, else_: list[str] | None = None
) -> Graph:
    doc: dict[str, Any] = {
        "name": "w",
        "trigger": {"type": "github.new_issue"},
        "steps": [reaction(s) for s in steps],
    }
    if then is not None or else_ is not None:
        doc["condition"] = {
            "id": "cond",
            "left": "{{ trigger.label }}",
            "operator": "equals",
            "right": "bug",
            "then": [reaction(s) for s in then or []],
            "else": [reaction(s) for s in else_ or []],
        }
    return compile_workflow(WorkflowInput.model_validate(doc))


def test_chain_without_condition() -> None:
    graph = workflow(["a", "b"])
    assert graph.edges == (Edge("trigger", "a", "next"), Edge("a", "b", "next"))
    assert graph.nodes["b"].kind == "reaction"


def test_condition_gets_then_and_else_edges() -> None:
    graph = workflow(["a"], then=["t1", "t2"], else_=["e1"])
    assert set(graph.edges) == {
        Edge("trigger", "a", "next"),
        Edge("a", "cond", "next"),
        Edge("cond", "t1", "then"),
        Edge("t1", "t2", "next"),
        Edge("cond", "e1", "else"),
    }
    assert graph.nodes["cond"].params == {
        "left": "{{ trigger.label }}",
        "operator": "equals",
        "right": "bug",
    }


def test_empty_branch_has_no_edge() -> None:
    graph = workflow([], then=["t1"], else_=[])
    assert [e.label for e in graph.edges if e.src == "cond"] == ["then"]


def test_ran_before_in_a_chain_is_everything_above() -> None:
    before = ran_before(workflow(["a", "b"]))
    assert before["trigger"] == frozenset()
    assert before["b"] == {"trigger", "a"}


def test_branches_cannot_see_each_other() -> None:
    before = ran_before(workflow(["a"], then=["t1", "t2"], else_=["e1"]))
    assert before["t2"] == {"trigger", "a", "cond", "t1"}
    assert before["e1"] == {"trigger", "a", "cond"}


def _graph(edges: list[tuple[str, str]]) -> Graph:
    ids = {n for edge in edges for n in edge}
    nodes = {i: Node(i, "trigger" if i == "trigger" else "reaction", "x", {}, i, i) for i in ids}
    return Graph(nodes, tuple(Edge(s, d, "next") for s, d in edges))


def test_after_a_merge_only_shared_nodes_are_visible() -> None:
    # Not possible with today's document format: proves ran_before is ready for it.
    graph = _graph([("trigger", "cond"), ("cond", "a"), ("cond", "b"), ("a", "c"), ("b", "c")])
    assert ran_before(graph)["c"] == {"trigger", "cond"}


def test_loop_is_rejected() -> None:
    with pytest.raises(CycleError):
        ran_before(_graph([("trigger", "a"), ("a", "b"), ("b", "a")]))


def test_nodes_know_where_they_are_in_the_document() -> None:
    graph = workflow(["a"], then=["t1", "t2"], else_=["e1"])
    locs = {n.id: (n.loc, n.params_loc) for n in graph.nodes.values()}
    assert locs == {
        "trigger": ("trigger", "trigger.params"),
        "a": ("steps.0", "steps.0.params"),
        "cond": ("condition", "condition"),
        "t1": ("condition.then.0", "condition.then.0.params"),
        "t2": ("condition.then.1", "condition.then.1.params"),
        "e1": ("condition.else.0", "condition.else.0.params"),
    }
