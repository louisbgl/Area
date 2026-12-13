import asyncio
import json
from collections.abc import Callable
from typing import Any

import httpx2
import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError

from area_server.catalogue.nodes import NodeContext
from area_server.catalogue.registry import NodeRegistry, create_registry
from area_server.catalogue.schemas import About
from area_server.main import app
from area_server.services.ntfy import NtfyError, SendNotification
from area_server.workflows.substitution import substitute_params

TOPIC = "area-secret-topic"


class FakeNtfy:
    """Records what the node sends and answers like ntfy, or with the given response."""

    def __init__(self, response: httpx2.Response | None = None) -> None:
        self.requests: list[httpx2.Request] = []
        self.response = response

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        if self.response is not None:
            return self.response
        body = json.loads(request.content)
        return httpx2.Response(200, json={"id": "aBc123", "time": 1765630000, **body})

    @property
    def body(self) -> Any:
        return json.loads(self.requests[-1].content)


def send(handler: Callable[[httpx2.Request], httpx2.Response], params: dict[str, Any]) -> Any:
    node = SendNotification("https://ntfy.example", httpx2.MockTransport(handler))
    return asyncio.run(node.execute(node.validate_params(params), NodeContext()))


def test_sends_the_notification_to_the_configured_server() -> None:
    fake = FakeNtfy()

    result = send(fake, {"topic": TOPIC, "message": "Hello", "title": "Nouvelle issue 🎉"})

    request = fake.requests[0]
    assert request.method == "POST"
    assert str(request.url) == "https://ntfy.example"
    assert fake.body == {"topic": TOPIC, "message": "Hello", "title": "Nouvelle issue 🎉"}
    assert result == {"id": "aBc123", "time": 1765630000}


def test_title_is_optional() -> None:
    fake = FakeNtfy()

    send(fake, {"topic": TOPIC, "message": "Hello"})

    assert fake.body == {"topic": TOPIC, "message": "Hello"}


@pytest.mark.parametrize(
    ("priority", "level"), [("min", 1), ("low", 2), ("default", 3), ("high", 4), ("max", 5)]
)
def test_priority_is_sent_as_ntfy_level(priority: str, level: int) -> None:
    fake = FakeNtfy()

    send(fake, {"topic": TOPIC, "message": "Hello", "priority": priority})

    assert fake.body["priority"] == level


def test_outputs_match_the_declared_ones() -> None:
    result = send(FakeNtfy(), {"topic": TOPIC, "message": "Hello"})

    assert set(result) == {output.key for output in SendNotification().outputs}


def test_key_paths_in_the_message_are_filled_in() -> None:
    fake = FakeNtfy()
    params = substitute_params(
        {"topic": TOPIC, "message": "New issue: {{ trigger.title }} (#{{ trigger.number }})"},
        {"trigger": {"title": "Login is broken", "number": 42}},
    )

    send(fake, dict(params))

    assert fake.body["message"] == "New issue: Login is broken (#42)"


@pytest.mark.parametrize(
    "params",
    [
        {"message": "Hello"},
        {"topic": TOPIC},
        {"topic": "", "message": "Hello"},
        {"topic": "has space", "message": "Hello"},
        {"topic": "a/b", "message": "Hello"},
        {"topic": "x" * 65, "message": "Hello"},
        {"topic": TOPIC, "message": ""},
        {"topic": TOPIC, "message": "Hello", "title": ""},
        {"topic": TOPIC, "message": "Hello", "priority": "urgent"},
        {"topic": TOPIC, "message": "Hello", "priority": 5},
        {"topic": TOPIC, "message": "Hello", "url": "https://evil.example"},
    ],
)
def test_invalid_params_are_rejected(params: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        SendNotification().validate_params(params)


@pytest.mark.parametrize(
    ("response", "reason"),
    [
        (httpx2.Response(429, json={"http": 429, "error": "limit reached"}), "429 limit reached"),
        (httpx2.Response(502, text="<html>Bad gateway</html>"), "502 Bad Gateway"),
    ],
)
def test_refused_send_fails_with_a_readable_error(response: httpx2.Response, reason: str) -> None:
    with pytest.raises(NtfyError, match=f"ntfy refused the notification: {reason}") as error:
        send(FakeNtfy(response), {"topic": TOPIC, "message": "Hello"})

    assert TOPIC not in str(error.value)


@pytest.mark.parametrize(
    "response",
    [
        httpx2.Response(200, text="ok"),
        httpx2.Response(200, json=["not", "a", "dict"]),
        httpx2.Response(200, json={"id": "aBc123"}),
    ],
    ids=["not json", "not a dict", "missing time"],
)
def test_unexpected_success_response_fails(response: httpx2.Response) -> None:
    with pytest.raises(NtfyError, match="unexpected response"):
        send(FakeNtfy(response), {"topic": TOPIC, "message": "Hello"})


def test_unreachable_server_fails_without_leaking_the_topic() -> None:
    def unreachable(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectTimeout(f"timed out calling {request.url}/{TOPIC}", request=request)

    with pytest.raises(NtfyError, match="ntfy unreachable: ConnectTimeout") as error:
        send(unreachable, {"topic": TOPIC, "message": "Hello"})

    assert TOPIC not in str(error.value)
    assert error.value.__cause__ is None


def test_server_url_comes_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("NTFY_URL", "https://ntfy.internal")

    reaction = create_registry().reactions["ntfy.send"]

    assert isinstance(reaction, SendNotification)
    assert reaction.base_url == "https://ntfy.internal"


def test_reaction_appears_in_about() -> None:
    with TestClient(app) as client:
        response = client.get("/about.json")
        registry: NodeRegistry = app.state.node_registry

    about = About.model_validate(response.json())
    service = next(service for service in about.services if service.id == "ntfy")
    assert registry.services["ntfy"].auth == "none"
    assert service.actions == []
    (reaction,) = service.reactions
    assert reaction.id == "ntfy.send"
    assert reaction.params["required"] == ["topic", "message"]
    assert set(reaction.params["properties"]) == {"topic", "message", "title", "priority"}
    assert [output.key for output in reaction.outputs] == ["id", "time"]
