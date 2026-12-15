"""YouTube (https://developers.google.com/youtube/v3), connected through a Google OAuth client.

Scope: `youtube`, the narrowest one that can add to a playlist. It also lets the token
manage the whole account. The reasons and the quota are in docs/SERVICES.md.
"""

from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx2
from pydantic import BaseModel, ConfigDict, Field, TypeAdapter, ValidationError

from area_server.catalogue.nodes import (
    ActionDefinition,
    Event,
    EventBatch,
    NodeContext,
    ReactionDefinition,
)
from area_server.catalogue.schemas import OutputKey
from area_server.connections.oauth2 import OAuth2Config, ProviderError, rfc7009

API_URL = "https://www.googleapis.com/youtube/v3"
SCOPE = "https://www.googleapis.com/auth/youtube"
PAGE_SIZE = 50  # The most YouTube returns per page, and per `videos.list` call
LIKES = "LL"  # The playlist of the user's liked videos, newest like first
SHORT_MAX = timedelta(minutes=3)
DEFAULT_MIN_INTERVAL = timedelta(minutes=5)
ID_PATTERN = r"^[A-Za-z0-9_-]{1,64}$"


class YouTubeError(RuntimeError):
    """A call that failed. The message is safe to show: it never contains the token."""


async def fetch_channel(http: httpx2.AsyncClient, access_token: str) -> str | None:
    """The name of the user's channel, shown as "connected as ..."."""
    try:
        response = await http.get(
            f"{API_URL}/channels",
            params={"part": "snippet", "mine": "true"},
            headers={"Authorization": f"Bearer {access_token}"},
        )
    except httpx2.HTTPError as exc:
        raise ProviderError(f"YouTube unreachable: {type(exc).__name__}") from None
    if response.is_error:
        raise ProviderError(f"YouTube refused /channels: {response.status_code}")
    body = _json(response)
    items = body.get("items") if isinstance(body, dict) else None
    if not items:
        return None  # A Google account without a channel
    title = items[0].get("snippet", {}).get("title")
    return title if isinstance(title, str) else None


OAUTH = OAuth2Config(
    authorize_url="https://accounts.google.com/o/oauth2/v2/auth",
    token_url="https://oauth2.googleapis.com/token",  # noqa: S106 - a URL, not a secret
    scopes=(SCOPE,),
    # Revoking the access token revokes its refresh token too
    revoke=rfc7009("https://oauth2.googleapis.com/revoke"),
    fetch_account=fetch_channel,
    authorize_params={"access_type": "offline", "prompt": "consent"},
)


class NewLikedVideoParams(BaseModel):
    model_config = ConfigDict(extra="forbid")


@dataclass(frozen=True)
class _Like:
    video_id: str
    liked_at: str
    """RFC 3339 in UTC, as YouTube sends it: comparing the strings compares the dates."""
    title: str
    channel: str


class NewLikedVideo(ActionDefinition[NewLikedVideoParams]):
    """Polls the liked videos playlist (`LL`). Its items are sorted newest like first, and
    their `publishedAt` is when the video was liked, not when it was published.

    The cursor is the date of the newest like seen, plus the ids liked in that same second.
    Unliking then liking a video again moves it back on top with a new date: it fires again.

    Quota: 1 unit per check, plus 1 when there are new likes (`videos.list`, for the
    duration and the player size). The project gets 10,000 units a day for every user, so
    the action checks at most once per `min_interval`, whatever the runner's interval is.
    """

    id = "youtube.new_liked_video"
    name = "New liked video"
    description = "When you like a video on YouTube."
    params_model = NewLikedVideoParams

    def __init__(
        self,
        min_interval: timedelta = DEFAULT_MIN_INTERVAL,
        base_url: str = API_URL,
        transport: httpx2.AsyncBaseTransport | None = None,
        clock: Callable[[], datetime] = lambda: datetime.now(UTC),
    ) -> None:
        """`transport` and `clock` let tests fake YouTube and time."""
        self.min_interval = min_interval
        self.base_url = base_url
        self.transport = transport
        self.clock = clock
        self.outputs = [
            OutputKey(key="video_id", type="string", description="Id of the video"),
            OutputKey(key="title", type="string", description="Title"),
            OutputKey(key="url", type="string", description="Link to the video"),
            OutputKey(key="channel", type="string", description="Channel that posted it"),
            OutputKey(key="liked_at", type="string", description="When you liked it (UTC)"),
            OutputKey(key="duration_seconds", type="number", description="Length in seconds"),
            OutputKey(
                key="is_short",
                type="boolean",
                description="At most 3 minutes long and vertical or square",
            ),
        ]

    async def poll(
        self, params: NewLikedVideoParams, context: NodeContext, cursor: Mapping[str, Any] | None
    ) -> EventBatch:
        if context.access_token is None:
            raise YouTubeError("YouTube is not connected")
        now = self.clock()
        if cursor is not None and datetime.fromisoformat(cursor["next_poll_at"]) > now:
            return EventBatch([], dict(cursor))
        next_poll_at = (now + self.min_interval).isoformat()

        async with _client(self.base_url, self.transport, context.access_token) as client:
            if cursor is None:
                # Newest first: the first page holds the newest like, older ones can't be new
                first, _ = await _likes_page(client, None)
                return EventBatch([], _cursor(first, None, None, next_poll_at))

            liked_at: str | None = cursor["liked_at"]
            seen = set(cursor["ids"])
            new = await _newer_than(client, liked_at, seen)
            details = await _details(client, [like.video_id for like in new])

        events = [
            Event(id=f"{like.video_id}@{like.liked_at}", output=_output(like, details))
            for like in reversed(new)
        ]
        return EventBatch(events, _cursor(new, liked_at, seen, next_poll_at))


