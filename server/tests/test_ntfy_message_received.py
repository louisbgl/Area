import asyncio
import json
from collections.abc import Callable, Mapping
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from area_server.catalogue.nodes import EventBatch, NodeContext
from area_server.catalogue.registry import create_registry
from area_server.catalogue.schemas import About
from area_server.main import app
from area_server.services.ntfy import MessageReceived, NtfyError

TOPIC = "area-secret-topic"


def message(id: str, time: int, text: str = "hello", **extra: Any) -> dict[str, Any]:
    return {"id": id, "time": time, "event": "message", "topic": TOPIC, "message": text, **extra}


class FakeNtfy:
    """Answers `/<topic>/json?poll=1&since=...` like ntfy: newline-delimited JSON, oldest first.

    An unknown `since` id replays the whole cache, as ntfy does for an expired message.
    """

    def __init__(self, *messages: dict[str, Any]) -> None:
        self.messages = list(messages)
        self.requests: list[httpx2.Request] = []

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        since = request.url.params["since"]
        ids = [m["id"] for m in self.messages]
        replay = self.messages[ids.index(since) + 1 :] if since in ids else self.messages
        return httpx2.Response(200, text="".join(json.dumps(m) + "\n" for m in replay))

    @property
    def since(self) -> str:
        return self.requests[-1].url.params["since"]


def poll(
    handler: Callable[[httpx2.Request], httpx2.Response], cursor: Mapping[str, Any] | None
) -> EventBatch:
    node = MessageReceived("https://ntfy.example/", httpx2.MockTransport(handler))
    return asyncio.run(node.poll(node.validate_params({"topic": TOPIC}), NodeContext(), cursor))


def test_baseline_ignores_existing_messages() -> None:
    fake = FakeNtfy(message("a", 100), message("b", 101))

    batch = poll(fake, None)

    request = fake.requests[0]
    assert request.method == "GET"
    assert str(request.url.copy_with(query=None)) == f"https://ntfy.example/{TOPIC}/json"
    assert request.url.params["poll"] == "1"
    assert fake.since == "all"
    assert batch.events == []
    assert batch.cursor == {"last_id": "b"}


def test_new_messages_fire_once_each_in_order() -> None:
    fake = FakeNtfy(message("a", 100))
    cursor = poll(fake, None).cursor
    fake.messages += [message("b", 105, "retry daily", title="Ops"), message("c", 106, "bug")]

    batch = poll(fake, cursor)

    assert fake.since == "a"
    assert [e.id for e in batch.events] == ["b", "c"]
    assert batch.events[0].output == {
        "message": "retry daily",
        "title": "Ops",
        "id": "b",
        "time": 105,
    }
    assert batch.cursor == {"last_id": "c"}
    assert poll(fake, batch.cursor).events == []


def test_empty_topic_baseline_then_first_message() -> None:
    fake = FakeNtfy()
    cursor = poll(fake, None).cursor
    assert cursor == {"last_id": None}
    fake.messages.append(message("a", 100))

    batch = poll(fake, cursor)

    assert fake.since == "all"
    assert [e.id for e in batch.events] == ["a"]
    assert batch.cursor == {"last_id": "a"}


def test_nothing_new_keeps_the_cursor() -> None:
    cursor = {"last_id": "a"}

    batch = poll(FakeNtfy(message("a", 100)), cursor)

    assert batch.events == []
    assert batch.cursor == cursor


def test_expired_marker_replays_the_cache() -> None:
    # "a" left the cache: ntfy replays everything it still has. The hook runner drops the
    # messages it already handled by event id, so none is filtered here.
    fake = FakeNtfy(message("old", 90), message("b", 105))

    batch = poll(fake, {"last_id": "a"})

    assert [e.id for e in batch.events] == ["old", "b"]
    assert batch.cursor == {"last_id": "b"}


