"""Where the server may send a browser back at the end of an OAuth2 or OIDC flow."""

import os

import httpx2

from area_server.errors import ApiError

DEFAULT_REDIRECT_URIS = "http://localhost:8081/connections"


def allowed_redirect_uris() -> set[str]:
    raw = os.getenv("REDIRECT_URIS", DEFAULT_REDIRECT_URIS)
    return {uri.strip() for uri in raw.split(",") if uri.strip()}


def ensure_allowed(redirect_uri: str) -> None:
    """Exact match only: a prefix match would accept `https://app.example.evil.io`."""
    if redirect_uri not in allowed_redirect_uris():
        raise ApiError(400, "redirect_uri_not_allowed", "redirect_uri is not in the allow list")


def with_params(redirect_uri: str, **params: str) -> str:
    """`redirect_uri` with `params` added to its query string."""
    return str(httpx2.URL(redirect_uri).copy_merge_params(params))
