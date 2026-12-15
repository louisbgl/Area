"""Exercise the OpenAPI contract against the real API and an isolated Postgres."""

from collections.abc import Iterator
from typing import Any
from uuid import uuid7

import httpx2
import pytest
import schemathesis
from fastapi.testclient import TestClient
from hypothesis import HealthCheck, given, settings
from hypothesis import strategies as st
from schemathesis.checks import (
    content_type_conformance,
    not_a_server_error,
    response_headers_conformance,
    response_schema_conformance,
    status_code_conformance,
)
from schemathesis.errors import FailureGroup
from support import EMAIL, PASSWORD, FakeMailer, headers_for, login, sql

from area_server.main import app

schema = schemathesis.openapi.from_dict(app.openapi())
CONTRACT_CHECKS = [
    not_a_server_error,
    status_code_conformance,
    content_type_conformance,
    response_headers_conformance,
    response_schema_conformance,
]
# Schema-valid strings can still be expired tokens or violate business rules.
# Check the response contract, without requiring every generated input to succeed.
OPERATIONS = [
    (method.upper(), path) for path, methods in app.openapi()["paths"].items() for method in methods
]


@pytest.fixture(autouse=True)
def application_lifespan(client: TestClient) -> Iterator[None]:
    with client:
        yield


@pytest.mark.parametrize(("method", "path"), OPERATIONS)
@pytest.mark.parametrize("authenticated", [False, True], ids=["anonymous", "authenticated"])
@settings(
    max_examples=10,
    deadline=None,
    # Each operation owns its database; generated examples deliberately share its user.
    suppress_health_check=[HealthCheck.function_scoped_fixture],
)
@given(data=st.data())
def test_generated_contract(
    client: TestClient,
    mailer: FakeMailer,
    method: str,
    path: str,
    authenticated: bool,
    data: st.DataObject,
) -> None:
    if path.startswith("/auth/oidc/"):
        pytest.skip("OIDC is not implemented yet (#40); its placeholder always returns 501")
    headers: dict[str, str] = {}
    if authenticated:
        # A previous example may have logged out. Obtain a fresh real session each time.
        if not mailer.sent:
            headers_for(client, mailer, EMAIL)
        response = login(client)
        assert response.status_code == 200
        headers = {"Authorization": f"Bearer {response.json()['access_token']}"}
    case = data.draw(schema[path][method].as_strategy(), label="request")
    kwargs = case.as_transport_kwargs(base_url="http://testserver", headers=headers)
    kwargs.pop("cookies", None)
    response = client.request(**kwargs, follow_redirects=False)
    case.validate_response(response, checks=CONTRACT_CHECKS)


@pytest.mark.parametrize("defect", ["undocumented_status", "invalid_body"])
def test_contract_rejects_response_drift(client: TestClient, defect: str) -> None:
    case = schema["/about.json"]["GET"].Case()
    response = client.get("/about.json")
    broken = httpx2.Response(
        299 if defect == "undocumented_status" else 200,
        json=response.json() if defect == "undocumented_status" else {},
        request=response.request,
    )
    broken.elapsed = response.elapsed
    with pytest.raises(FailureGroup):
        case.validate_response(broken, checks=CONTRACT_CHECKS)


def test_valid_authenticated_workflow_contract(
    client: TestClient, mailer: FakeMailer, db_url: str
) -> None:
    """Successful business responses must be checked too, beyond generated invalid inputs."""

    def request(
        method: str,
        path: str,
        status: int,
        *,
        parameters: dict[str, str] | None = None,
        body: Any = None,
        headers: dict[str, str] | None = None,
    ) -> Any:
        operation = schema[path][method]
        case = operation.Case(
            path_parameters=parameters,
            **({"body": body, "media_type": "application/json"} if body is not None else {}),
        )
        kwargs = case.as_transport_kwargs(base_url="http://testserver", headers=headers)
        kwargs.pop("cookies", None)
        response = client.request(**kwargs, follow_redirects=False)
        assert response.status_code == status, response.text
        case.validate_response(response, checks=CONTRACT_CHECKS)
        return response.json() if response.content else None

    request("GET", "/about.json", 200)
    request("POST", "/auth/register", 201, body={"email": EMAIL, "password": PASSWORD})
    request("POST", "/auth/confirm", 204, body={"token": mailer.last_token()})
    tokens = request("POST", "/auth/login", 200, body={"email": EMAIL, "password": PASSWORD})
    tokens = request("POST", "/auth/refresh", 200, body={"refresh_token": tokens["refresh_token"]})
    headers = {"Authorization": f"Bearer {tokens['access_token']}"}
    request("GET", "/me", 200, headers=headers)
    request("GET", "/connections", 200, headers=headers)
    document = {
        "name": "Contract test",
        "enabled": False,
        "trigger": {"type": "ntfy.message_received", "params": {"topic": "area-contract-test"}},
        "steps": [
            {
                "id": "notify",
                "type": "ntfy.send",
                "params": {
                    "topic": "area-contract-test",
                    "message": "{{ trigger.message }}",
                },
            }
        ],
    }
    workflow = request("POST", "/workflows", 201, body=document, headers=headers)
    parameters = {"workflow_id": workflow["id"]}
    request("GET", "/workflows", 200, headers=headers)
    request("GET", "/workflows/{workflow_id}", 200, parameters=parameters, headers=headers)
    request(
        "PUT",
        "/workflows/{workflow_id}",
        200,
        parameters=parameters,
        body=document | {"name": "Renamed"},
        headers=headers,
    )
    request(
        "PATCH",
        "/workflows/{workflow_id}",
        200,
        parameters=parameters,
        body={"enabled": False},
        headers=headers,
    )
    run_id = str(uuid7())
    # Persist a run without polling ntfy or sending a real notification.
    sql(
        db_url,
        "INSERT INTO runs (id, workflow_id, status, definition, trigger_output) "
        f"VALUES ('{run_id}', '{workflow['id']}', 'pending', '{{}}', '{{}}')",
    )
    request("GET", "/workflows/{workflow_id}/runs", 200, parameters=parameters, headers=headers)
    request("GET", "/runs/{run_id}", 200, parameters={"run_id": run_id}, headers=headers)
    request("DELETE", "/workflows/{workflow_id}", 204, parameters=parameters, headers=headers)
    request("POST", "/auth/logout", 204, headers=headers)
