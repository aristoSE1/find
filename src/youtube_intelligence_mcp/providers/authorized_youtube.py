"""Owner-bound YouTube Data API operations; transport owns all credentials.

Each method performs exactly one HTTP request. Callers must preflight quota,
and playlist writes must only be called by the guarded application service.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from typing import Any

from ..credentials.contracts import (
    AmbiguousWriteFailure,
    AuthorizedFailureKind,
    AuthorizedRequest,
    AuthorizedRequestFailure,
)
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
AUTHORIZED_VIDEO_METADATA_QUOTA_COST = 1


def library_read_plan(
    max_playlists: int, *, sample_limit: int = 25, hydrate_library: bool = False
) -> tuple[ProviderOperation, ...]:
    """Return a conservative one-page-per-source plan for preflight before reads.

    The caller may read fewer playlist pages, but must not exceed the reserved
    count; retry allowance is added by PreflightedReadExecutor.preflight.
    """
    if isinstance(max_playlists, bool) or not isinstance(max_playlists, int):
        raise ValueError("max_playlists must be an integer")
    if not 0 <= max_playlists <= 10:
        raise ValueError("max_playlists must be between 0 and 10")
    if (
        isinstance(sample_limit, bool)
        or not isinstance(sample_limit, int)
        or not 1 <= sample_limit <= 50
    ):
        raise ValueError("sample_limit must be between 1 and 50")
    if not isinstance(hydrate_library, bool):
        raise ValueError("hydrate_library must be a boolean")
    batches = (sample_limit * (1 + max_playlists) + 49) // 50 if hydrate_library else 0
    return (
        ProviderOperation.AUTHORIZED_LIBRARY,
        ProviderOperation.AUTHORIZED_SUBSCRIPTIONS,
        ProviderOperation.AUTHORIZED_PLAYLISTS,
        *((ProviderOperation.AUTHORIZED_PLAYLIST_ITEMS,) * max_playlists),
        *((ProviderOperation.AUTHORIZED_VIDEO_METADATA,) * batches),
    )


def _object(value: object) -> Mapping[str, Any]:
    return value if isinstance(value, Mapping) else {}


def _count(value: object) -> int | None:
    if isinstance(value, str) and value.isascii() and value.isdigit() and len(value) <= 19:
        return int(value)
    return None


def _duration(value: object) -> int | None:
    try:
        result = parse_iso8601_duration(value)
        return result if 0 <= result <= 2**63 - 1 else None
    except DomainError:
        return None


def _result_id(response: Mapping[str, Any]) -> str:
    value = response.get("id")
    if not isinstance(value, str) or not _ID.fullmatch(value):
        # A malformed success may conceal a completed write: never retry it.
        raise AmbiguousWriteFailure() from None
    return value


class AuthorizedYouTubeProvider:
    """Liked-video read and confirmed-write adapter, fixed to one trusted owner."""

    def __init__(self, http: AuthorizedRequest, owner: str) -> None:
        if not _ID.fullmatch(owner):
            raise ValueError("invalid owner context")
        self._http = http
        self._owner = owner

    def execute_read(self, request: ProviderRequest) -> ProviderResponse:
        operations = {
            ProviderOperation.AUTHORIZED_LIBRARY,
            ProviderOperation.AUTHORIZED_SUBSCRIPTIONS,
            ProviderOperation.AUTHORIZED_PLAYLISTS,
            ProviderOperation.AUTHORIZED_PLAYLIST_ITEMS,
            ProviderOperation.AUTHORIZED_VIDEO_METADATA,
        }
        if request.operation not in operations or request.access is not ProviderAccess.AUTHORIZED:
            raise ValueError("unsupported authorized operation")
        if request.operation is ProviderOperation.AUTHORIZED_VIDEO_METADATA:
            return self._read_video_metadata(request)
        limit = request.parameters.get("limit")
        if isinstance(limit, bool) or not isinstance(limit, int) or not 1 <= limit <= 50:
            raise ValueError("invalid library limit")
        if request.operation is not ProviderOperation.AUTHORIZED_LIBRARY:
            return self._read_source(request, limit)
        response = self._request(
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

    def _read_video_metadata(self, request: ProviderRequest) -> ProviderResponse:
        ids = request.parameters.get("video_ids")
        if (
            not isinstance(ids, (list, tuple))
            or not 1 <= len(ids) <= 50
            or any(
                not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{11}", value)
                for value in ids
            )
            or len(set(ids)) != len(ids)
        ):
            raise ValueError("video_ids must contain 1 to 50 unique canonical IDs")
        response = self._request(
            "GET",
            "/youtube/v3/videos",
            params={
                "part": "snippet,contentDetails,status",
                "id": ",".join(ids),
            },
        )
        items = response.get("items")
        if not isinstance(items, list) or len(items) > len(ids):
            raise ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE)
        requested = set(ids)
        seen: set[str] = set()
        records = []
        for item in items:
            record = _object(item)
            video_id = record.get("id")
            if not isinstance(video_id, str) or video_id not in requested or video_id in seen:
                raise ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE)
            seen.add(video_id)
            snippet = _object(record.get("snippet"))
            content = _object(record.get("contentDetails"))
            status = _object(record.get("status"))
            records.append(
                {
                    "video_id": video_id,
                    "title": snippet.get("title"),
                    "description": snippet.get("description"),
                    "tags": snippet.get("tags"),
                    "channel_id": snippet.get("channelId"),
                    "channel_title": snippet.get("channelTitle"),
                    "category_id": snippet.get("categoryId"),
                    "published_at": snippet.get("publishedAt"),
                    "duration_seconds": _duration(content.get("duration")),
                    "privacy_status": status.get("privacyStatus"),
                }
            )
        return ProviderResponse(tuple(records), partial=len(seen) != len(requested))

    def _read_source(self, request: ProviderRequest, limit: int) -> ProviderResponse:
        params = {"part": "snippet", "maxResults": str(limit)}
        if request.operation is ProviderOperation.AUTHORIZED_SUBSCRIPTIONS:
            path = "/youtube/v3/subscriptions"
            params["mine"] = "true"
        elif request.operation is ProviderOperation.AUTHORIZED_PLAYLISTS:
            path = "/youtube/v3/playlists"
            params["mine"] = "true"
        else:
            path = "/youtube/v3/playlistItems"
            playlist_id = request.parameters.get("playlist_id")
            if not isinstance(playlist_id, str) or not _ID.fullmatch(playlist_id):
                raise ValueError("invalid playlist identifier")
            params["playlistId"] = playlist_id
        response = self._request("GET", path, params=params)
        items = response.get("items")
        if not isinstance(items, list) or len(items) > limit:
            raise ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE)
        records = []
        for item in items:
            record = _object(item)
            snippet = _object(record.get("snippet"))
            resource = _object(snippet.get("resourceId"))
            if request.operation is ProviderOperation.AUTHORIZED_SUBSCRIPTIONS:
                channel_id = resource.get("channelId")
                if not isinstance(channel_id, str) or not re.fullmatch(
                    r"UC[A-Za-z0-9_-]{22}", channel_id
                ):
                    continue
                records.append(
                    {
                        "source": "subscriptions",
                        "channel_id": channel_id,
                        "channel_title": snippet.get("title"),
                    }
                )
            elif request.operation is ProviderOperation.AUTHORIZED_PLAYLISTS:
                playlist_id = record.get("id")
                if isinstance(playlist_id, str) and _ID.fullmatch(playlist_id):
                    records.append({"playlist_id": playlist_id})
            else:
                video_id = resource.get("videoId")
                if not isinstance(video_id, str) or not re.fullmatch(
                    r"[A-Za-z0-9_-]{11}", video_id
                ):
                    continue
                records.append(
                    {
                        "source": "playlists",
                        "video_id": video_id,
                        "title": snippet.get("title"),
                        "channel_id": snippet.get("videoOwnerChannelId"),
                        "channel_title": snippet.get("videoOwnerChannelTitle"),
                        "playlist_added_at": snippet.get("publishedAt"),
                        "published_at": None,
                        "category_id": None,
                        "duration_seconds": None,
                        "view_count": None,
                        "like_count": None,
                        "comment_count": None,
                    }
                )
        return ProviderResponse(tuple(records), partial=bool(response.get("nextPageToken")))

    def create_playlist(self, command: CreatePlaylistCommand) -> CreatedPlaylist:
        self._check_owner(command.owner_context)
        response = self._request(
            "POST",
            "/youtube/v3/playlists",
            params={"part": "snippet,status"},
            body={
                "snippet": {"title": command.title},
                "status": {"privacyStatus": command.privacy},
            },
        )
        playlist_id = _result_id(response)
        if (
            _object(response.get("snippet")).get("title") != command.title
            or _object(response.get("status")).get("privacyStatus") != command.privacy
        ):
            raise AmbiguousWriteFailure() from None
        return CreatedPlaylist(playlist_id, f"https://www.youtube.com/playlist?list={playlist_id}")

    def insert_playlist_item(self, command: InsertPlaylistItemCommand) -> CreatedPlaylistItem:
        self._check_owner(command.owner_context)
        response = self._request(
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
        item_id = _result_id(response)
        snippet = _object(response.get("snippet"))
        resource = _object(snippet.get("resourceId"))
        if (
            snippet.get("playlistId") != command.playlist_id
            or resource.get("kind") != "youtube#video"
            or resource.get("videoId") != command.video_id
        ):
            raise AmbiguousWriteFailure() from None
        return CreatedPlaylistItem(item_id)

    def _check_owner(self, owner: str) -> None:
        if owner != self._owner:
            raise ProviderFailure(ProviderFailureKind.PERMISSION_DENIED)

    def _request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, str] | None = None,
        body: Mapping[str, object] | None = None,
    ) -> Mapping[str, object]:
        try:
            return self._http.request(method, path, params=params, body=body)
        except AmbiguousWriteFailure:
            raise
        except AuthorizedRequestFailure as error:
            mapping = {
                AuthorizedFailureKind.AUTH_REQUIRED: ProviderFailureKind.TOKEN_EXPIRED,
                AuthorizedFailureKind.PERMISSION_DENIED: ProviderFailureKind.PERMISSION_DENIED,
                AuthorizedFailureKind.QUOTA_EXCEEDED: ProviderFailureKind.QUOTA_EXCEEDED,
                AuthorizedFailureKind.RATE_LIMITED: ProviderFailureKind.RATE_LIMITED,
                AuthorizedFailureKind.YOUTUBE_SIGNUP_REQUIRED: (
                    ProviderFailureKind.YOUTUBE_SIGNUP_REQUIRED
                ),
                AuthorizedFailureKind.TRANSIENT: ProviderFailureKind.TRANSIENT_FAILURE,
            }
            if error.kind is AuthorizedFailureKind.AMBIGUOUS_WRITE:
                raise AmbiguousWriteFailure() from None
            raise ProviderFailure(mapping[error.kind]) from None


class ReadProviderRouter:
    """Route library reads to the owner-bound adapter and public reads separately."""

    def __init__(self, library: AuthorizedYouTubeProvider, public: YouTubeProvider) -> None:
        self._library, self._public = library, public

    def execute_read(self, request: ProviderRequest) -> ProviderResponse:
        if request.operation in {
            ProviderOperation.AUTHORIZED_LIBRARY,
            ProviderOperation.AUTHORIZED_SUBSCRIPTIONS,
            ProviderOperation.AUTHORIZED_PLAYLISTS,
            ProviderOperation.AUTHORIZED_PLAYLIST_ITEMS,
            ProviderOperation.AUTHORIZED_VIDEO_METADATA,
        }:
            return self._library.execute_read(request)
        if request.access is not ProviderAccess.PUBLIC:
            raise ValueError("unsupported authorized operation")
        if request.operation is ProviderOperation.VIDEO_SEARCH and "topic" in request.parameters:
            if "query" in request.parameters:
                raise ValueError("ambiguous search parameters")
            parameters = dict(request.parameters)
            parameters["query"] = parameters.pop("topic")
            request = ProviderRequest(request.operation, request.access, parameters)
        return self._public.execute_read(request)
