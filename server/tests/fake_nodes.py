"""Test-only nodes: "hub", an OAuth2 service with an action and a reaction; "local", no auth."""

from collections.abc import Mapping
from typing import Any, Literal

import httpx2
from pydantic import BaseModel, ConfigDict

from area_server.catalogue.nodes import (
    ActionDefinition,
    EventBatch,
    NodeContext,
    ReactionDefinition,
)
from area_server.catalogue.registry import NodeRegistry, ServiceDefinition
from area_server.catalogue.schemas import OutputKey
from area_server.connections.oauth2 import OAuth2Config, ProviderError, rfc7009

HUB_URL = "https://hub.example"


async def hub_account(http: httpx2.AsyncClient, access_token: str) -> str | None:
    response = await http.get(
        f"{HUB_URL}/user", headers={"Authorization": f"Bearer {access_token}"}
    )
    if response.is_error:
        raise ProviderError(f"User endpoint refused: {response.status_code}")
    return str(response.json()["login"])


HUB_OAUTH = OAuth2Config(
    authorize_url=f"{HUB_URL}/authorize",
    token_url=f"{HUB_URL}/token",
    scopes=("issues:read", "comments:write"),
    revoke=rfc7009(f"{HUB_URL}/revoke"),
    fetch_account=hub_account,
)


class IssueParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    repo: str


class NewIssue(ActionDefinition[IssueParams]):
    id = "hub.new_issue"
    name = "New issue"
    description = "Test action"
    params_model = IssueParams

    def __init__(self) -> None:
        self.outputs = [
            OutputKey(key="title", type="string", description="Issue title"),
            OutputKey(key="label", type="string", description="First label"),
        ]

    async def poll(
        self, params: IssueParams, context: NodeContext, cursor: Mapping[str, Any] | None
    ) -> EventBatch:
        raise NotImplementedError


class SendParams(BaseModel):
    model_config = ConfigDict(extra="forbid")
    message: str
    count: int = 1
    level: Literal["low", "high"] = "low"


class Send(ReactionDefinition[SendParams]):
    id = "local.send"
    name = "Send"
    description = "Test reaction"
    params_model = SendParams

    def __init__(self) -> None:
        self.outputs = [OutputKey(key="id", type="string", description="Sent id")]

    async def execute(self, params: SendParams, context: NodeContext) -> dict[str, Any]:
        raise NotImplementedError


class Comment(Send):
    id = "hub.comment"


def fake_registry() -> NodeRegistry:
    registry = NodeRegistry()
    registry.register_service(ServiceDefinition("hub", "Hub", "OAuth service", HUB_OAUTH))
    registry.register_service(ServiceDefinition("local", "Local", "No auth"))
    registry.register_node(NewIssue())
    registry.register_node(Send())
    registry.register_node(Comment())
    return registry
