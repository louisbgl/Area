"""The workflow as the server sees it inside: nodes and edges.

Clients send the strict document from `schemas.py`. We turn it into this graph
right away, and the validator and the engine only ever read the graph.
If the document format changes later (nested conditions, real graphs),
only `compile_workflow` changes. See ADR 0005.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from graphlib import TopologicalSorter
from typing import Literal

from area_server.workflows.schemas import TRIGGER_ID, ParamValue, Reaction, WorkflowInput

NodeKind = Literal["trigger", "reaction", "condition"]
EdgeLabel = Literal["next", "then", "else"]


@dataclass(frozen=True)
class Node:
    id: str
    kind: NodeKind
    type: str | None
    """Catalogue id, e.g. `ntfy.send`. `None` for conditions."""
    params: Mapping[str, ParamValue]
    """For conditions: `left`, `operator` and `right`."""
    loc: str
    """Where the node is in the document, e.g. `steps.0`, so errors can point at it."""
    params_loc: str
    """Where its params are, e.g. `steps.0.params`. For conditions, the condition itself."""


@dataclass(frozen=True)
class Edge:
    src: str
    dst: str
    label: EdgeLabel


@dataclass(frozen=True)
class Graph:
    """The run starts at `TRIGGER_ID` and follows one edge per node until none is left."""

    nodes: Mapping[str, Node]
    edges: tuple[Edge, ...]


def compile_workflow(doc: WorkflowInput) -> Graph:
    nodes: dict[str, Node] = {
        TRIGGER_ID: Node(
            TRIGGER_ID, "trigger", doc.trigger.type, doc.trigger.params, "trigger", "trigger.params"
        )
    }
    edges: list[Edge] = []

    def chain(prev: str, reactions: list[Reaction], first_label: EdgeLabel, loc: str) -> str:
        label = first_label
        for index, reaction in enumerate(reactions):
            node_loc = f"{loc}.{index}"
            nodes[reaction.id] = Node(
                reaction.id,
                "reaction",
                reaction.type,
                reaction.params,
                node_loc,
                f"{node_loc}.params",
            )
            edges.append(Edge(prev, reaction.id, label))
            prev, label = reaction.id, "next"
        return prev

    last = chain(TRIGGER_ID, doc.steps, "next", "steps")
    if doc.condition:
        cond = doc.condition
        params = {"left": cond.left, "operator": cond.operator, "right": cond.right}
        nodes[cond.id] = Node(cond.id, "condition", None, params, "condition", "condition")
        edges.append(Edge(last, cond.id, "next"))
        chain(cond.id, cond.then, "then", "condition.then")
        chain(cond.id, cond.else_, "else", "condition.else")

    return Graph(nodes, tuple(edges))


def ran_before(graph: Graph) -> dict[str, frozenset[str]]:
    """For each node, the nodes that ran on *every* path leading to it.

    That's what a key path may point to: a node can only use outputs that
    are sure to exist. In a chain it's simply the nodes above. If two
    branches ever merge, a node after the merge can't use either branch.

    Raises `graphlib.CycleError` if the graph has a loop.
    """
    preds: dict[str, set[str]] = {node_id: set() for node_id in graph.nodes}
    for edge in graph.edges:
        preds[edge.dst].add(edge.src)

    result: dict[str, frozenset[str]] = {}
    for node_id in TopologicalSorter(preds).static_order():
        incoming = [result[p] | {p} for p in preds[node_id]]
        result[node_id] = frozenset.intersection(*incoming) if incoming else frozenset()
    return result


def services_used(graph: Graph) -> set[str]:
    """Ids of the services the graph's nodes belong to, e.g. `{"github", "ntfy"}`."""
    return {node.type.partition(".")[0] for node in graph.nodes.values() if node.type is not None}
