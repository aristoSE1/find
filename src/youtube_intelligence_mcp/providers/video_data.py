"""Official public video reads through an injected HTTP-compatible callable."""

import re
from collections.abc import Callable
from typing import Any

from ..domain import DomainError
from ..domain.durations import parse_iso8601_duration
from ..domain.errors import ProviderFailureKind
from .contracts import (
    ProviderAccess,
    ProviderFailure,
    ProviderOperation,
    ProviderRequest,
    ProviderResponse,
)


class PublicVideoProvider:
    """Adapt videos.list and search.list to the application's normalized records."""

    def __init__(self, read: Callable[..., list[dict[str, Any]]]) -> None:
        self._read = read

    def execute_read(self, request: ProviderRequest) -> ProviderResponse:
        if request.access is not ProviderAccess.PUBLIC:
            raise ProviderFailure(ProviderFailureKind.PERMISSION_DENIED)
        if request.operation is ProviderOperation.VIDEO_METADATA:
            if "video_ids" in request.parameters:
                ids = request.parameters["video_ids"]
                if (
                    not isinstance(ids, (list, tuple))
                    or not 1 <= len(ids) <= 50
                    or any(
                        not isinstance(value, str) or not re.fullmatch(r"[A-Za-z0-9_-]{11}", value)
                        for value in ids
                    )
                    or len(set(ids)) != len(ids)
                ):
                    raise ValueError("video_ids must be distinct canonical IDs, bounded to 50")
                items = self._read(
                    "videos",
                    {
                        "part": "snippet,contentDetails,status",
                        "id": ",".join(ids),
                    },
                )
                records = tuple(_project(item) for item in items)
                if any(record["video_id"] not in ids for record in records):
                    raise ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE)
                return ProviderResponse(records, partial=getattr(items, "partial", False))
            video_id = request.parameters["video_id"]
            items = self._read("videos", {"part": "snippet", "id": video_id})
            records = tuple(_project(item) for item in items)
            if records and records[0]["video_id"] != video_id:
                raise ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE)
            return ProviderResponse(records, partial=getattr(items, "partial", False))
        if request.operation is ProviderOperation.VIDEO_SEARCH:
            query = request.parameters.get("query")
            if not isinstance(query, str) or not query.strip():
                raise ProviderFailure(ProviderFailureKind.ENTITY_NOT_FOUND)
            items = self._read(
                "search",
                {
                    "part": "snippet",
                    "type": "video",
                    "q": query,
                    "maxResults": request.parameters["limit"],
                },
            )
            return ProviderResponse(
                tuple(_project(item) for item in items), partial=getattr(items, "partial", False)
            )
        raise ProviderFailure(ProviderFailureKind.PERMISSION_DENIED)


def _project(item: dict[str, Any]) -> dict[str, Any]:
    if not isinstance(item, dict):
        raise ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE)
    snippet = item.get("snippet")
    if not isinstance(snippet, dict):
        snippet = {}
    identity = item.get("id")
    if isinstance(identity, dict):
        identity = identity.get("videoId")
    content = item.get("contentDetails")
    content = content if isinstance(content, dict) else {}
    try:
        duration = parse_iso8601_duration(content.get("duration"))
    except DomainError:
        duration = None
    status = item.get("status")
    status = status if isinstance(status, dict) else {}
    return {
        "video_id": identity,
        "title": snippet.get("title", ""),
        "description": snippet.get("description", ""),
        "tags": snippet.get("tags", []),
        "channel_id": snippet.get("channelId"),
        "channel_title": snippet.get("channelTitle"),
        "category_id": snippet.get("categoryId"),
        "published_at": snippet.get("publishedAt"),
        "default_audio_language": snippet.get("defaultAudioLanguage"),
        "duration_seconds": duration if duration and duration > 0 else None,
        "available": status.get("privacyStatus", "public") == "public",
    }