def _cursor(
    newest_first: list[_Like], liked_at: str | None, seen: set[str] | None, next_poll_at: str
) -> dict[str, Any]:
    """The newest like date and the ids liked in that second. Keeps the old ones when nothing
    is newer, and adds to them when new likes share the old second."""
    if not newest_first:
        return {"liked_at": liked_at, "ids": sorted(seen or ()), "next_poll_at": next_poll_at}
    newest = newest_first[0].liked_at
    ids = {like.video_id for like in newest_first if like.liked_at == newest}
    if newest == liked_at and seen:
        ids |= seen
    return {"liked_at": newest, "ids": sorted(ids), "next_poll_at": next_poll_at}


async def _newer_than(
    client: httpx2.AsyncClient, liked_at: str | None, seen: set[str]
) -> list[_Like]:
    """Every like after the cursor, newest first, across as many pages as needed."""
    new: list[_Like] = []
    page_token: str | None = None
    while True:
        page, page_token = await _likes_page(client, page_token)
        for like in page:
            if liked_at is not None and (
                like.liked_at < liked_at or (like.liked_at == liked_at and like.video_id in seen)
            ):
                return new
            new.append(like)
        if page_token is None:
            return new


async def _likes_page(
    client: httpx2.AsyncClient, page_token: str | None
) -> tuple[list[_Like], str | None]:
    """One page of liked videos, newest like first, and the next page's token."""
    params = {"part": "snippet", "playlistId": LIKES, "maxResults": PAGE_SIZE}
    if page_token is not None:
        params["pageToken"] = page_token
    body = await _get(client, "/playlistItems", params)
    try:
        likes = [
            _Like(
                video_id=item["snippet"]["resourceId"]["videoId"],
                liked_at=item["snippet"]["publishedAt"],
                title=item["snippet"]["title"],
                # Missing on videos deleted or made private since
                channel=item["snippet"].get("videoOwnerChannelTitle", ""),
            )
            for item in body.get("items", [])
        ]
    except KeyError, TypeError:
        raise YouTubeError("YouTube sent an unexpected response") from None
    next_token = body.get("nextPageToken")
    return likes, next_token if isinstance(next_token, str) else None


@dataclass(frozen=True)
class _Details:
    duration: timedelta
    width: int
    height: int

    @property
    def is_short(self) -> bool:
        """The API has no "is a Short" flag. A Short is at most 3 minutes and not landscape."""
        return self.duration <= SHORT_MAX and self.height >= self.width


_DURATION = TypeAdapter(timedelta)


async def _details(client: httpx2.AsyncClient, video_ids: list[str]) -> dict[str, _Details]:
    """Duration and player size of each video, by id. Deleted or private videos are absent.
    The player is asked for at a fixed width: its height then follows the video's ratio."""
    details: dict[str, _Details] = {}
    for start in range(0, len(video_ids), PAGE_SIZE):
        chunk = video_ids[start : start + PAGE_SIZE]
        params = {"part": "contentDetails,player", "id": ",".join(chunk), "maxWidth": 200}
        body = await _get(client, "/videos", params)
        for item in body.get("items", []):
            try:
                details[item["id"]] = _Details(
                    # ISO 8601, like "PT2M30S": pydantic reads it as a timedelta
                    duration=_DURATION.validate_python(item["contentDetails"]["duration"]),
                    width=int(item["player"]["embedWidth"]),
                    height=int(item["player"]["embedHeight"]),
                )
            except KeyError, TypeError, ValueError, ValidationError:
                continue  # Live streams have no duration: treated like a missing video
    return details


