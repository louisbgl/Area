"""In-memory catalogue populated explicitly when the server starts."""

import os
from dataclasses import dataclass
from datetime import timedelta
from typing import Annotated, Any, Literal, cast, get_args

from fastapi import Depends, Request

from area_server.catalogue.conditions import Comparison
from area_server.catalogue.nodes import ActionDefinition, ConditionDefinition, ReactionDefinition
from area_server.catalogue.schemas import ConditionOperator
from area_server.connections.oauth2 import OAuth2Config
from area_server.services import github, ntfy, youtube


@dataclass(frozen=True)
class ServiceDefinition:
    id: str
    name: str
    description: str
    oauth: OAuth2Config | None = None
    """How users connect it. `None`: nothing to connect, its nodes work for anyone."""

    @property
    def auth(self) -> Literal["oauth2", "none"]:
        return "none" if self.oauth is None else "oauth2"


class NodeRegistry:
    def __init__(self) -> None:
        self.services: dict[str, ServiceDefinition] = {}
        self.actions: dict[str, ActionDefinition[Any]] = {}
        self.reactions: dict[str, ReactionDefinition[Any]] = {}
        self.conditions: dict[ConditionOperator, ConditionDefinition] = {}

    def register_service(self, service: ServiceDefinition) -> None:
        if service.id in self.services:
            raise ValueError(f"Service already registered: {service.id}")
        self.services[service.id] = service

    def register_node(self, node: ActionDefinition[Any] | ReactionDefinition[Any]) -> None:
        service_id, separator, name = node.id.partition(".")
        if not separator or not name:
            raise ValueError(f"Node id must have the form <service>.<name>: {node.id}")
        if service_id not in self.services:
            raise ValueError(f"Unknown service: {service_id}")
        if node.id in self.actions or node.id in self.reactions:
            raise ValueError(f"Node already registered: {node.id}")
        if isinstance(node, ActionDefinition):
            self.actions[node.id] = node
        else:
            self.reactions[node.id] = node

    def register_condition(
        self, operator: ConditionOperator, condition: ConditionDefinition
    ) -> None:
        if operator in self.conditions:
            raise ValueError(f"Condition already registered: {operator}")
        self.conditions[operator] = condition


def create_registry() -> NodeRegistry:
    registry = NodeRegistry()
    for operator in get_args(ConditionOperator):
        registry.register_condition(operator, Comparison(operator))
    # Register actual services and their nodes here as they are implemented.
    registry.register_service(
        ServiceDefinition("github", "GitHub", "Issues of public repositories", github.OAUTH)
    )
    registry.register_node(github.NewIssue())
    registry.register_node(github.CreateIssue())
    registry.register_service(
        ServiceDefinition("ntfy", "ntfy", "Push notifications to phones and computers")
    )
    ntfy_url = os.getenv("NTFY_URL", ntfy.DEFAULT_URL)
    registry.register_node(ntfy.SendNotification(ntfy_url))
    registry.register_node(ntfy.MessageReceived(ntfy_url))
    registry.register_service(
        ServiceDefinition("youtube", "YouTube", "Liked videos and playlists", youtube.OAUTH)
    )
    min_interval = float(os.getenv("YOUTUBE_MIN_POLL_SECONDS", "300"))
    registry.register_node(youtube.NewLikedVideo(timedelta(seconds=min_interval)))
    registry.register_node(youtube.AddToPlaylist())
    return registry


def get_registry(request: Request) -> NodeRegistry:
    """The registry `main.py` creates at startup. Tests override this dependency."""
    return cast(NodeRegistry, request.app.state.node_registry)


RegistryDep = Annotated[NodeRegistry, Depends(get_registry)]
