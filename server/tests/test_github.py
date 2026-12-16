"""The GitHub service: its OAuth2 hooks, the "New issue" action and the "Create issue"
reaction, against a fake GitHub."""

import asyncio
import base64
import json
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from area_server.catalogue.nodes import EventBatch, NodeContext
from area_server.catalogue.registry import NodeRegistry, create_registry
from area_server.catalogue.schemas import About
from area_server.connections.oauth2 import ClientCredentials, ProviderError, authorize_url
from area_server.main import app
from area_server.services import github
from area_server.services.github import CreateIssue, GitHubError, NewIssue

API = "https://github.example"
ISSUES = "/repos/team/area/issues"
TOKEN = "gho_secret"


def issue(number: int, *, pull_request: bool = False, **fields: Any) -> dict[str, Any]:
    item: dict[str, Any] = {
        "id": 1000 + number,
        "number": number,
        "title": f"Issue {number}",
        "body": f"Body {number}",
        "html_url": f"https://github.com/team/area/issues/{number}",
        "user": {"login": "octocat"},
        "labels": [],
    }
    if pull_request:
        item["pull_request"] = {"url": "..."}
    return item | fields


class FakeGitHub:
    """Lists `issues` (newest first) `page_size` at a time, with Link headers and an ETag."""

    def __init__(self, issues: list[dict[str, Any]], page_size: int = 100) -> None:
        self.issues = issues
        self.page_size = page_size
        self.requests: list[httpx2.Request] = []
        self.response: httpx2.Response | None = None

    @property
    def etag(self) -> str:
        return f'"{len(self.issues)}"'

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        if self.response is not None:
            return self.response
        if request.headers.get("If-None-Match") == self.etag:
            return httpx2.Response(304)
        page = int(request.url.params.get("page", "1"))
        start = (page - 1) * self.page_size
        headers = {"ETag": self.etag}
        if start + self.page_size < len(self.issues):
            headers["Link"] = f'<{API}{ISSUES}?page={page + 1}>; rel="next"'
        return httpx2.Response(
            200, json=self.issues[start : start + self.page_size], headers=headers
        )


def poll(fake: FakeGitHub, cursor: dict[str, Any] | None, token: str | None = TOKEN) -> EventBatch:
    node = NewIssue(API, httpx2.MockTransport(fake))
    params = node.validate_params({"repo": "team/area"})
    return asyncio.run(node.poll(params, NodeContext(access_token=token), cursor))


def numbers(batch: EventBatch) -> list[int]:
    return [event.output["number"] for event in batch.events]


def test_baseline_fires_nothing_and_remembers_the_highest_number() -> None:
    fake = FakeGitHub([issue(n) for n in range(250, 0, -1)])

    batch = poll(fake, None)

    assert batch.events == []
    assert batch.cursor == {"last_number": 250, "etag": '"250"'}
    # Newest first: the first page is enough, however many there are
    assert len(fake.requests) == 1


def test_baseline_counts_pull_requests_too() -> None:
    fake = FakeGitHub([issue(8, pull_request=True), issue(7)])

    assert poll(fake, None).cursor["last_number"] == 8


def test_baseline_of_an_empty_repo() -> None:
    assert poll(FakeGitHub([]), None).cursor["last_number"] == 0


def test_new_issues_fire_oldest_first() -> None:
    fake = FakeGitHub([issue(n) for n in range(5, 0, -1)])

    batch = poll(fake, {"last_number": 2, "etag": '"old"'})

    assert numbers(batch) == [3, 4, 5]
    assert batch.cursor == {"last_number": 5, "etag": '"5"'}


def test_more_new_issues_than_a_page_holds_are_all_found() -> None:
    fake = FakeGitHub([issue(n) for n in range(8, 0, -1)], page_size=2)

    batch = poll(fake, {"last_number": 3, "etag": None})

    assert numbers(batch) == [4, 5, 6, 7, 8]
    # Pages [8, 7], [6, 5], [4, 3]: stops at the first page holding an old issue
    assert len(fake.requests) == 3


def test_pull_requests_dont_fire_but_move_the_cursor() -> None:
    fake = FakeGitHub([issue(6, pull_request=True), issue(5), issue(4)])

    batch = poll(fake, {"last_number": 4, "etag": None})

    assert numbers(batch) == [5]
    assert batch.cursor["last_number"] == 6


