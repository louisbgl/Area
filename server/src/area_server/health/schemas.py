from typing import Literal

from pydantic import BaseModel


class Check(BaseModel):
    status: Literal["up", "down", "disabled", "not_configured"]
    required: bool
    """A required check that is down makes the whole server `down`."""
    latency_ms: int | None = None
    error: str | None = None
    """Why it's down: `timeout`, `unreachable`, `stale`, `http_<status>`. Never a message."""


OverallStatus = Literal["ok", "degraded", "down"]


class Health(BaseModel):
    status: OverallStatus
    """`down`: a required check is down (HTTP 503). `degraded`: an optional one is (HTTP 200)."""
    database: Check
    hook_runner: Check
    auth_providers: dict[str, Check]
    """One per OAuth2 service, by service id."""
