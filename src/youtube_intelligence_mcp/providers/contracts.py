"""Provider-neutral read contracts used by application services."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from typing import Any, Protocol

from youtube_intelligence_mcp.domain.errors import ProviderFailureKind


class ProviderAccess(StrEnum):
    """Access level required by a provider request."""

    PUBLIC = "public"
    AUTHORIZED = "authorized"


class ProviderOperation(StrEnum):
    """Quota-addressable provider operations, independent of endpoint details."""

    VIDEO_METADATA = "video_metadata"
    CHANNEL_METADATA = "channel_metadata"
    CHANNEL_UPLOADS = "channel_uploads"
    VIDEO_SEARCH = "video_search"
    CHANNEL_SEARCH = "channel_search"
    AUTHORIZED_LIBRARY = "authorized_library"
    AUTHORIZED_SUBSCRIPTIONS = "authorized_subscriptions"
    AUTHORIZED_PLAYLISTS = "authorized_playlists"
    AUTHORIZED_PLAYLIST_ITEMS = "authorized_playlist_items"
    AUTHORIZED_VIDEO_METADATA = "authorized_video_metadata"
    PLAYLIST_CREATE = "playlist_create"
    PLAYLIST_ITEM_INSERT = "playlist_item_insert"


@dataclass(frozen=True)
class ProviderRequest:
    """A validated service request represented without provider payload types."""

    operation: ProviderOperation
    access: ProviderAccess
    parameters: Mapping[str, Any]


@dataclass(frozen=True)
class ProviderResponse:
    """Normalized provider data for a domain service, never a raw API payload."""

    records: tuple[Mapping[str, Any], ...]
    partial: bool = False


class ProviderFailure(Exception):
    """A normalized provider failure with explicit retry semantics."""

    def __init__(
        self,
        kind: ProviderFailureKind,
        *,
        retry_after_seconds: float | None = None,
    ) -> None:
        super().__init__(kind.value)
        self.kind = kind
        self.retry_after_seconds = retry_after_seconds

    @property
    def is_transient(self) -> bool:
        return self.kind in {
            ProviderFailureKind.RATE_LIMITED,
            ProviderFailureKind.TRANSIENT_FAILURE,
        }


class YouTubeProvider(Protocol):
    """Adapter boundary for official YouTube reads and later authorized reads."""

    def execute_read(self, request: ProviderRequest) -> ProviderResponse:
        """Execute one normalized request or raise ``ProviderFailure``."""
