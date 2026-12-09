from typing import cast

from fastapi import APIRouter, Request

from area_server.catalogue.registry import NodeRegistry
from area_server.catalogue.schemas import About, Service

router = APIRouter(tags=["catalogue"])


@router.get(
    "/about.json",
    summary="Services, actions, reactions and their parameters. Public, no token.",
)
async def about(request: Request) -> About:
    registry = cast(NodeRegistry, request.app.state.node_registry)
    return About(
        version=1,
        services=[
            Service(
                id=service.id,
                name=service.name,
                description=service.description,
                auth=service.auth,
                actions=[
                    node.to_catalogue()
                    for node in registry.actions.values()
                    if node.id.partition(".")[0] == service.id
                ],
                reactions=[
                    node.to_catalogue()
                    for node in registry.reactions.values()
                    if node.id.partition(".")[0] == service.id
                ],
            )
            for service in registry.services.values()
        ],
        condition_operators=list(registry.conditions),
        # Populated when OIDC provider configuration is implemented (#40).
        oidc_providers=[],
    )
