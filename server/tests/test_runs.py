"""Run history: stable pages, persisted details and owner isolation."""

from base64 import urlsafe_b64encode
from uuid import uuid7

import pytest
from fastapi.testclient import TestClient
from support import EMAIL, FakeMailer, confirm, login, register, sql

MISSING = "0190f2b0-0000-7000-8000-000000000000"


@pytest.fixture
def owner(client: TestClient, mailer: FakeMailer) -> dict[str, str]:
    assert register(client).status_code == 201
    assert confirm(client, mailer.last_token()).status_code == 204
    return {"Authorization": f"Bearer {login(client).json()['access_token']}"}


@pytest.fixture
def workflow(db_url: str, owner: dict[str, str]) -> str:
    workflow_id = str(uuid7())
    sql(
        db_url,
        "INSERT INTO workflows (id, user_id, enabled, trigger_type, definition) "
        f"SELECT '{workflow_id}', id, false, 'fake.event', '{{}}' FROM users "
        f"WHERE email = '{EMAIL.lower()}'",
    )
    return workflow_id


def add_run(db_url: str, workflow: str, at: str = "2026-12-01T12:00:00Z") -> str:
    run_id = str(uuid7())
    sql(
        db_url,
        "INSERT INTO runs (id, workflow_id, status, definition, trigger_output, created_at) "
        f"VALUES ('{run_id}', '{workflow}', 'pending', '{{}}', '{{\"title\":\"bug\"}}', '{at}')",
    )
    return run_id


def test_pages_are_stable_with_equal_dates_and_new_runs(
    client: TestClient, db_url: str, owner: dict[str, str], workflow: str
) -> None:
    ids = [add_run(db_url, workflow, "2026-11-30T12:00:00Z")]
    ids += [add_run(db_url, workflow) for _ in range(4)]
    url = f"/workflows/{workflow}/runs"
    first = client.get(url, params={"limit": 2}, headers=owner)
    assert first.status_code == 200
    page = first.json()
    seen = [row["id"] for row in page["items"]]
    assert seen == list(reversed(ids))[:2]
    assert all(row["started_at"] is None for row in page["items"])
    assert all(row["created_at"] for row in page["items"])
    add_run(db_url, workflow, "2026-12-02T12:00:00Z")
    while page["next_cursor"]:
        response = client.get(
            url, params={"limit": 2, "cursor": page["next_cursor"]}, headers=owner
        )
        assert response.status_code == 200
        page = response.json()
        seen.extend(row["id"] for row in page["items"])
    assert seen == list(reversed(ids))


def test_empty_and_exact_pages_have_no_next_cursor(
    client: TestClient, db_url: str, owner: dict[str, str], workflow: str
) -> None:
    url = f"/workflows/{workflow}/runs"
    assert client.get(url, headers=owner).json() == {"items": [], "next_cursor": None}
    run_id = add_run(db_url, workflow)
    page = client.get(url, params={"limit": 1}, headers=owner).json()
    assert [row["id"] for row in page["items"]] == [run_id]
    assert page["next_cursor"] is None


@pytest.mark.parametrize("branch", [None, "then", "else"])
def test_details_keep_step_order_outputs_and_errors(
    client: TestClient, db_url: str, owner: dict[str, str], workflow: str, branch: str | None
) -> None:
    run_id = add_run(db_url, workflow)
    branch_sql = "NULL" if branch is None else f"'{branch}'"
    sql(
        db_url,
        f"UPDATE runs SET status = 'failed', branch = {branch_sql}, error = 'send failed', "
        "started_at = '2026-12-01T12:00:00Z', finished_at = '2026-12-01T12:01:00Z' "
        f"WHERE id = '{run_id}'",
    )
    # Insert out of order: the API must follow position, not insertion or node name.
    for position, node, output, error, status in [
        (2, "notify", "NULL", "'send failed'", "failed"),
        (0, "trigger", '\'{"title":"bug"}\'', "NULL", "succeeded"),
        (1, "check", "'{\"result\": true}'", "NULL", "succeeded"),
    ]:
        sql(
            db_url,
            "INSERT INTO run_steps "
            "(run_id, position, node_id, status, output, error, started_at, finished_at) "
            f"VALUES ('{run_id}', {position}, '{node}', '{status}', {output}, {error}, "
            "'2026-12-01T12:00:00Z', '2026-12-01T12:01:00Z')",
        )
    response = client.get(f"/runs/{run_id}", headers=owner)
    assert response.status_code == 200
    run = response.json()
    assert (run["status"], run["branch"], run["error"]) == ("failed", branch, "send failed")
    assert run["trigger_output"] == {"title": "bug"}
    assert [step["node_id"] for step in run["steps"]] == ["trigger", "check", "notify"]
    assert run["steps"][0]["output"] == run["trigger_output"]
    assert run["steps"][1]["output"] == {"result": True}
    assert run["steps"][2]["output"] is None
    assert run["steps"][2]["error"] == "send failed"