def test_late_cache_write_with_an_older_time_is_not_lost() -> None:
    # ntfy.sh batches cache writes: "b" was published before "c" but written after it
    def late_write(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, text=json.dumps(message("b", 104)) + "\n")

    batch = poll(late_write, {"last_id": "c"})

    assert [e.id for e in batch.events] == ["b"]


def test_marker_resent_by_ntfy_is_dropped() -> None:
    def resends_marker(request: httpx2.Request) -> httpx2.Response:
        lines = [message("a", 100), message("b", 100)]
        return httpx2.Response(200, text="\n".join(json.dumps(m) for m in lines))

    batch = poll(resends_marker, {"last_id": "a"})

    assert [e.id for e in batch.events] == ["b"]


def test_only_message_events_count() -> None:
    fake = FakeNtfy(
        {"id": "o", "time": 100, "event": "open", "topic": TOPIC},
        {"id": "k", "time": 100, "event": "keepalive", "topic": TOPIC},
        message("a", 101),
    )

    batch = poll(fake, {"last_id": None})

    assert [e.id for e in batch.events] == ["a"]


def test_title_is_empty_when_not_set() -> None:
    batch = poll(FakeNtfy(message("a", 100)), {"last_id": None})

    assert batch.events[0].output["title"] == ""


def test_outputs_match_the_declared_ones() -> None:
    batch = poll(FakeNtfy(message("a", 100)), {"last_id": None})

    assert set(batch.events[0].output) == {output.key for output in MessageReceived().outputs}


@pytest.mark.parametrize(
    "params",
    [
        {},
        {"topic": ""},
        {"topic": "has space"},
        {"topic": "a/b"},
        {"topic": "x" * 65},
        {"topic": TOPIC, "url": "https://evil.example"},
    ],
)
def test_invalid_params_are_rejected(params: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        MessageReceived().validate_params(params)


@pytest.mark.parametrize(
    ("response", "reason"),
    [
        (httpx2.Response(429, json={"http": 429, "error": "limit reached"}), "429 limit reached"),
        (httpx2.Response(502, text="<html>Bad gateway</html>"), "502 Bad Gateway"),
    ],
)
def test_refused_check_fails_with_a_readable_error(response: httpx2.Response, reason: str) -> None:
    with pytest.raises(NtfyError, match=f"ntfy refused the check: {reason}") as error:
        poll(lambda request: response, {"last_id": "a"})

    assert TOPIC not in str(error.value)


@pytest.mark.parametrize(
    "body",
    ["not json\n", json.dumps(["a", "list"]) + "\n", json.dumps({"event": "message"}) + "\n"],
    ids=["not json", "not an object", "missing id and time"],
)
def test_unexpected_response_fails(body: str) -> None:
    with pytest.raises(NtfyError, match="unexpected response"):
        poll(lambda request: httpx2.Response(200, text=body), None)


def test_unreachable_server_fails_without_leaking_the_topic() -> None:
    def unreachable(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectTimeout(f"timed out calling {request.url}", request=request)

    with pytest.raises(NtfyError, match="ntfy unreachable: ConnectTimeout") as error:
        poll(unreachable, {"last_id": "a"})

    assert TOPIC not in str(error.value)
    assert error.value.__cause__ is None


def test_server_url_comes_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NTFY_URL", "https://ntfy.internal")

    action = create_registry().actions["ntfy.message_received"]

    assert isinstance(action, MessageReceived)
    assert action.base_url == "https://ntfy.internal"


def test_action_appears_in_about() -> None:
    with TestClient(app) as client:
        response = client.get("/about.json")

    about = About.model_validate(response.json())
    service = next(service for service in about.services if service.id == "ntfy")
    (action,) = service.actions
    assert action.id == "ntfy.message_received"
    assert action.params["required"] == ["topic"]
    assert set(action.params["properties"]) == {"topic"}
    assert [output.key for output in action.outputs] == ["message", "title", "id", "time"]
