"""The YouTube service: its OAuth2 hooks, "New liked video" and "Add to playlist", against a
fake YouTube."""

import asyncio
import json
from datetime import UTC, datetime, timedelta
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
from area_server.services import youtube
from area_server.services.youtube import AddToPlaylist, NewLikedVideo, YouTubeError

API = "https://youtube.example"
TOKEN = "ya29.secret"
NOW = datetime(2026, 12, 15, 20, 0, tzinfo=UTC)


def like(video_id: str, liked_at: str, **snippet: Any) -> dict[str, Any]:
    """A `playlistItems` item of the likes playlist. `liked_at` is a time on NOW's day."""
    return {
        "snippet": {
            "publishedAt": f"2026-12-15T{liked_at}Z",
            "title": f"Video {video_id}",
            "videoOwnerChannelTitle": "Some channel",
            "resourceId": {"kind": "youtube#video", "videoId": video_id},
        }
        | snippet
    }


def video(
    video_id: str, duration: str = "PT10M", width: int = 200, height: int = 113
) -> dict[str, Any]:
    """A `videos` item with the parts the action asks for. Landscape and long by default."""
    return {
        "id": video_id,
        "contentDetails": {"duration": duration},
        "player": {"embedWidth": str(width), "embedHeight": str(height)},
    }


class FakeYouTube:
    """Lists `likes` (newest first) `page_size` at a time with page tokens, and answers
    `videos.list` from `videos`, by id."""

    def __init__(
        self, likes: list[dict[str, Any]], videos: list[dict[str, Any]] | None = None
    ) -> None:
        self.likes = likes
        self.videos = {item["id"]: item for item in videos or []}
        self.page_size = 50
        self.requests: list[httpx2.Request] = []
        self.response: httpx2.Response | None = None

    def __call__(self, request: httpx2.Request) -> httpx2.Response:
        self.requests.append(request)
        if self.response is not None:
            return self.response
        if request.url.path == "/videos":
            ids = request.url.params["id"].split(",")
            return httpx2.Response(
                200, json={"items": [self.videos[i] for i in ids if i in self.videos]}
            )
        start = int(request.url.params.get("pageToken", "0"))
        body: dict[str, Any] = {"items": self.likes[start : start + self.page_size]}
        if start + self.page_size < len(self.likes):
            body["nextPageToken"] = str(start + self.page_size)
        return httpx2.Response(200, json=body)

    def paths(self) -> list[str]:
        return [request.url.path for request in self.requests]


def poll(
    fake: FakeYouTube,
    cursor: dict[str, Any] | None,
    now: datetime = NOW,
    token: str | None = TOKEN,
) -> EventBatch:
    node = NewLikedVideo(timedelta(minutes=5), API, httpx2.MockTransport(fake), lambda: now)
    params = node.validate_params({})
    return asyncio.run(node.poll(params, NodeContext(access_token=token), cursor))


def cursor(liked_at: str | None, *ids: str, next_poll_at: datetime = NOW) -> dict[str, Any]:
    return {
        "liked_at": f"2026-12-15T{liked_at}Z" if liked_at else None,
        "ids": list(ids),
        "next_poll_at": next_poll_at.isoformat(),
    }


def ids(batch: EventBatch) -> list[str]:
    return [event.output["video_id"] for event in batch.events]


NEXT = (NOW + timedelta(minutes=5)).isoformat()


def test_baseline_fires_nothing_and_remembers_the_newest_like() -> None:
    fake = FakeYouTube([like(f"v{n}", f"10:{n:02}:00") for n in range(59, -1, -1)])
    fake.page_size = 10

    batch = poll(fake, None)

    assert batch.events == []
    assert batch.cursor == cursor("10:59:00", "v59", next_poll_at=NOW + timedelta(minutes=5))
    # Newest first: the first page is enough, however many likes there are
    assert fake.paths() == ["/playlistItems"]


def test_baseline_without_any_like() -> None:
    assert poll(FakeYouTube([]), None).cursor == {"liked_at": None, "ids": [], "next_poll_at": NEXT}


def test_new_likes_fire_oldest_first() -> None:
    fake = FakeYouTube(
        [like("c", "12:00:03"), like("b", "12:00:02"), like("a", "12:00:01")],
        [video("b"), video("c")],
    )

    batch = poll(fake, cursor("12:00:01", "a"))

    assert ids(batch) == ["b", "c"]
    assert batch.cursor == {"liked_at": "2026-12-15T12:00:03Z", "ids": ["c"], "next_poll_at": NEXT}
    assert fake.paths() == ["/playlistItems", "/videos"]
    assert fake.requests[1].url.params["id"] == "c,b"


def test_nothing_new_costs_one_call() -> None:
    fake = FakeYouTube([like("a", "12:00:01")])

    batch = poll(fake, cursor("12:00:01", "a"))

    assert batch.events == []
    assert batch.cursor == {"liked_at": "2026-12-15T12:00:01Z", "ids": ["a"], "next_poll_at": NEXT}
    assert fake.paths() == ["/playlistItems"]


