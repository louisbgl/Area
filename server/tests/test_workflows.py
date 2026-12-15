"""Workflow CRUD: save-time validation, ownership, enable/disable, summaries."""

from collections.abc import Iterator
from typing import Any

import pytest
from fake_nodes import fake_registry
from fastapi.testclient import TestClient
from support import EMAIL, FakeMailer, headers_for, sql

from area_server.catalogue.registry import get_registry
from area_server.connections.crypto import token_cipher
from area_server.main import app

MISSING = "0190f2b0-0000-7000-8000-000000000000"


@pytest.fixture(autouse=True)
def registry() -> Iterator[None]:
    app.dependency_overrides[get_registry] = fake_registry
    yield
    app.dependency_overrides.pop(get_registry, None)


@pytest.fixture
def alice(client: TestClient, mailer: FakeMailer) -> dict[str, str]:
    return headers_for(client, mailer, EMAIL)


@pytest.fixture
def bob(client: TestClient, mailer: FakeMailer, alice: dict[str, str]) -> dict[str, str]:
    return headers_for(client, mailer, "bob@example.com")


def connect(db_url: str, service: str, email: str = EMAIL) -> None:
    sql(
        db_url,
        "INSERT INTO connections (id, user_id, service, access_token, scopes) "
        f"SELECT gen_random_uuid(), id, '{service}', "
        f"'{token_cipher().encrypt(b'token').decode()}', '' FROM users "
        f"WHERE email = '{email.lower()}'",
    )


def document(**changes: Any) -> dict[str, Any]:
    doc: dict[str, Any] = {
        "name": "Bug alerts",
        "trigger": {"type": "hub.new_issue", "params": {"repo": "team/area"}},
        "steps": [
            {"id": "notify", "type": "local.send", "params": {"message": "{{ trigger.title }}"}}
        ],
        "condition": {
            "id": "is_bug",
            "left": "{{ trigger.label }}",
            "operator": "equals",
            "right": "bug",
            "then": [{"id": "alert", "type": "local.send", "params": {"message": "Bug!"}}],
            "else": [],
        },
    }
    return doc | changes


@pytest.fixture
def created(client: TestClient, db_url: str, alice: dict[str, str]) -> dict[str, Any]:
    connect(db_url, "hub")
    response = client.post("/workflows", json=document(), headers=alice)
    assert response.status_code == 201
    body: dict[str, Any] = response.json()
    return body


def test_create_returns_the_full_document(created: dict[str, Any]) -> None:
    expected = {"schema_version": 1, "enabled": True} | document()
    assert {key: created[key] for key in expected} == expected
    assert {"id", "created_at", "updated_at"} <= set(created)


def test_create_stores_enabled_and_trigger_type_in_columns(
    db_url: str, created: dict[str, Any]
) -> None:
    ((enabled, trigger_type, definition),) = sql(
        db_url, "SELECT enabled, trigger_type, definition FROM workflows"
    )
    assert (enabled, trigger_type) == (True, "hub.new_issue")
    assert "enabled" not in definition
    assert definition["schema_version"] == 1


def test_get_returns_what_was_saved(
    client: TestClient, alice: dict[str, str], created: dict[str, Any]
) -> None:
    response = client.get(f"/workflows/{created['id']}", headers=alice)

    assert response.status_code == 200
    assert response.json() == created


def test_invalid_workflow_is_refused_with_every_error(
    client: TestClient, db_url: str, alice: dict[str, str]
) -> None:
    connect(db_url, "hub")
    doc = document(trigger={"type": "hub.new_issu"})
    doc["steps"][0]["params"]["message"] = "{{ alert.id }}"

    response = client.post("/workflows", json=doc, headers=alice)

    assert response.status_code == 422
    assert response.json()["code"] == "validation_failed"
    assert [(e["loc"], e["code"]) for e in response.json()["errors"]] == [
        ("trigger.type", "unknown_node_type"),
        ("steps.0.params.message", "unavailable_key_path"),
    ]
    assert sql(db_url, "SELECT count(*) FROM workflows") == [(0,)]


def test_saving_needs_the_services_connected(
    client: TestClient, db_url: str, alice: dict[str, str]
) -> None:
    response = client.post("/workflows", json=document(), headers=alice)

    assert response.status_code == 422
    assert [(e["loc"], e["code"]) for e in response.json()["errors"]] == [
        ("trigger.type", "service_not_connected")
    ]
    connect(db_url, "hub")
    retried = client.post("/workflows", json=document(), headers=alice)
    assert retried.status_code == 201


def test_list_gives_summaries_with_the_last_run(
    client: TestClient, db_url: str, alice: dict[str, str], created: dict[str, Any]
) -> None:
    other = client.post("/workflows", json=document(name="Second"), headers=alice).json()
    for status, at in [("failed", "2026-12-01"), ("succeeded", "2026-12-02")]:
        sql(
            db_url,
            "INSERT INTO runs (id, workflow_id, status, definition, trigger_output, created_at) "
            f"VALUES (gen_random_uuid(), '{created['id']}', '{status}', '{{}}', '{{}}', '{at}')",
        )

    response = client.get("/workflows", headers=alice)

    assert response.status_code == 200
    second, first = response.json()
    assert (second["id"], second["name"], second["last_run_status"]) == (
        other["id"],
        "Second",
        None,
    )
    assert second["last_run_at"] is None
    assert first["id"] == created["id"]
    assert (first["enabled"], first["trigger_type"]) == (True, "hub.new_issue")
    assert first["last_run_status"] == "succeeded"
    assert first["last_run_at"].startswith("2026-12-02")


