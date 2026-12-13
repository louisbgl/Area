"""ntfy push notifications (https://docs.ntfy.sh). No account: anyone knowing a topic reads it."""

from typing import Any, Literal

import httpx2
from pydantic import BaseModel, ConfigDict, Field

from area_server.catalogue.nodes import NodeContext, ReactionDefinition
from area_server.catalogue.schemas import OutputKey

DEFAULT_URL = "https://ntfy.sh"

Priority = Literal["min", "low", "default", "high", "max"]
# ntfy's JSON API only takes the number
PRIORITY_LEVELS: dict[Priority, int] = {"min": 1, "low": 2, "default": 3, "high": 4, "max": 5}


class NtfyError(RuntimeError):
    """A send that failed. The message is safe to show: it never contains the topic."""


class SendNotificationParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: str = Field(
        pattern=r"^[-_A-Za-z0-9]{1,64}$",
        description="Topic to publish to. Anyone who knows it can read it: pick a hard one.",
    )
    message: str = Field(min_length=1, description="Body of the notification.")
    title: str | None = Field(default=None, min_length=1, description="Optional title.")
    priority: Priority | None = Field(
        default=None,
        description="How loud the phone is: min and low are silent, high and max ring longer.",
    )


class SendNotification(ReactionDefinition[SendNotificationParams]):
    id = "ntfy.send"
    name = "Send notification"
    description = "Send a push notification to an ntfy topic."
    params_model = SendNotificationParams

    def __init__(
        self, base_url: str = DEFAULT_URL, transport: httpx2.AsyncBaseTransport | None = None
    ) -> None:
        """`base_url` comes from server config, never from workflow params: users can't
        make the server call arbitrary URLs. `transport` lets tests fake the server."""
        self.base_url = base_url
        self.transport = transport
        self.outputs = [
            OutputKey(key="id", type="string", description="Id ntfy gave the notification"),
            OutputKey(key="time", type="number", description="Unix time it was sent at"),
        ]

    async def execute(self, params: SendNotificationParams, context: NodeContext) -> dict[str, Any]:
        # JSON publishing, not headers: header values must be latin-1, so emoji titles would fail
        body: dict[str, Any] = params.model_dump(exclude_none=True)
        if params.priority is not None:
            body["priority"] = PRIORITY_LEVELS[params.priority]
        try:
            async with httpx2.AsyncClient(transport=self.transport, timeout=10) as client:
                response = await client.post(self.base_url, json=body)
        except httpx2.HTTPError as exc:
            # The exception text can hold the URL, and so the topic: only name the failure
            raise NtfyError(f"ntfy unreachable: {type(exc).__name__}") from None

        if response.is_error:
            raise NtfyError(f"ntfy refused the notification: {_reason(response)}")
        sent = _json(response)
        if not isinstance(sent, dict) or "id" not in sent or "time" not in sent:
            raise NtfyError("ntfy sent an unexpected response")
        return {"id": str(sent["id"]), "time": sent["time"]}


def _json(response: httpx2.Response) -> Any:
    """The decoded body, or `None` if it isn't JSON."""
    try:
        return response.json()
    except ValueError:
        return None


def _reason(response: httpx2.Response) -> str:
    """ntfy errors look like `{"http": 429, "error": "limit reached"}`; fall back to the status."""
    body = _json(response)
    error = body.get("error") if isinstance(body, dict) else None
    if isinstance(error, str) and error:
        return f"{response.status_code} {error}"
    return f"{response.status_code} {response.reason_phrase}"
