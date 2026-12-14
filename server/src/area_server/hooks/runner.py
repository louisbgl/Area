"""Poll enabled workflows inside the API process. Postgres owns durable progress."""

import asyncio
import logging
from copy import deepcopy
from datetime import UTC, datetime
from uuid import UUID

from sqlalchemy import func, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from area_server.catalogue.nodes import NodeContext
from area_server.catalogue.registry import NodeRegistry
from area_server.connections.models import Connection
from area_server.hooks.models import HookState, SeenEvent
from area_server.runs.models import Run
from area_server.workflows.engine import execute_run
from area_server.workflows.graph import compile_workflow
from area_server.workflows.models import Workflow
from area_server.workflows.schemas import WorkflowInput

logger = logging.getLogger(__name__)
# A transaction on a separate connection holds this lock across the engine's commits.
RUNNER_LOCK = 43001
INTERRUPTED = "Execution interrupted; external effects may have occurred. Not retried."


async def _contexts(db: AsyncSession, user_id: UUID) -> dict[str, NodeContext]:
    connections = await db.scalars(select(Connection).where(Connection.user_id == user_id))
    return {c.service: NodeContext(access_token=c.access_token) for c in connections}


async def _execute_pending(
    sessions: async_sessionmaker[AsyncSession], registry: NodeRegistry
) -> None:
    async with sessions() as db:
        run_ids = list(
            await db.scalars(
                select(Run.id).where(Run.status == "pending").order_by(Run.created_at, Run.id)
            )
        )
    for run_id in run_ids:
        async with sessions() as db:
            run = await db.get(Run, run_id)
            if run is None or run.status != "pending":
                continue
            workflow = await db.get(Workflow, run.workflow_id)
            if workflow is None:
                continue
            try:
                graph = compile_workflow(WorkflowInput.model_validate(run.definition))
                contexts = await _contexts(db, workflow.user_id)
                await execute_run(db, run, graph, registry, contexts)
            except Exception as exc:
                await db.rollback()
                run = await db.get(Run, run_id)
                if run is not None:
                    run.status = "failed"
                    run.error = f"Run execution interrupted ({type(exc).__name__}); not retried."
                    run.finished_at = datetime.now(UTC)
                    await db.commit()
                # Provider exception messages can contain credentials. Log identifiers only.
                logger.warning("Run %s failed (%s)", run_id, type(exc).__name__)


async def _poll_workflow(
    sessions: async_sessionmaker[AsyncSession], registry: NodeRegistry, workflow_id: UUID
) -> None:
    async with sessions() as db:
        # Serialize polling with edits, toggles and deletion of this workflow.
        workflow = await db.scalar(
            select(Workflow).where(Workflow.id == workflow_id).with_for_update()
        )
        if workflow is None or not workflow.enabled:
            return
        version = workflow.updated_at
        doc = WorkflowInput.model_validate(workflow.definition)
        action = registry.actions[doc.trigger.type]
        service = action.id.split(".", 1)[0]
        contexts = await _contexts(db, workflow.user_id)
        context = contexts.get(service, NodeContext())
        if registry.services[service].auth == "oauth2" and not context.access_token:
            raise ValueError(f"Missing credentials for service: {service}")
        state = await db.get(HookState, workflow_id)
        batch = await action.poll(
            action.validate_params(doc.trigger.params), context, state.cursor if state else None
        )
        if state is None:
            # Initialization never fires old events, even if a provider returns some.
            db.add(HookState(workflow_id=workflow_id, cursor=deepcopy(batch.cursor)))
            await db.commit()
            return

        for event in batch.events:
            inserted = await db.scalar(
                insert(SeenEvent)
                .values(workflow_id=workflow_id, event_id=event.id)
                .on_conflict_do_nothing()
                .returning(SeenEvent.event_id)
            )
            if inserted is not None:
                db.add(
                    Run(
                        workflow_id=workflow_id,
                        status="pending",
                        definition=deepcopy(workflow.definition),
                        trigger_output=deepcopy(event.output),
                    )
                )
        # Seen ids and pending runs are inseparable. Keep the old cursor until execution ends.
        await db.commit()

    await _execute_pending(sessions, registry)

    async with sessions() as db:
        workflow = await db.scalar(
            select(Workflow).where(Workflow.id == workflow_id).with_for_update()
        )
        if workflow is None or not workflow.enabled or workflow.updated_at != version:
            return  # An edit or reactivation must not receive the old poll's cursor.
        state = await db.get(HookState, workflow_id)
        if state is not None:
            state.cursor = deepcopy(batch.cursor)
            await db.commit()


async def poll_once(sessions: async_sessionmaker[AsyncSession], registry: NodeRegistry) -> None:
    """One deterministic cycle, also used by tests. Only one server may run it at a time."""
    async with sessions() as leader:
        if not await leader.scalar(select(func.pg_try_advisory_xact_lock(RUNNER_LOCK))):
            return

        async with sessions() as db:
            # With the leader lock held, a running run can only belong to an interrupted cycle.
            await db.execute(
                update(Run)
                .where(Run.status == "running")
                .values(status="failed", error=INTERRUPTED, finished_at=datetime.now(UTC))
            )
            await db.commit()
        await _execute_pending(sessions, registry)

        async with sessions() as db:
            workflow_ids = list(
                await db.scalars(select(Workflow.id).where(Workflow.enabled).order_by(Workflow.id))
            )
        for workflow_id in workflow_ids:
            try:
                await _poll_workflow(sessions, registry, workflow_id)
            except Exception as exc:
                logger.warning("Hook %s failed (%s)", workflow_id, type(exc).__name__)


async def run_hooks(
    sessions: async_sessionmaker[AsyncSession], registry: NodeRegistry, interval: float
) -> None:
    """Run until cancelled. A failed poll keeps its cursor and is checked next cycle."""
    while True:
        try:
            await poll_once(sessions, registry)
        except Exception as exc:
            logger.warning("Hook runner cycle failed (%s)", type(exc).__name__)
        await asyncio.sleep(interval)
