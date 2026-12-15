"""Execute one path through a compiled workflow and commit its history as it progresses."""

from collections.abc import Awaitable, Callable, Mapping
from copy import deepcopy
from datetime import UTC, datetime
from typing import Any, cast

from sqlalchemy.ext.asyncio import AsyncSession

from area_server.catalogue.nodes import Event, NodeContext
from area_server.catalogue.registry import NodeRegistry
from area_server.catalogue.schemas import ConditionOperator
from area_server.runs.models import Run, RunStep
from area_server.workflows.graph import EdgeLabel, Graph
from area_server.workflows.models import Workflow
from area_server.workflows.schemas import TRIGGER_ID
from area_server.workflows.substitution import substitute_params


async def execute_workflow(
    db: AsyncSession,
    workflow: Workflow,
    graph: Graph,
    event: Event,
    registry: NodeRegistry,
    contexts: Mapping[str, NodeContext] | None = None,
) -> Run:
    """Run an already validated graph, using credentials supplied per service.

    Use a dedicated session with expire_on_commit=False: this function commits the
    running state before external calls, then each completed node. Service and
    parameter errors fail the run; database errors propagate to the caller.
    Unvisited nodes have no step. The trigger uses the event without polling.
    Deduplication, scheduling and retries belong to the caller.
    """
    run = Run(
        workflow_id=workflow.id,
        definition=deepcopy(workflow.definition),
        trigger_output=deepcopy(event.output),
        status="pending",
    )
    db.add(run)
    return await execute_run(db, run, graph, registry, contexts)


async def execute_run(
    db: AsyncSession,
    run: Run,
    graph: Graph,
    registry: NodeRegistry,
    contexts: Mapping[str, NodeContext] | None = None,
    resolve_context: Callable[[str], Awaitable[NodeContext]] | None = None,
) -> Run:
    """Execute a pending run, already saved atomically with its seen event by the runner.

    The caller serializes execution. Started or finished runs must never be replayed
    here: an interrupted reaction may already have produced its external effect.
    """
    if run.status != "pending":
        raise ValueError("Only pending runs can be executed")
    run.status = "running"
    run.started_at = datetime.now(UTC)
    await db.commit()

    outputs: dict[str, dict[str, Any]] = {}
    node_id: str | None = TRIGGER_ID
    position = 0
    while node_id is not None:
        node = graph.nodes[node_id]
        step = RunStep(
            run_id=run.id,
            position=position,
            node_id=node.id,
            status="succeeded",
            started_at=datetime.now(UTC),
        )
        label: EdgeLabel = "next"
        try:
            if node.kind == "trigger":
                output = deepcopy(run.trigger_output)
            else:
                params = substitute_params(node.params, outputs)
                if node.kind == "condition":
                    condition = registry.conditions[cast(ConditionOperator, params["operator"])]
                    result = condition.evaluate(str(params["left"]), str(params["right"]))
                    output = {"result": result}
                    label = "then" if result else "else"
                    run.branch = label
                else:
                    reaction = registry.reactions[cast(str, node.type)]
                    service = reaction.id.split(".", 1)[0]
                    context = (
                        await resolve_context(service)
                        if resolve_context is not None
                        else (contexts or {}).get(service, NodeContext())
                    )
                    if registry.services[service].auth == "oauth2" and not context.access_token:
                        raise ValueError(f"Missing credentials for service: {service}")
                    validated = reaction.validate_params(params)
                    output = await reaction.execute(validated, context)
            step.output = output
            outputs[node.id] = output
        except Exception as exc:
            # Node failures are history, not a reason to roll back earlier external effects.
            step.status = "failed"
            step.error = f"{type(exc).__name__}: {exc}"
            run.status = "failed"
            run.error = step.error

        step.finished_at = datetime.now(UTC)
        db.add(step)
        node_id = next(
            (edge.dst for edge in graph.edges if edge.src == node.id and edge.label == label),
            None,
        )
        if run.status == "failed" or node_id is None:
            run.finished_at = step.finished_at
            if run.status != "failed":
                run.status = "succeeded"
        await db.commit()
        if run.status == "failed":
            break
        position += 1

    return run
