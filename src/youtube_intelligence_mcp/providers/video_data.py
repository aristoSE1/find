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

    def execute_read(self, request: ProviderRequest) -> ProviderResponse:
        if request.access is not ProviderAccess.PUBLIC:
            raise ProviderFailure(ProviderFailureKind.PERMISSION_DENIED)
        if request.operation is ProviderOperation.VIDEO_METADATA:
            video_id = request.parameters["video_id"]
            items = self._read("videos", {"part": "snippet", "id": video_id})
            records = tuple(_project(item) for item in items)
            if records and records[0]["video_id"] != video_id:
                raise ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE)
            return ProviderResponse(records)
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
            return ProviderResponse(tuple(_project(item) for item in items))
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
    }
