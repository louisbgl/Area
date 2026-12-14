from typing import Any

import pytest

from area_server.main import app

PUBLIC = {
    ("post", "/auth/register"),
    ("post", "/auth/confirm"),
    ("post", "/auth/login"),
    ("post", "/auth/refresh"),
    ("post", "/auth/oidc/{provider}/start"),
    ("get", "/auth/oidc/{provider}/callback"),
    ("post", "/auth/oidc/exchange"),
    ("get", "/about.json"),
    ("get", "/connections/{service}/callback"),
    ("get", "/health"),
}
# A health report is not an error: its 503 has the same body as its 200
NOT_PROBLEMS = {("get", "/health", "503")}


def _operations() -> list[tuple[str, str, dict[str, Any]]]:
    return [
        (method, path, op)
        for path, ops in app.openapi()["paths"].items()
        for method, op in ops.items()
    ]


def test_public_routes_are_the_expected_ones() -> None:
    public = {(m, p) for m, p, op in _operations() if not op.get("security")}
    assert public == PUBLIC


@pytest.mark.parametrize(("method", "path", "op"), _operations())
def test_protected_routes_document_401(method: str, path: str, op: dict[str, Any]) -> None:
    if op.get("security"):
        assert "401" in op["responses"]


@pytest.mark.parametrize(("method", "path", "op"), _operations())
def test_errors_are_problem_json(method: str, path: str, op: dict[str, Any]) -> None:
    for status, response in op["responses"].items():
        if int(status) >= 400 and (method, path, status) not in NOT_PROBLEMS:
            schema = response["content"]["application/problem+json"]["schema"]
            assert schema == {"$ref": "#/components/schemas/Problem"}


def test_fastapi_default_validation_error_is_not_used() -> None:
    assert "HTTPValidationError" not in app.openapi()["components"]["schemas"]
