"""Official public video reads through an injected HTTP-compatible callable."""

from collections.abc import Callable
from typing import Any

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
        self._titles: dict[str, str] = {}

    def execute_read(self, request: ProviderRequest) -> ProviderResponse:
        if request.access is not ProviderAccess.PUBLIC:
            raise ProviderFailure(ProviderFailureKind.PERMISSION_DENIED)
        if request.operation is ProviderOperation.VIDEO_METADATA:
            video_id = request.parameters["video_id"]
            items = self._read("videos", {"part": "snippet", "id": video_id})
            records = tuple(_project(item) for item in items)
            if records and isinstance(records[0]["title"], str) and records[0]["title"]:
                self._titles[video_id] = records[0]["title"]
            return ProviderResponse(records)
        if request.operation is ProviderOperation.VIDEO_SEARCH:
            video_id = request.parameters["source_video_id"]
            query = self._titles.get(video_id)
            if not query:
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
            return ProviderResponse(tuple(_project(item) for item in items))
        raise ProviderFailure(ProviderFailureKind.PERMISSION_DENIED)


def _project(item: dict[str, Any]) -> dict[str, Any]:
    snippet = item.get("snippet")
    if not isinstance(snippet, dict):
        snippet = {}
    identity = item.get("id")
    if isinstance(identity, dict):
        identity = identity.get("videoId")
    return {
        "video_id": identity,
        "title": snippet.get("title", ""),
        "description": snippet.get("description", ""),
        "tags": snippet.get("tags", []),
        "channel_id": snippet.get("channelId"),
        "channel_title": snippet.get("channelTitle"),
        "category_id": snippet.get("categoryId"),
        "published_at": snippet.get("publishedAt"),
    }
