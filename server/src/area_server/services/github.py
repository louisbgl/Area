"""GitHub (https://docs.github.com/rest), connected through an OAuth App.

Scope: `public_repo`, so "Create issue" can write. It also lets the token write code to
every public repository of the user: OAuth Apps have nothing narrower. Private
repositories stay out of reach. The reasons are in docs/SERVICES.md.
"""

from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

import httpx2
from pydantic import BaseModel, ConfigDict, Field

from area_server.catalogue.nodes import (
    ActionDefinition,
    Event,
    EventBatch,
    NodeContext,
    ReactionDefinition,
)
from area_server.catalogue.schemas import OutputKey
from area_server.connections.oauth2 import ClientCredentials, OAuth2Config, ProviderError

API_URL = "https://api.github.com"
HEADERS = {"Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
PAGE_SIZE = 100
REPO_PATTERN = r"^[A-Za-z0-9-]{1,39}/[A-Za-z0-9._-]{1,100}$"
WRITE_SCOPES = {"public_repo", "repo"}


class GitHubError(RuntimeError):
    """A call that failed. The message is safe to show: it never contains the token."""


async def fetch_login(http: httpx2.AsyncClient, access_token: str) -> str | None:
    """The GitHub login, shown as "connected as ..."."""
    try:
        response = await http.get(
            f"{API_URL}/user", headers=HEADERS | {"Authorization": f"Bearer {access_token}"}
        )
    except httpx2.HTTPError as exc:
        raise ProviderError(f"GitHub unreachable: {type(exc).__name__}") from None
    if response.is_error:
        raise ProviderError(f"GitHub refused /user: {response.status_code}")
    body = _json(response)
    login = body.get("login") if isinstance(body, dict) else None
    return login if isinstance(login, str) else None


async def revoke_grant(
    http: httpx2.AsyncClient, client: ClientCredentials, access_token: str
) -> None:
    """Deletes the whole authorization, not only this token: the app leaves the user's
    "Authorized OAuth Apps", and the next connection shows the consent screen again."""
    try:
        response = await http.request(
            "DELETE",
            f"{API_URL}/applications/{client.client_id}/grant",
            json={"access_token": access_token},
            auth=(client.client_id, client.client_secret),
            headers=HEADERS,
        )
    except httpx2.HTTPError as exc:
        raise ProviderError(f"GitHub unreachable: {type(exc).__name__}") from None
    if response.is_error:
        raise ProviderError(f"GitHub refused the revocation: {response.status_code}")


OAUTH = OAuth2Config(
    authorize_url="https://github.com/login/oauth/authorize",
    token_url="https://github.com/login/oauth/access_token",  # noqa: S106 - a URL, not a secret
    scopes=("public_repo",),
    revoke=revoke_grant,
    fetch_account=fetch_login,
)


class NewIssueParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    repo: str = Field(
        pattern=REPO_PATTERN,
        description="Public repository to watch, as owner/name.",
    )


@dataclass(frozen=True)
class _Page:
    items: list[dict[str, Any]]
    next_url: str | None
    etag: str | None


class NewIssue(ActionDefinition[NewIssueParams]):
    id = "github.new_issue"
    name = "New issue"
    description = "When an issue is opened in a public repository."
    params_model = NewIssueParams

    def __init__(
        self, base_url: str = API_URL, transport: httpx2.AsyncBaseTransport | None = None
    ) -> None:
        """`transport` lets tests fake GitHub."""
        self.base_url = base_url
        self.transport = transport
        self.outputs = [
            OutputKey(key="number", type="number", description="Issue number in the repo"),
            OutputKey(key="title", type="string", description="Title"),
            OutputKey(key="body", type="string", description="Description, empty if none"),
            OutputKey(key="url", type="string", description="Link to the issue"),
            OutputKey(key="author", type="string", description="Login of who opened it"),
            OutputKey(key="labels", type="string", description="Label names, comma-separated"),
        ]

    async def poll(
        self, params: NewIssueParams, context: NodeContext, cursor: Mapping[str, Any] | None
    ) -> EventBatch:
        """Issue numbers only go up (pull requests share them), so the cursor is the
        highest number seen. Issues come newest first: the first page holds it."""
        if context.access_token is None:
            raise GitHubError("GitHub is not connected")
        headers = HEADERS | {"Authorization": f"Bearer {context.access_token}"}
        async with httpx2.AsyncClient(
            base_url=self.base_url, transport=self.transport, timeout=10, headers=headers
        ) as client:
            url = f"/repos/{params.repo}/issues"
            if cursor is None:
                first = await _get(client, url, _FIRST_PAGE, etag=None)
                assert first is not None  # noqa: S101 - no ETag sent, so never a 304
                latest = max((issue["number"] for issue in first.items), default=0)
                return EventBatch([], {"last_number": latest, "etag": first.etag})

            last: int = cursor["last_number"]
            first = await _get(client, url, _FIRST_PAGE, etag=cursor.get("etag"))
            if first is None:  # 304: nothing changed, and it doesn't count in the rate limit
                return EventBatch([], dict(cursor))
            new = await _newer_than(client, first, last)

        # The issues endpoint lists pull requests too
        issues = [issue for issue in new if "pull_request" not in issue]
        events = [Event(id=str(issue["id"]), output=_output(issue)) for issue in reversed(issues)]
        latest = max([last, *(issue["number"] for issue in new)])
        return EventBatch(events, {"last_number": latest, "etag": first.etag})


async def _newer_than(client: httpx2.AsyncClient, page: _Page, last: int) -> list[dict[str, Any]]:
    """Every item numbered above `last`, newest first, across as many pages as needed."""
    new: list[dict[str, Any]] = []
    while True:
        fresh = [item for item in page.items if item["number"] > last]
        new += fresh
        if len(fresh) < len(page.items) or page.next_url is None:
            return new
        # The next page's URL already carries the query string
        next_page = await _get(client, page.next_url, None, etag=None)
        assert next_page is not None  # noqa: S101 - no ETag sent, so never a 304
        page = next_page


_FIRST_PAGE = {"state": "all", "sort": "created", "direction": "desc", "per_page": PAGE_SIZE}


async def _get(
    client: httpx2.AsyncClient, url: str, params: dict[str, Any] | None, etag: str | None
) -> _Page | None:
    """One page of issues, newest first. `None` if GitHub says it didn't change (304)."""
    headers = {"If-None-Match": etag} if etag else {}
    try:
        response = await client.get(url, params=params, headers=headers)
    except httpx2.HTTPError as exc:
        raise GitHubError(f"GitHub unreachable: {type(exc).__name__}") from None
    if response.status_code == 304:
        return None
    if response.is_error:
        raise GitHubError(f"GitHub refused the request: {_reason(response)}")
    items = _json(response)
    if not isinstance(items, list):
        raise GitHubError("GitHub sent an unexpected response")
    return _Page(
        items=items,
        next_url=response.links.get("next", {}).get("url"),
        etag=response.headers.get("ETag"),
    )


class CreateIssueParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    repo: str = Field(pattern=REPO_PATTERN, description="Public repository, as owner/name.")
    title: str = Field(min_length=1, max_length=256, description="Title of the issue.")
    body: str | None = Field(default=None, description="Optional description, in Markdown.")
    labels: str | None = Field(
        default=None,
        description="Optional label names, comma-separated. Only the repository's "
        "collaborators can label: GitHub drops them for anyone else.",
    )


class CreateIssue(ReactionDefinition[CreateIssueParams]):
    id = "github.create_issue"
    name = "Create issue"
    description = "Open an issue in a public repository."
    params_model = CreateIssueParams

    def __init__(
        self, base_url: str = API_URL, transport: httpx2.AsyncBaseTransport | None = None
    ) -> None:
        """`transport` lets tests fake GitHub."""
        self.base_url = base_url
        self.transport = transport
        self.outputs = [
            OutputKey(key="number", type="number", description="Number of the new issue"),
            OutputKey(key="url", type="string", description="Link to the new issue"),
        ]

    async def execute(self, params: CreateIssueParams, context: NodeContext) -> dict[str, Any]:
        if context.access_token is None:
            raise GitHubError("GitHub is not connected")
        body: dict[str, Any] = {"title": params.title}
        if params.body:
            body["body"] = params.body
        labels = [name.strip() for name in (params.labels or "").split(",") if name.strip()]
        if labels:
            body["labels"] = labels
        headers = HEADERS | {"Authorization": f"Bearer {context.access_token}"}
        async with httpx2.AsyncClient(
            base_url=self.base_url, transport=self.transport, timeout=10, headers=headers
        ) as client:
            try:
                response = await client.post(f"/repos/{params.repo}/issues", json=body)
            except httpx2.HTTPError as exc:
                raise GitHubError(f"GitHub unreachable: {type(exc).__name__}") from None
        if response.is_error:
            if _lacks_write_scope(response):
                raise GitHubError(
                    "The GitHub connection can't create issues: it was made before this "
                    "reaction existed. Disconnect GitHub, then connect it again."
                )
            raise GitHubError(f"GitHub refused to create the issue: {_reason(response)}")
        issue = _json(response)
        try:
            return {"number": issue["number"], "url": issue["html_url"]}
        except KeyError, TypeError:
            raise GitHubError("GitHub sent an unexpected response") from None


def _lacks_write_scope(response: httpx2.Response) -> bool:
    """GitHub lists the token's scopes in `X-OAuth-Scopes` on every response. A token
    without a write scope gets a bare 404 when creating an issue, like a missing repo."""
    granted = response.headers.get("X-OAuth-Scopes")
    if granted is None:
        return False
    return not WRITE_SCOPES & {scope.strip() for scope in granted.split(",")}


def _json(response: httpx2.Response) -> Any:
    """The decoded body, or `None` if it isn't JSON."""
    try:
        return response.json()
    except ValueError:
        return None


def _reason(response: httpx2.Response) -> str:
    """GitHub errors look like `{"message": "Not Found"}`; fall back to the status."""
    body = _json(response)
    message = body.get("message") if isinstance(body, dict) else None
    if isinstance(message, str) and message:
        return f"{response.status_code} {message}"
    return f"{response.status_code} {response.reason_phrase}"


def _output(issue: dict[str, Any]) -> dict[str, Any]:
    return {
        "number": issue["number"],
        "title": issue["title"],
        # Substitution refuses null: an issue without a description gives an empty string
        "body": issue.get("body") or "",
        "url": issue["html_url"],
        "author": issue["user"]["login"],
        "labels": ", ".join(label["name"] for label in issue.get("labels", [])),
    }