def test_unchanged_list_is_not_downloaded_again() -> None:
    fake = FakeGitHub([issue(2), issue(1)])
    cursor = poll(fake, None).cursor

    batch = poll(fake, cursor)

    assert fake.requests[-1].headers["If-None-Match"] == '"2"'
    assert batch.events == []
    assert batch.cursor == cursor


def test_event_carries_the_declared_outputs() -> None:
    labelled = issue(
        2, body=None, labels=[{"name": "bug"}, {"name": "urgent"}], user={"login": "alice"}
    )
    fake = FakeGitHub([labelled, issue(1)])

    (event,) = poll(fake, {"last_number": 1, "etag": None}).events

    assert event.id == "1002"
    assert event.output == {
        "number": 2,
        "title": "Issue 2",
        "body": "",
        "url": "https://github.com/team/area/issues/2",
        "author": "alice",
        "labels": "bug, urgent",
    }
    declared = {output.key for output in NewIssue().outputs}
    assert set(event.output) == declared


def test_request_lists_every_issue_newest_first_with_the_token() -> None:
    fake = FakeGitHub([])

    poll(fake, None)

    request = fake.requests[0]
    assert request.url.path == ISSUES
    assert dict(request.url.params) == {
        "state": "all",
        "sort": "created",
        "direction": "desc",
        "per_page": "100",
    }
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    assert request.headers["X-GitHub-Api-Version"] == "2022-11-28"


def test_refused_request_names_the_reason_without_the_token() -> None:
    fake = FakeGitHub([])
    fake.response = httpx2.Response(404, json={"message": "Not Found"})

    with pytest.raises(GitHubError, match="404 Not Found") as caught:
        poll(fake, None)

    assert TOKEN not in str(caught.value)


def test_unreachable_github_is_a_github_error() -> None:
    def down(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError(f"failed {request.headers['Authorization']}", request=request)

    node = NewIssue(API, httpx2.MockTransport(down))
    params = node.validate_params({"repo": "team/area"})

    with pytest.raises(GitHubError, match="unreachable") as caught:
        asyncio.run(node.poll(params, NodeContext(access_token=TOKEN), None))

    assert TOKEN not in str(caught.value)


def test_polling_without_a_token_is_refused() -> None:
    fake = FakeGitHub([])

    with pytest.raises(GitHubError, match="not connected"):
        poll(fake, None, token=None)

    assert fake.requests == []


@pytest.mark.parametrize("repo", ["team/area", "a-b/c.d_e-f", "x/.github"])
def test_valid_repos(repo: str) -> None:
    assert NewIssue().validate_params({"repo": repo}).repo == repo


@pytest.mark.parametrize("repo", ["team", "team/area/issues", "../area", "team/", "/area", ""])
def test_invalid_repos(repo: str) -> None:
    with pytest.raises(ValidationError):
        NewIssue().validate_params({"repo": repo})


def call(handler: Any, use: Any) -> Any:
    """Runs `use(http)` with a client whose requests go to `handler`."""

    async def main() -> Any:
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler)) as http:
            return await use(http)

    return asyncio.run(main())


def test_account_is_the_github_login() -> None:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(200, json={"login": "octocat", "id": 1})

    assert call(handler, lambda http: github.fetch_login(http, TOKEN)) == "octocat"
    assert str(requests[0].url) == "https://api.github.com/user"
    assert requests[0].headers["Authorization"] == f"Bearer {TOKEN}"


def test_refused_login_is_a_provider_error() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(401, json={"message": "Bad credentials"})

    with pytest.raises(ProviderError):
        call(handler, lambda http: github.fetch_login(http, TOKEN))


def test_revoking_deletes_the_whole_grant() -> None:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(204)

    client = ClientCredentials("app-id", "app-secret")
    call(handler, lambda http: github.revoke_grant(http, client, TOKEN))

    (request,) = requests
    assert request.method == "DELETE"
    assert str(request.url) == "https://api.github.com/applications/app-id/grant"
    assert json.loads(request.content) == {"access_token": TOKEN}
    expected = base64.b64encode(b"app-id:app-secret").decode()
    assert request.headers["Authorization"] == f"Basic {expected}"