def test_likes_in_the_same_second_as_the_cursor_are_not_lost() -> None:
    fake = FakeYouTube(
        [like("c", "12:00:01"), like("b", "12:00:01"), like("a", "12:00:01")],
        [video("c")],
    )

    batch = poll(fake, cursor("12:00:01", "a", "b"))

    assert ids(batch) == ["c"]
    assert batch.cursor["ids"] == ["a", "b", "c"]


def test_first_likes_after_an_empty_baseline_all_fire() -> None:
    fake = FakeYouTube([like("b", "12:00:02"), like("a", "12:00:01")], [video("a"), video("b")])

    assert ids(poll(fake, cursor(None))) == ["a", "b"]


def test_more_new_likes_than_a_page_holds_are_all_found() -> None:
    fake = FakeYouTube([like(f"v{n}", f"12:00:{n:02}") for n in range(8, 0, -1)])
    fake.page_size = 2

    batch = poll(fake, cursor("12:00:03", "v3"))

    assert ids(batch) == ["v4", "v5", "v6", "v7", "v8"]
    # Pages [8, 7], [6, 5], [4, 3]: stops at the first page holding an old like
    assert fake.paths() == ["/playlistItems"] * 3 + ["/videos"]


def test_liking_a_video_again_fires_again() -> None:
    fake = FakeYouTube([like("a", "12:05:00"), like("b", "12:00:02")], [video("a")])

    batch = poll(fake, cursor("12:00:02", "b"))

    (event,) = batch.events
    assert event.id == "a@2026-12-15T12:05:00Z"


def test_checks_are_skipped_until_the_interval_has_passed() -> None:
    fake = FakeYouTube([like("b", "12:00:02")])
    waiting = cursor("12:00:01", "a", next_poll_at=NOW + timedelta(seconds=1))

    batch = poll(fake, waiting)

    assert batch.events == []
    assert batch.cursor == waiting
    assert fake.requests == []


@pytest.mark.parametrize(
    ("duration", "width", "height", "is_short"),
    [
        ("PT39S", 200, 356, True),  # vertical
        ("PT3M", 200, 200, True),  # square, exactly 3 minutes
        ("PT2M", 200, 113, False),  # short but landscape
        ("PT3M1S", 200, 356, False),  # vertical but too long
        ("PT55M50S", 200, 113, False),
    ],
)
def test_shorts_are_short_and_not_landscape(
    duration: str, width: int, height: int, is_short: bool
) -> None:
    fake = FakeYouTube([like("b", "12:00:02")], [video("b", duration, width, height)])

    (event,) = poll(fake, cursor("12:00:01", "a")).events

    assert event.output["is_short"] is is_short


def test_event_carries_the_declared_outputs() -> None:
    fake = FakeYouTube(
        [like("b", "12:00:02", title="Heap", videoOwnerChannelTitle="Low Level")],
        [video("b", "PT1H2M3S")],
    )

    (event,) = poll(fake, cursor("12:00:01", "a")).events

    assert event.output == {
        "video_id": "b",
        "title": "Heap",
        "url": "https://www.youtube.com/watch?v=b",
        "channel": "Low Level",
        "liked_at": "2026-12-15T12:00:02Z",
        "duration_seconds": 3723,
        "is_short": False,
    }
    assert set(event.output) == {output.key for output in NewLikedVideo().outputs}


def test_videos_without_details_still_fire() -> None:
    gone = like("b", "12:00:02", title="Deleted video")
    del gone["snippet"]["videoOwnerChannelTitle"]
    fake = FakeYouTube([gone])

    (event,) = poll(fake, cursor("12:00:01", "a")).events

    assert event.output["channel"] == ""
    assert event.output["duration_seconds"] == 0
    assert event.output["is_short"] is False


def test_request_reads_the_likes_playlist_with_the_token() -> None:
    fake = FakeYouTube([])

    poll(fake, None)

    request = fake.requests[0]
    assert dict(request.url.params) == {"part": "snippet", "playlistId": "LL", "maxResults": "50"}
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"


def test_refused_request_names_the_reason_without_the_token() -> None:
    fake = FakeYouTube([])
    error = {"error": {"code": 403, "errors": [{"reason": "quotaExceeded"}]}}
    fake.response = httpx2.Response(403, json=error)

    with pytest.raises(YouTubeError, match="403 quotaExceeded") as caught:
        poll(fake, None)

    assert TOKEN not in str(caught.value)


def test_unreachable_youtube_is_a_youtube_error() -> None:
    def down(request: httpx2.Request) -> httpx2.Response:
        raise httpx2.ConnectError(f"failed {request.headers['Authorization']}", request=request)

    node = NewLikedVideo(base_url=API, transport=httpx2.MockTransport(down))

    with pytest.raises(YouTubeError, match="unreachable") as caught:
        asyncio.run(node.poll(node.validate_params({}), NodeContext(access_token=TOKEN), None))

    assert TOKEN not in str(caught.value)


def test_polling_without_a_token_is_refused() -> None:
    fake = FakeYouTube([])

    with pytest.raises(YouTubeError, match="not connected"):
        poll(fake, None, token=None)

    assert fake.requests == []


