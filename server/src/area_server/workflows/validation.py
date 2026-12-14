"""Checks on save that need the catalogue: node types, params, key paths, connected services.

Like the engine, it only reads the compiled graph (ADR 0005). Each node carries its
place in the document, so errors point at the field the builder should highlight.
"""

from collections.abc import Collection
from typing import Any

from pydantic import ValidationError

from area_server.catalogue.nodes import NodeDefinition
from area_server.catalogue.registry import NodeRegistry
from area_server.errors import ApiError, FieldError
from area_server.workflows.graph import Graph, Node, ran_before
from area_server.workflows.substitution import has_key_path, key_paths


def validate_workflow(
    graph: Graph, registry: NodeRegistry, connected: Collection[str]
) -> list[FieldError]:
    """Every problem at once, in document order. `connected`: ids of the user's services."""
    available = ran_before(graph)
    errors: list[FieldError] = []
    for node in graph.nodes.values():
        if node.kind != "condition":
            definition = _definition(node, registry)
            if definition is None:
                errors.append(_type_error(node, registry))
            else:
                errors += _param_errors(node, definition)
                errors += _service_errors(node, definition, registry, connected)
        errors += _key_path_errors(node, graph, available[node.id], registry)
    return errors


def ensure_valid(graph: Graph, registry: NodeRegistry, connected: Collection[str]) -> None:
    if errors := validate_workflow(graph, registry, connected):
        raise ApiError(422, "validation_failed", "Validation failed", errors=errors)


def ensure_connected(graph: Graph, registry: NodeRegistry, connected: Collection[str]) -> None:
    """Before enabling a saved workflow: its services may have been disconnected since."""
    errors: list[FieldError] = []
    for node in graph.nodes.values():
        definition = _definition(node, registry) if node.kind != "condition" else None
        if definition is not None:
            errors += _service_errors(node, definition, registry, connected)
    if errors:
        raise ApiError(
            409, "service_not_connected", "Connect the services this workflow uses", errors=errors
        )


def _definition(node: Node, registry: NodeRegistry) -> NodeDefinition[Any] | None:
    """The catalogue entry for a node, if it exists and is of the right kind."""
    catalogue: dict[str, Any] = registry.actions if node.kind == "trigger" else registry.reactions
    return catalogue.get(node.type or "")


def _type_error(node: Node, registry: NodeRegistry) -> FieldError:
    loc = f"{node.loc}.type"
    if node.kind == "trigger" and node.type in registry.reactions:
        return FieldError(
            loc=loc, code="wrong_node_kind", message=f"{node.type} is a reaction, not an action"
        )
    if node.kind == "reaction" and node.type in registry.actions:
        return FieldError(
            loc=loc, code="wrong_node_kind", message=f"{node.type} is an action, not a reaction"
        )
    return FieldError(loc=loc, code="unknown_node_type", message=f"Unknown type: {node.type}")


def _param_errors(node: Node, definition: NodeDefinition[Any]) -> list[FieldError]:
    try:
        definition.validate_params(node.params)
    except ValidationError as exc:
        return [
            FieldError(
                loc=".".join([node.params_loc, *(str(part) for part in err["loc"])]),
                code=err["type"],
                message=err["msg"],
            )
            for err in exc.errors()
            if not _filled_at_run_time(node, definition, err["loc"])
        ]
    return []


def _filled_at_run_time(
    node: Node, definition: NodeDefinition[Any], loc: tuple[int | str, ...]
) -> bool:
    """A declared param holding a key path only gets its value when the workflow runs.
    Its format (pattern, enum, number...) is checked then, after substitution."""
    field = loc[0] if loc else None
    value = node.params.get(field) if isinstance(field, str) else None
    return (
        isinstance(value, str)
        and has_key_path(value)
        and field in definition.params_model.model_fields
    )


def _service_errors(
    node: Node, definition: NodeDefinition[Any], registry: NodeRegistry, connected: Collection[str]
) -> list[FieldError]:
    # Registration guarantees the service exists
    service = registry.services[definition.id.partition(".")[0]]
    if service.auth == "none" or service.id in connected:
        return []
    return [
        FieldError(
            loc=f"{node.loc}.type",
            code="service_not_connected",
            message=f"Connect {service.name} to use {definition.id}",
        )
    ]


def _key_path_errors(
    node: Node, graph: Graph, available: frozenset[str], registry: NodeRegistry
) -> list[FieldError]:
    errors: list[FieldError] = []
    for name, value in node.params.items():
        if not isinstance(value, str):
            continue
        loc = f"{node.params_loc}.{name}"
        try:
            references = key_paths(value)
        except ValueError as exc:
            errors.append(FieldError(loc=loc, code="invalid_key_path", message=str(exc)))
            continue
        for ref, key in references:
            if ref not in graph.nodes:
                errors.append(
                    FieldError(loc=loc, code="unknown_key_path", message=f"No node named {ref}")
                )
            elif ref not in available:
                errors.append(
                    FieldError(
                        loc=loc,
                        code="unavailable_key_path",
                        message=f"{ref} doesn't always run before this node",
                    )
                )
            elif not _declares(graph.nodes[ref], key, registry):
                errors.append(
                    FieldError(
                        loc=loc, code="unknown_key_path", message=f"{ref} has no output {key}"
                    )
                )
    return errors


def _declares(node: Node, key: str, registry: NodeRegistry) -> bool:
    if node.kind == "condition":
        return False
    definition = _definition(node, registry)
    # Its type is already reported as wrong: don't pile up errors on everything using it
    if definition is None:
        return True
    return any(output.key == key for output in definition.outputs)