def test_refused_revocation_is_a_provider_error() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(422, json={"message": "Validation Failed"})

    with pytest.raises(ProviderError):
        call(handler, lambda http: github.revoke_grant(http, ClientCredentials("a", "b"), TOKEN))


def test_github_is_registered_as_an_oauth2_service_with_public_repo() -> None:
    registry = create_registry()

    service = registry.services["github"]
    assert service.auth == "oauth2"
    assert service.oauth is github.OAUTH
    assert github.OAUTH.scopes == ("public_repo",)
    assert isinstance(registry.actions["github.new_issue"], NewIssue)
    assert isinstance(registry.reactions["github.create_issue"], CreateIssue)


def test_authorize_url_asks_for_public_repo_only() -> None:
    url = authorize_url(
        github.OAUTH, ClientCredentials("app-id", "app-secret"), "https://cb", "s", "c"
    )

    assert url.startswith("https://github.com/login/oauth/authorize?")
    assert httpx2.URL(url).params["scope"] == "public_repo"


def test_action_appears_in_about() -> None:
    with TestClient(app) as client:
        response = client.get("/about.json")
        registry: NodeRegistry = app.state.node_registry

    about = About.model_validate(response.json())
    service = next(service for service in about.services if service.id == "github")
    assert service.auth == "oauth2"
    (reaction,) = service.reactions
    assert reaction == registry.reactions["github.create_issue"].to_catalogue()
    assert reaction.params["required"] == ["repo", "title"]
    assert [output.key for output in reaction.outputs] == ["number", "url"]
    (action,) = service.actions
    assert action == registry.actions["github.new_issue"].to_catalogue()
    assert action.params["required"] == ["repo"]
    assert [output.key for output in action.outputs] == [
        "number",
        "title",
        "body",
        "url",
        "author",
        "labels",
    ]


def create(handler: Any, params: dict[str, Any], token: str | None = TOKEN) -> dict[str, Any]:
    node = CreateIssue(API, httpx2.MockTransport(handler))
    return asyncio.run(node.execute(node.validate_params(params), NodeContext(access_token=token)))


def test_creating_posts_the_issue_with_its_labels() -> None:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(201, json=issue(42))

    params = {"repo": "team/area", "title": "Bug", "body": "From ntfy", "labels": "bug, , phone "}
    output = create(handler, params)

    assert output == {"number": 42, "url": "https://github.com/team/area/issues/42"}
    assert set(output) == {o.key for o in CreateIssue().outputs}
    (request,) = requests
    assert request.method == "POST"
    assert request.url.path == ISSUES
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    assert json.loads(request.content) == {
        "title": "Bug",
        "body": "From ntfy",
        "labels": ["bug", "phone"],
    }


def test_creating_leaves_out_empty_body_and_labels() -> None:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(201, json=issue(1))

    create(handler, {"repo": "team/area", "title": "Bug", "body": "", "labels": " , "})

    assert json.loads(requests[0].content) == {"title": "Bug"}


def test_connection_without_write_scope_is_told_to_reconnect() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        headers = {"X-OAuth-Scopes": ""}
        return httpx2.Response(404, json={"message": "Not Found"}, headers=headers)

    with pytest.raises(GitHubError, match="connect it again"):
        create(handler, {"repo": "team/area", "title": "Bug"})


def test_refused_create_names_the_reason() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        headers = {"X-OAuth-Scopes": "public_repo"}
        return httpx2.Response(410, json={"message": "Issues are disabled"}, headers=headers)

    with pytest.raises(GitHubError, match="410 Issues are disabled"):
        create(handler, {"repo": "team/area", "title": "Bug"})


def test_creating_without_a_token_is_refused() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        raise AssertionError("no request expected")

    with pytest.raises(GitHubError, match="not connected"):
        create(handler, {"repo": "team/area", "title": "Bug"}, token=None)


@pytest.mark.parametrize(
    "params",
    [
        {"repo": "team/area", "title": ""},
        {"repo": "team/area/../x", "title": "Bug"},
        {"repo": "team/area"},
        {"repo": "team/area", "title": "Bug", "assignees": "me"},
    ],
)
def test_invalid_create_params(params: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        CreateIssue().validate_params(params)
