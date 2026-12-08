from fastapi import APIRouter

from area_server.catalogue.schemas import About
from area_server.errors import not_implemented

router = APIRouter(tags=["catalogue"])


@router.get(
    "/about.json",
    summary="Services, actions, reactions and their parameters. Public, no token.",
)
async def about() -> About:
    raise not_implemented()
