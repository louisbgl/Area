from uuid import UUID

from fastapi import APIRouter, status

from area_server.errors import not_implemented, problems
from area_server.security import CurrentUser
from area_server.workflows.schemas import Workflow, WorkflowInput, WorkflowPatch, WorkflowSummary

router = APIRouter(tags=["workflows"])


@router.get("/workflows", responses=problems(401), summary="The user's workflows")
async def list_workflows(user: CurrentUser) -> list[WorkflowSummary]:
    raise not_implemented()


@router.post(
    "/workflows",
    status_code=status.HTTP_201_CREATED,
    responses=problems(401, 422),
    summary="Create a workflow. Validated fully on save.",
)
async def create_workflow(body: WorkflowInput, user: CurrentUser) -> Workflow:
    raise not_implemented()


@router.get("/workflows/{workflow_id}", responses=problems(401, 404, 422))
async def get_workflow(workflow_id: UUID, user: CurrentUser) -> Workflow:
    raise not_implemented()


@router.put(
    "/workflows/{workflow_id}",
    responses=problems(401, 404, 422),
    summary="Replace the whole workflow. Validated fully on save.",
)
async def replace_workflow(workflow_id: UUID, body: WorkflowInput, user: CurrentUser) -> Workflow:
    raise not_implemented()


@router.patch(
    "/workflows/{workflow_id}",
    responses=problems(401, 404, 409, 422),
    summary="Enable or disable. 409 if a service it needs is not connected.",
)
async def patch_workflow(workflow_id: UUID, body: WorkflowPatch, user: CurrentUser) -> Workflow:
    raise not_implemented()


@router.delete(
    "/workflows/{workflow_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=problems(401, 404, 422),
)
async def delete_workflow(workflow_id: UUID, user: CurrentUser) -> None:
    raise not_implemented()