def _output(like: _Like, details: dict[str, _Details]) -> dict[str, Any]:
    found = details.get(like.video_id)
    return {
        "video_id": like.video_id,
        "title": like.title,
        "url": f"https://www.youtube.com/watch?v={like.video_id}",
        "channel": like.channel,
        "liked_at": like.liked_at,
        # Unknown (deleted, private, live): reported as a long video rather than dropped
        "duration_seconds": int(found.duration.total_seconds()) if found else 0,
        "is_short": found.is_short if found else False,
    }


class AddToPlaylistParams(BaseModel):
    model_config = ConfigDict(extra="forbid")

    playlist_id: str = Field(
        pattern=ID_PATTERN,
        description=(
            "Playlist to add to, one you own or collaborate on: the part after `list=` in its link."
        ),
    )
    video_id: str = Field(
        pattern=ID_PATTERN,
        description="Video to add, like {{ trigger.video_id }}.",
    )


class AddToPlaylist(ReactionDefinition[AddToPlaylistParams]):
    """Adds at the end of the playlist. Doesn't check whether the video is already in it:
    that would cost a call per run, for a case only two workflows on one playlist create.

    Quota: 50 units per video added."""

    id = "youtube.add_to_playlist"
    name = "Add to playlist"
    description = "Add a video to one of your YouTube playlists."
    params_model = AddToPlaylistParams

    def __init__(
        self, base_url: str = API_URL, transport: httpx2.AsyncBaseTransport | None = None
    ) -> None:
        """`transport` lets tests fake YouTube."""
        self.base_url = base_url
        self.transport = transport
        self.outputs = [
            OutputKey(key="item_id", type="string", description="Id of the new playlist item"),
            OutputKey(key="position", type="number", description="Its position in the playlist"),
        ]

    async def execute(self, params: AddToPlaylistParams, context: NodeContext) -> dict[str, Any]:
        if context.access_token is None:
            raise YouTubeError("YouTube is not connected")
        body = {
            "snippet": {
                "playlistId": params.playlist_id,
                "resourceId": {"kind": "youtube#video", "videoId": params.video_id},
            }
        }
        async with _client(self.base_url, self.transport, context.access_token) as client:
            try:
                response = await client.post(
                    "/playlistItems", params={"part": "snippet"}, json=body
                )
            except httpx2.HTTPError as exc:
                raise YouTubeError(f"YouTube unreachable: {type(exc).__name__}") from None
        if response.is_error:
            raise YouTubeError(f"YouTube refused to add the video: {_reason(response)}")
        item = _json(response)
        try:
            return {"item_id": item["id"], "position": item["snippet"]["position"]}
        except KeyError, TypeError:
            raise YouTubeError("YouTube sent an unexpected response") from None


def _client(
    base_url: str, transport: httpx2.AsyncBaseTransport | None, access_token: str
) -> httpx2.AsyncClient:
    return httpx2.AsyncClient(
        base_url=base_url,
        transport=transport,
        timeout=10,
        headers={"Authorization": f"Bearer {access_token}"},
    )


async def _get(client: httpx2.AsyncClient, url: str, params: dict[str, Any]) -> dict[str, Any]:
    try:
        response = await client.get(url, params=params)
    except httpx2.HTTPError as exc:
        raise YouTubeError(f"YouTube unreachable: {type(exc).__name__}") from None
    if response.is_error:
        raise YouTubeError(f"YouTube refused the request: {_reason(response)}")
    body = _json(response)
    if not isinstance(body, dict):
        raise YouTubeError("YouTube sent an unexpected response")
    return body


def _json(response: httpx2.Response) -> Any:
    """The decoded body, or `None` if it isn't JSON."""
    try:
        return response.json()
    except ValueError:
        return None


def _reason(response: httpx2.Response) -> str:
    """Google errors look like `{"error": {"message": ..., "errors": [{"reason": ...}]}}`.
    The reason (`quotaExceeded`, `playlistNotFound`...) says more than the message."""
    body = _json(response)
    error = body.get("error") if isinstance(body, dict) else None
    if isinstance(error, dict):
        errors = error.get("errors")
        reason = errors[0].get("reason") if isinstance(errors, list) and errors else None
        if isinstance(reason, str) and reason:
            return f"{response.status_code} {reason}"
    return f"{response.status_code} {response.reason_phrase}"