def test_replace_saves_the_new_document(
    client: TestClient, alice: dict[str, str], created: dict[str, Any]
) -> None:
    doc = document(name="Renamed", enabled=False, condition=None)

    response = client.put(f"/workflows/{created['id']}", json=doc, headers=alice)

    assert response.status_code == 200
    assert response.json()["name"] == "Renamed"
    assert response.json()["enabled"] is False
    assert response.json()["condition"] is None
    assert client.get(f"/workflows/{created['id']}", headers=alice).json() == response.json()


def test_replace_is_validated(
    client: TestClient, alice: dict[str, str], created: dict[str, Any]
) -> None:
    doc = document(steps=[{"id": "notify", "type": "local.send", "params": {}}])

    response = client.put(f"/workflows/{created['id']}", json=doc, headers=alice)

    assert response.status_code == 422
    assert response.json()["errors"][0]["loc"] == "steps.0.params.message"


@pytest.mark.parametrize(("repo", "kept"), [("team/area", 1), ("team/other", 0)])
def test_changing_the_trigger_resets_the_hook_state(
    client: TestClient,
    db_url: str,
    alice: dict[str, str],
    created: dict[str, Any],
    repo: str,
    kept: int,
) -> None:
    workflow = created["id"]
    sql(db_url, f"INSERT INTO hook_states (workflow_id, cursor) VALUES ('{workflow}', '{{}}')")
    sql(db_url, f"INSERT INTO seen_events (workflow_id, event_id) VALUES ('{workflow}', 'e1')")
    doc = document(name="Renamed", trigger={"type": "hub.new_issue", "params": {"repo": repo}})

    response = client.put(f"/workflows/{workflow}", json=doc, headers=alice)
    assert response.status_code == 200

    assert sql(db_url, "SELECT count(*) FROM hook_states") == [(kept,)]
    assert sql(db_url, "SELECT count(*) FROM seen_events") == [(kept,)]


def test_patch_toggles_enabled(
    client: TestClient, alice: dict[str, str], created: dict[str, Any]
) -> None:
    url = f"/workflows/{created['id']}"

    off = client.patch(url, json={"enabled": False}, headers=alice)
    on = client.patch(url, json={"enabled": True}, headers=alice)

    assert (off.status_code, off.json()["enabled"]) == (200, False)
    assert (on.status_code, on.json()["enabled"]) == (200, True)
    assert on.json()["name"] == created["name"]


def test_enabling_with_a_disconnected_service_is_a_409(
    client: TestClient, db_url: str, alice: dict[str, str], created: dict[str, Any]
) -> None:
    url = f"/workflows/{created['id']}"
    disabled = client.patch(url, json={"enabled": False}, headers=alice)
    assert disabled.status_code == 200
    sql(db_url, "DELETE FROM connections")

    response = client.patch(url, json={"enabled": True}, headers=alice)

    assert response.status_code == 409
    assert response.json()["code"] == "service_not_connected"
    assert response.json()["errors"][0]["loc"] == "trigger.type"
    assert client.get(url, headers=alice).json()["enabled"] is False


def test_delete_removes_the_workflow_and_its_runs(
    client: TestClient, db_url: str, alice: dict[str, str], created: dict[str, Any]
) -> None:
    url = f"/workflows/{created['id']}"
    sql(
        db_url,
        "INSERT INTO runs (id, workflow_id, status, definition, trigger_output) "
        f"VALUES (gen_random_uuid(), '{created['id']}', 'pending', '{{}}', '{{}}')",
    )

    response = client.delete(url, headers=alice)
    assert response.status_code == 204

    assert client.get(url, headers=alice).status_code == 404
    assert sql(db_url, "SELECT count(*) FROM runs") == [(0,)]


@pytest.mark.parametrize(
    ("method", "body"),
    [("GET", None), ("PUT", document()), ("PATCH", {"enabled": False}), ("DELETE", None)],
)
def test_someone_elses_workflow_is_a_404(
    client: TestClient,
    alice: dict[str, str],
    bob: dict[str, str],
    created: dict[str, Any],
    method: str,
    body: dict[str, Any] | None,
) -> None:
    for workflow in (created["id"], MISSING):
        response = client.request(method, f"/workflows/{workflow}", json=body, headers=bob)
        assert response.status_code == 404
        assert response.json()["code"] == "not_found"
    assert client.get(f"/workflows/{created['id']}", headers=alice).json() == created


def test_list_only_shows_your_own_workflows(
    client: TestClient, bob: dict[str, str], created: dict[str, Any]
) -> None:
    assert client.get("/workflows", headers=bob).json() == []


def test_archive_disables_and_preserves_history(
    client: TestClient, db_url: str, alice: dict[str, str], created: dict[str, Any]
) -> None:
    url = f"/workflows/{created['id']}"
    sql(
        db_url,
        "INSERT INTO runs (id, workflow_id, status, definition, trigger_output) "
        f"VALUES (gen_random_uuid(), '{created['id']}', 'succeeded', '{{}}', '{{}}')",
    )
    for _ in range(2):
        archived = client.post(f"{url}/archive", headers=alice)
        assert archived.status_code == 204
    assert client.get("/workflows", headers=alice).json() == []
    saved = client.get(url, headers=alice).json()
    assert saved["name"] == created["name"]
    assert saved["enabled"] is False
    assert sql(db_url, "SELECT count(*) FROM runs") == [(1,)]
    enabled = client.patch(url, json={"enabled": True}, headers=alice)
    assert enabled.status_code == 409
    replaced = client.put(url, json=document(), headers=alice)
    assert replaced.status_code == 409


def test_archive_checks_ownership(
    client: TestClient, bob: dict[str, str], created: dict[str, Any]
) -> None:
    for workflow in (created["id"], MISSING):
        response = client.post(f"/workflows/{workflow}/archive", headers=bob)
        assert response.status_code == 404
