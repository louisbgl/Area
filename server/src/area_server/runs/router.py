from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Query

from area_server.errors import not_implemented, problems
from area_server.runs.schemas import Run, RunPage
from area_server.security import CurrentUser

router = APIRouter(tags=["runs"])


@router.get(
    "/workflows/{workflow_id}/runs",
    responses=problems(401, 404, 422),
    summary="Run history, newest first",
)
async def list_runs(
    workflow_id: UUID,
    user: CurrentUser,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    cursor: str | None = None,
) -> RunPage:
    raise not_implemented()


@router.get("/runs/{run_id}", responses=problems(401, 404, 422), summary="One run, step by step")
async def get_run(run_id: UUID, user: CurrentUser) -> Run:
    raise not_implemented()
