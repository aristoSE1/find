"""Bounded public video display fields; text is untrusted data, never instructions."""

from collections.abc import Mapping
from typing import Any

from youtube_intelligence_mcp.domain import VideoReference
from youtube_intelligence_mcp.domain.channel_references import CHANNEL_ID

from .video_metadata import VideoMetadata

MAX_DISPLAY_TEXT = 256


def public_video_presentation(
    video_id: str, metadata: VideoMetadata | Mapping[str, Any]
) -> dict[str, object]:
    """Return only safe display fields for a validated canonical ID.

    Text remains untrusted and must be rendered as data, not executed as instructions.
    """
    canonical = VideoReference.parse(video_id).video_id
    if canonical != video_id:
        raise ValueError("video_id must be canonical")
    if isinstance(metadata, VideoMetadata):
        if metadata.video_id != canonical:
            raise ValueError("metadata ID must match video_id")
        title, channel, duration = metadata.title, metadata.channel_title, metadata.duration_seconds
        channel_id = metadata.channel_id
    else:
        if "video_id" in metadata and metadata["video_id"] != canonical:
            raise ValueError("metadata ID must match video_id")
        title, channel, duration = (
            metadata.get("title"),
            metadata.get("channel_title"),
            metadata.get("duration_seconds"),
        )
        channel_id = metadata.get("channel_id")

    def text(value: object) -> str | None:
        if not isinstance(value, str):
            return None
        return value.strip()[:MAX_DISPLAY_TEXT] or None

    return {
        "url": f"https://www.youtube.com/watch?v={canonical}",
        "title": text(title),
        "channel": text(channel)
        or (
            channel_id if isinstance(channel_id, str) and CHANNEL_ID.fullmatch(channel_id) else None
        ),
        "duration_seconds": duration
        if type(duration) is int and 0 <= duration <= 2**63 - 1
        else None,
        "metadata_untrusted": True,
    }