@pytest.mark.parametrize("status", ["pending", "running", "succeeded"])
def test_details_support_all_run_states(
    client: TestClient, db_url: str, owner: dict[str, str], workflow: str, status: str
) -> None:
    run_id = add_run(db_url, workflow)
    sql(db_url, f"UPDATE runs SET status = '{status}' WHERE id = '{run_id}'")
    response = client.get(f"/runs/{run_id}", headers=owner)
    assert response.status_code == 200
    run = response.json()
    assert run["status"] == status
    assert run["steps"] == []
    assert run["started_at"] is run["finished_at"] is run["branch"] is run["error"] is None


def test_other_users_and_missing_ids_return_404(
    client: TestClient, db_url: str, mailer: FakeMailer, owner: dict[str, str], workflow: str
) -> None:
    run_id = add_run(db_url, workflow)
    assert register(client, "bob@example.com").status_code == 201
    assert confirm(client, mailer.last_token()).status_code == 204
    bob = {"Authorization": f"Bearer {login(client, 'bob@example.com').json()['access_token']}"}
    for url in (
        f"/runs/{run_id}",
        f"/runs/{MISSING}",
        f"/workflows/{workflow}/runs",
        f"/workflows/{MISSING}/runs",
    ):
        response = client.get(url, headers=bob)
        assert response.status_code == 404
        assert response.json()["code"] == "not_found"
    assert client.get(f"/runs/{run_id}", headers=owner).status_code == 200


@pytest.mark.parametrize("limit", [0, -1, 101])
def test_invalid_limits(
    client: TestClient, owner: dict[str, str], workflow: str, limit: int
) -> None:
    assert (
        client.get(
            f"/workflows/{workflow}/runs", params={"limit": limit}, headers=owner
        ).status_code
        == 422
    )


@pytest.mark.parametrize(
    "cursor",
    [
        "",
        "%%%",
        "é",
        "e30=",
        urlsafe_b64encode(
            b'{"workflow_id":"0190f2b0-0000-7000-8000-000000000000",'
            b'"created_at":"2026-12-01T12:00:00","id":"0190f2b0-0000-7000-8000-000000000000"}'
        ).decode(),
    ],
)
def test_invalid_cursors(
    client: TestClient, owner: dict[str, str], workflow: str, cursor: str
) -> None:
    response = client.get(f"/workflows/{workflow}/runs", params={"cursor": cursor}, headers=owner)
    assert response.status_code == 422
    assert response.json()["errors"][0]["loc"] == "cursor"


def test_cursor_cannot_be_used_for_another_workflow(
    client: TestClient, db_url: str, owner: dict[str, str], workflow: str
) -> None:
    for _ in range(2):
        add_run(db_url, workflow)
    cursor = client.get(f"/workflows/{workflow}/runs", params={"limit": 1}, headers=owner).json()[
        "next_cursor"
    ]
    other = str(uuid7())
    sql(
        db_url,
        "INSERT INTO workflows (id, user_id, enabled, trigger_type, definition) "
        f"SELECT '{other}', user_id, false, trigger_type, definition FROM workflows "
        f"WHERE id = '{workflow}'",
    )
    response = client.get(f"/workflows/{other}/runs", params={"cursor": cursor}, headers=owner)
    assert response.status_code == 422


def test_history_needs_authentication(client: TestClient) -> None:
    for url in (f"/runs/{MISSING}", f"/workflows/{MISSING}/runs"):
        assert client.get(url).status_code == 401
