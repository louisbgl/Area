from fastapi.testclient import TestClient

from area_server.main import app

client = TestClient(app)


def test_web_can_read_api_errors() -> None:
    response = client.get("/workflows", headers={"Origin": "http://localhost:8081"})
    assert response.status_code == 401
    assert response.json()["code"] == "unauthenticated"
    assert response.headers["access-control-allow-origin"] == "http://localhost:8081"


def test_preflight_allows_json_and_authorization() -> None:
    response = client.options(
        "/workflows",
        headers={
            "Origin": "http://127.0.0.1:8081",
            "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "authorization,content-type",
        },
    )
    assert response.status_code == 200
    assert response.headers["access-control-allow-origin"] == "http://127.0.0.1:8081"


def test_other_origins_are_not_allowed() -> None:
    response = client.get("/workflows", headers={"Origin": "https://unrelated.example"})
    assert "access-control-allow-origin" not in response.headers


def test_allowed_origins_may_send_the_refresh_cookie() -> None:
    response = client.get("/workflows", headers={"Origin": "http://localhost:8081"})
    assert response.headers["access-control-allow-credentials"] == "true"
