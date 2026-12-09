from fastapi.testclient import TestClient

from area_server.main import app

client = TestClient(app)


def test_unknown_route_is_problem_json() -> None:
    response = client.get("/nope")
    assert response.status_code == 404
    assert response.headers["content-type"] == "application/problem+json"
    assert response.json()["code"] == "not_found"


def test_invalid_body_lists_field_errors() -> None:
    response = client.post("/auth/register", json={"email": "not-an-email", "password": "x"})
    assert response.status_code == 422
    body = response.json()
    assert body["code"] == "validation_failed"
    assert {e["loc"] for e in body["errors"]} == {"email", "password"}


def test_missing_token_is_401() -> None:
    response = client.get("/me")
    assert response.status_code == 401
    assert response.json()["code"] == "unauthenticated"


def test_stub_is_501_problem() -> None:
    response = client.get("/auth/oidc/google/callback", params={"state": "test"})
    assert response.status_code == 501
    assert response.json()["code"] == "not_implemented"
