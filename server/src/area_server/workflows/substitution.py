"""Resolve workflow references as data, without evaluating expressions."""

import json
import re
from collections.abc import Mapping
from typing import Any

from area_server.workflows.schemas import ParamValue

_PLACEHOLDER = re.compile(r"\{\{(.*?)\}\}", re.DOTALL)
_KEY_PATH = re.compile(r"([a-z][a-z0-9_]{0,31})\.([A-Za-z_][A-Za-z0-9_]*)")


def _parse(match: re.Match[str]) -> tuple[str, str, str]:
    """The path as written, its node id and its key. Raises ValueError if malformed."""
    path = match.group(1).strip()
    reference = _KEY_PATH.fullmatch(path)
    if reference is None:
        raise ValueError("Invalid key path: expected {{ node.key }}")
    node_id, key = reference.groups()
    return path, node_id, key


def has_key_path(value: str) -> bool:
    return _PLACEHOLDER.search(value) is not None


def key_paths(value: str) -> list[tuple[str, str]]:
    """Every `(node id, key)` referenced in a string. Raises ValueError if one is malformed."""
    return [_parse(match)[1:] for match in _PLACEHOLDER.finditer(value)]


def substitute_params(
    params: Mapping[str, ParamValue], outputs: Mapping[str, Mapping[str, Any]]
) -> dict[str, ParamValue]:
    """Return resolved parameters; invalid or missing references raise ValueError.

    Replacements are text even when the entire parameter is a reference.
    The caller must stop the step on failure, before invoking its implementation.
    """

    def replace(match: re.Match[str]) -> str:
        path, node_id, key = _parse(match)
        try:
            value = outputs[node_id][key]
        except KeyError:
            raise ValueError(f"Missing key path value: {path}") from None
        if value is None:
            raise ValueError(f"Missing key path value: {path}")
        if isinstance(value, str):
            return value
        if isinstance(value, (int, float, bool)):
            return json.dumps(value, allow_nan=False)
        raise ValueError(f"Key path value must be a string, number or boolean: {path}")

    return {
        name: _PLACEHOLDER.sub(replace, value) if isinstance(value, str) else value
        for name, value in params.items()
    }