def add(fake: Any, params: dict[str, Any], token: str | None = TOKEN) -> dict[str, Any]:
    node = AddToPlaylist(API, httpx2.MockTransport(fake))
    return asyncio.run(node.execute(node.validate_params(params), NodeContext(access_token=token)))


def test_adding_posts_the_video_to_the_playlist() -> None:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(200, json={"id": "item1", "snippet": {"position": 7}})

    output = add(handler, {"playlist_id": "PLshared", "video_id": "b"})

    assert output == {"item_id": "item1", "position": 7}
    assert set(output) == {o.key for o in AddToPlaylist().outputs}
    (request,) = requests
    assert request.method == "POST"
    assert request.url.path == "/playlistItems"
    assert dict(request.url.params) == {"part": "snippet"}
    assert request.headers["Authorization"] == f"Bearer {TOKEN}"
    assert json.loads(request.content) == {
        "snippet": {
            "playlistId": "PLshared",
            "resourceId": {"kind": "youtube#video", "videoId": "b"},
        }
    }


def test_refused_add_names_the_reason() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        error = {"error": {"code": 404, "errors": [{"reason": "playlistNotFound"}]}}
        return httpx2.Response(404, json=error)

    with pytest.raises(YouTubeError, match="404 playlistNotFound"):
        add(handler, {"playlist_id": "PLgone", "video_id": "b"})


def test_adding_without_a_token_is_refused() -> None:
    with pytest.raises(YouTubeError, match="not connected"):
        add(FakeYouTube([]), {"playlist_id": "PLshared", "video_id": "b"}, token=None)


@pytest.mark.parametrize(
    "params",
    [
        {"playlist_id": "PL/../x", "video_id": "b"},
        {"playlist_id": "PLshared", "video_id": "b&list=x"},
        {"playlist_id": "", "video_id": "b"},
        {"playlist_id": "PLshared"},
    ],
)
def test_invalid_add_params(params: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        AddToPlaylist().validate_params(params)


def call(handler: Any, use: Any) -> Any:
    """Runs `use(http)` with a client whose requests go to `handler`."""

    async def main() -> Any:
        async with httpx2.AsyncClient(transport=httpx2.MockTransport(handler)) as http:
            return await use(http)

    return asyncio.run(main())


def test_account_is_the_channel_name() -> None:
    requests: list[httpx2.Request] = []

    def handler(request: httpx2.Request) -> httpx2.Response:
        requests.append(request)
        return httpx2.Response(200, json={"items": [{"snippet": {"title": "KeyWorId"}}]})

    assert call(handler, lambda http: youtube.fetch_channel(http, TOKEN)) == "KeyWorId"
    assert dict(requests[0].url.params) == {"part": "snippet", "mine": "true"}
    assert requests[0].headers["Authorization"] == f"Bearer {TOKEN}"


def test_account_without_a_channel_has_no_name() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(200, json={"items": []})

    assert call(handler, lambda http: youtube.fetch_channel(http, TOKEN)) is None


def test_refused_channel_is_a_provider_error() -> None:
    def handler(request: httpx2.Request) -> httpx2.Response:
        return httpx2.Response(401, json={})

    with pytest.raises(ProviderError):
        call(handler, lambda http: youtube.fetch_channel(http, TOKEN))


def test_youtube_is_registered_as_an_oauth2_service() -> None:
    registry = create_registry()

    service = registry.services["youtube"]
    assert service.auth == "oauth2"
    assert service.oauth is youtube.OAUTH
    assert isinstance(registry.actions["youtube.new_liked_video"], NewLikedVideo)
    assert isinstance(registry.reactions["youtube.add_to_playlist"], AddToPlaylist)


def test_min_interval_comes_from_the_environment(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("YOUTUBE_MIN_POLL_SECONDS", "30")

    action = create_registry().actions["youtube.new_liked_video"]

    assert isinstance(action, NewLikedVideo)
    assert action.min_interval == timedelta(seconds=30)


def test_authorize_url_asks_for_a_refresh_token() -> None:
    url = authorize_url(youtube.OAUTH, ClientCredentials("app", "secret"), "https://cb", "s", "c")

    params = httpx2.URL(url).params
    assert url.startswith("https://accounts.google.com/o/oauth2/v2/auth?")
    assert params["scope"] == "https://www.googleapis.com/auth/youtube"
    assert params["access_type"] == "offline"
    assert params["prompt"] == "consent"
    # The generic parameters still win: a service can't replace the state or PKCE
    assert params["state"] == "s"
    assert params["code_challenge"] == "c"


def test_nodes_appear_in_about() -> None:
    with TestClient(app) as client:
        response = client.get("/about.json")
        registry: NodeRegistry = app.state.node_registry

    about = About.model_validate(response.json())
    service = next(service for service in about.services if service.id == "youtube")
    assert service.auth == "oauth2"
    (action,) = service.actions
    assert action == registry.actions["youtube.new_liked_video"].to_catalogue()
    (reaction,) = service.reactions
    assert reaction == registry.reactions["youtube.add_to_playlist"].to_catalogue()
    assert reaction.params["required"] == ["playlist_id", "video_id"]
