"""Owner-bound YouTube Data API operations; transport owns all credentials.

Each method performs exactly one HTTP request. Callers must preflight quota,
and playlist writes must only be called by the guarded application service.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any, Protocol

from ..domain.durations import parse_iso8601_duration
from ..domain.errors import DomainError, ProviderFailureKind
from .contracts import (
    ProviderAccess,
    ProviderFailure,
    ProviderOperation,
    ProviderRequest,
    ProviderResponse,
    YouTubeProvider,
)
from .playlist import (
    CreatedPlaylist,
    CreatedPlaylistItem,
    CreatePlaylistCommand,
    InsertPlaylistItemCommand,
)

_ID = re.compile(r"[A-Za-z0-9_-]{1,128}\Z")


class AuthorizedHTTP(Protocol):
    """HTTP client already bound to a trusted owner; it never exposes credentials."""

    def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, str] | None = None,
        body: Mapping[str, object] | None = None,
    ) -> Mapping[str, Any]: ...


def _object(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _count(value: object) -> int | None:
    if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 19:
        return int(value)
    return None


def _duration(value: object) -> int | None:
    try:
        result = parse_iso8601_duration(value)
        return result if 0 < result <= 2**63 - 1 else None
    except DomainError:
        return None


def _result_id(response: Mapping[str, Any]) -> str:
    value = response.get("id")
    if not isinstance(value, str) or not _ID.fullmatch(value):
        # A malformed success may conceal a completed write: never retry it.
        raise ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE)
    return value


class AuthorizedYouTubeProvider:
    """Liked-video read and confirmed-write adapter, fixed to one trusted owner."""

    def __init__(self, http: AuthorizedHTTP, owner: str) -> None:
        if not _ID.fullmatch(owner):
            raise ValueError("invalid owner context")
        self._http = http
        self._owner = owner

    def execute_read(self, request: ProviderRequest) -> ProviderResponse:
        if (
            request.operation is not ProviderOperation.AUTHORIZED_LIBRARY
            or request.access is not ProviderAccess.AUTHORIZED
        ):
            raise ValueError("unsupported authorized operation")
        limit = request.parameters.get("limit")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 50:
            raise ValueError("invalid library limit")
        response = self._http.request(
            "GET",
            "/youtube/v3/videos",
            params={
                "part": "snippet,statistics,contentDetails",
                "myRating": "like",
                "maxResults": str(limit),
            },
        )
        items = response.get("items")
        if not isinstance(items, list) or len(items) > limit:
            raise ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE)
        records = []
        for item in items:
            record = _object(item)
            video_id = record.get("id")
            if not isinstance(video_id, str) or not re.fullmatch(r"[A-Za-z0-9_-]{11}", video_id):
                continue
            snippet = _object(record.get("snippet"))
            stats = _object(record.get("statistics"))
            content = _object(record.get("contentDetails"))
            records.append(
                {
                    "source": "liked_videos",
                    "video_id": video_id,
                    "title": snippet.get("title"),
                    "description": snippet.get("description"),
                    "channel_id": snippet.get("channelId"),
                    "channel_title": snippet.get("channelTitle"),
                    "category_id": snippet.get("categoryId"),
                    "published_at": snippet.get("publishedAt"),
                    "tags": snippet.get("tags"),
                    "playlist_added_at": None,
                    "duration_seconds": _duration(content.get("duration")),
                    "view_count": _count(stats.get("viewCount")),
                    "like_count": _count(stats.get("likeCount")),
                    "comment_count": _count(stats.get("commentCount")),
                }
            )
        return ProviderResponse(tuple(records), partial=bool(response.get("nextPageToken")))

    def create_playlist(self, command: CreatePlaylistCommand) -> CreatedPlaylist:
        self._check_owner(command.owner_context)
        response = self._http.request(
            "POST",
            "/youtube/v3/playlists",
            params={"part": "snippet,status"},
            body={
                "snippet": {"title": command.title},
                "status": {"privacyStatus": command.privacy},
            },
        )
        playlist_id = _result_id(response)
        return CreatedPlaylist(playlist_id, f"https://www.youtube.com/playlist?list={playlist_id}")

    def insert_playlist_item(self, command: InsertPlaylistItemCommand) -> CreatedPlaylistItem:
        self._check_owner(command.owner_context)
        response = self._http.request(
            "POST",
            "/youtube/v3/playlistItems",
            params={"part": "snippet"},
            body={
                "snippet": {
                    "playlistId": command.playlist_id,
                    "resourceId": {"kind": "youtube#video", "videoId": command.video_id},
                },
            },
        )
        return CreatedPlaylistItem(_result_id(response))

    def _check_owner(self, owner: str) -> None:
        if owner != self._owner:
            raise ProviderFailure(ProviderFailureKind.PERMISSION_DENIED)


class ReadProviderRouter:
    """Route library reads to the owner-bound adapter and public reads separately."""

    def __init__(self, library: AuthorizedYouTubeProvider, public: YouTubeProvider) -> None:
        self._library, self._public = library, public

    def execute_read(self, request: ProviderRequest) -> ProviderResponse:
        if request.operation is ProviderOperation.AUTHORIZED_LIBRARY:
            return self._library.execute_read(request)
        if request.access is not ProviderAccess.PUBLIC:
            raise ValueError("unsupported authorized operation")
        return self._public.execute_read(request)
