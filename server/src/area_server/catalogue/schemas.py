from typing import Any, Literal

from pydantic import BaseModel, Field

ConditionOperator = Literal["equals", "not_equals", "contains", "not_contains"]


class OutputKey(BaseModel):
    key: str
    """Referenced as `{{ <node id>.<key> }}`."""
    type: Literal["string", "number", "boolean"]
    description: str


class NodeType(BaseModel):
    id: str
    """`<service>.<name>`, e.g. `github.new_issue`. Used as `type` in workflows."""
    name: str
    description: str
    params: dict[str, Any]
    """JSON Schema of the node's `params` object. Clients render the form from it."""
    outputs: list[OutputKey]


class Service(BaseModel):
    id: str
    name: str
    description: str
    auth: Literal["oauth2", "none"]
    actions: list[NodeType]
    reactions: list[NodeType]


class OidcProvider(BaseModel):
    id: str
    name: str


class About(BaseModel):
    version: int = Field(ge=1)
    """Bumped on any breaking change to this document's shape."""
    services: list[Service]
    condition_operators: list[ConditionOperator]
    oidc_providers: list[OidcProvider]
