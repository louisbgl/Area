from uuid import UUID

from fastapi import APIRouter, status

from area_server.catalogue.registry import RegistryDep
from area_server.db import Session
from area_server.errors import problems
from area_server.security import CurrentUser
from area_server.workflows import service
from area_server.workflows.schemas import Workflow, WorkflowInput, WorkflowPatch, WorkflowSummary

router = APIRouter(tags=["workflows"])


@router.get("/workflows", responses=problems(401), summary="The user's workflows")
async def list_workflows(user: CurrentUser, db: Session) -> list[WorkflowSummary]:
    return await service.list_workflows(db, user.id)


@router.post(
    "/workflows",
    status_code=status.HTTP_201_CREATED,
    responses=problems(401, 422),
    summary="Create a workflow. Validated fully on save.",
)
async def create_workflow(
    body: WorkflowInput, user: CurrentUser, db: Session, registry: RegistryDep
) -> Workflow:
    return await service.create(db, registry, user.id, body)


@router.get("/workflows/{workflow_id}", responses=problems(401, 404, 422))
async def get_workflow(workflow_id: UUID, user: CurrentUser, db: Session) -> Workflow:
    return await service.get(db, user.id, workflow_id)


@router.put(
    "/workflows/{workflow_id}",
    responses=problems(401, 404, 409, 422),
    summary="Replace the whole workflow. Validated fully on save.",
)
async def replace_workflow(
    workflow_id: UUID, body: WorkflowInput, user: CurrentUser, db: Session, registry: RegistryDep
) -> Workflow:
    return await service.replace(db, registry, user.id, workflow_id, body)


@router.patch(
    "/workflows/{workflow_id}",
    responses=problems(401, 404, 409, 422),
    summary="Enable or disable. 409 if a service it needs is not connected.",
)
async def patch_workflow(
    workflow_id: UUID, body: WorkflowPatch, user: CurrentUser, db: Session, registry: RegistryDep
) -> Workflow:
    return await service.set_enabled(db, registry, user.id, workflow_id, body.enabled)


@router.delete(
    "/workflows/{workflow_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=problems(401, 404, 422),
)
async def delete_workflow(workflow_id: UUID, user: CurrentUser, db: Session) -> None:
    await service.remove(db, user.id, workflow_id)


@router.post(
    "/workflows/{workflow_id}/archive",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=problems(401, 404, 422),
    summary="Archive and disable a workflow, preserving its history.",
)
async def archive_workflow(workflow_id: UUID, user: CurrentUser, db: Session) -> None:
    await service.archive(db, user.id, workflow_id)
