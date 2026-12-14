"""ntfy push notifications (https://docs.ntfy.sh). No account: anyone knowing a topic reads it."""

from collections.abc import Mapping
from typing import Any, Literal

import httpx2
from pydantic import BaseModel, ConfigDict, Field, ValidationError

from area_server.catalogue.nodes import (
    ActionDefinition,
    Event,
    EventBatch,
    NodeContext,
    ReactionDefinition,
)
from area_server.catalogue.schemas import OutputKey

DEFAULT_URL = "https://ntfy.sh"
TOPIC_PATTERN = r"^[-_A-Za-z0-9]{1,64}$"

Priority = Literal["min", "low", "default", "high", "max"]
# ntfy's JSON API only takes the number
PRIORITY_LEVELS: dict[Priority, int] = {"min": 1, "low": 2, "default": 3, "high": 4, "max": 5}


class NtfyError(RuntimeError):
    """A call that failed. The message is safe to show: it never contains the topic."""


class SendNotificationParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: str = Field(
        pattern=TOPIC_PATTERN,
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
        response = await _request(self.transport, "POST", self.base_url, json=body)

        if response.is_error:
            raise NtfyError(f"ntfy refused the notification: {_reason(response)}")
        sent = _json(response)
        if not isinstance(sent, dict) or "id" not in sent or "time" not in sent:
            raise NtfyError("ntfy sent an unexpected response")
        return {"id": str(sent["id"]), "time": sent["time"]}


class MessageReceivedParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    topic: str = Field(
        pattern=TOPIC_PATTERN,
        description="Topic to watch. Anyone who knows it can start the workflow: pick a hard one.",
    )


class _Message(BaseModel):
    """One line of ntfy's JSON stream. Other fields are ignored."""

    id: str
    time: int
    event: str
    message: str = ""
    title: str = ""


class MessageReceived(ActionDefinition[MessageReceivedParams]):
    """Polls the topic's cache with `poll=1&since=<last seen id>`.

    ntfy may resend a few messages: those published in the same second as the `since`
    message, or the whole cache when that message expired. The hook runner drops them by
    event id. Messages it writes to its cache late (ntfy.sh batches writes, about a second)
    are still returned after the `since` message, even with an older `time`: don't filter
    by time here, or they would be lost.

    Limits: ntfy only keeps messages for a while (12 hours on ntfy.sh), and only returns
    part of a large backlog, so messages older than that between two checks are missed.
    Messages sent with `Cache: no` are never seen. Anyone knowing the topic can trigger it.
    """

    id = "ntfy.message_received"
    name = "Message received"
    description = "A message is published to an ntfy topic, for example from the ntfy app."
    params_model = MessageReceivedParams

    def __init__(
        self, base_url: str = DEFAULT_URL, transport: httpx2.AsyncBaseTransport | None = None
    ) -> None:
        """Same as `SendNotification`: the URL comes from server config, never from params."""
        self.base_url = base_url
        self.transport = transport
        self.outputs = [
            OutputKey(key="message", type="string", description="Body of the message"),
            OutputKey(key="title", type="string", description="Title, empty if none was set"),
            OutputKey(key="id", type="string", description="Id ntfy gave the message"),
            OutputKey(key="time", type="number", description="Unix time it was published at"),
        ]

    async def poll(
        self,
        params: MessageReceivedParams,
        context: NodeContext,
        cursor: Mapping[str, Any] | None,
    ) -> EventBatch:
        last_id = cursor.get("last_id") if cursor else None
        # No message yet (empty topic at baseline): everything cached since is new
        messages = await self._messages(params.topic, since=last_id or "all")

        new = [] if cursor is None else [m for m in messages if m.id != last_id]
        next_id = messages[-1].id if messages else last_id
        events = [
            Event(
                id=m.id, output={"message": m.message, "title": m.title, "id": m.id, "time": m.time}
            )
            for m in new
        ]
        return EventBatch(events=events, cursor={"last_id": next_id})

    async def _messages(self, topic: str, since: str) -> list[_Message]:
        """Cached `message` events of the topic after `since`, oldest first."""
        url = f"{self.base_url.rstrip('/')}/{topic}/json"
        response = await _request(self.transport, "GET", url, params={"poll": "1", "since": since})
        if response.is_error:
            raise NtfyError(f"ntfy refused the check: {_reason(response)}")

        messages: list[_Message] = []
        for line in response.text.splitlines():
            if not line.strip():
                continue
            try:
                message = _Message.model_validate_json(line)
            except ValidationError:
                raise NtfyError("ntfy sent an unexpected response") from None
            if message.event == "message":
                messages.append(message)
        return sorted(messages, key=lambda m: m.time)


async def _request(
    transport: httpx2.AsyncBaseTransport | None, method: str, url: str, **kwargs: Any
) -> httpx2.Response:
    try:
        async with httpx2.AsyncClient(transport=transport, timeout=10) as client:
            return await client.request(method, url, **kwargs)
    except httpx2.HTTPError as exc:
        # The exception text can hold the URL, and so the topic: only name the failure
        raise NtfyError(f"ntfy unreachable: {type(exc).__name__}") from None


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
