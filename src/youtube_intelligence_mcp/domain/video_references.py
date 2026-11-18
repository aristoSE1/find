"""Validated, transport-neutral YouTube video references."""

from __future__ import annotations

from dataclasses import dataclass
from urllib.parse import parse_qs, urlsplit

from .errors import DomainError, ErrorCode

VIDEO_ID_LENGTH = 11
_VIDEO_ID_CHARS = frozenset(
    "ABCDEFGHIJKLMNOPQRSTUVWXYZabcdefghijklmnopqrstuvwxyz0123456789-_"
)
_YOUTUBE_HOSTS = frozenset({"youtube.com", "www.youtube.com"})
_SHORT_HOSTS = frozenset({"youtu.be"})


def _invalid_reference() -> DomainError:
    return DomainError(
        ErrorCode.VALIDATION_ERROR,
        "video_reference has an invalid value.",
        (
            "Provide a canonical 11-character video ID or an HTTPS YouTube URL such as "
            "https://www.youtube.com/watch?v=dQw4w9WgXcQ."
        ),
        {
            "field": "video_reference",
            "accepted_format": "an 11-character video ID or a supported HTTPS YouTube URL",
            "example": "dQw4w9WgXcQ",
        },
    )


def _is_video_id(value: str) -> bool:
    return len(value) == VIDEO_ID_LENGTH and all(char in _VIDEO_ID_CHARS for char in value)


def _parse_url(value: str) -> str | None:
    if not value.startswith("https://"):
        return None
    try:
        parsed = urlsplit(value)
        hostname = parsed.hostname.casefold() if parsed.hostname else None
        port = parsed.port
    except ValueError:
        return None
    if parsed.scheme != "https" or not hostname or port is not None:
        return None
    if parsed.username is not None or parsed.password is not None:
        return None

    if hostname in _YOUTUBE_HOSTS and parsed.path == "/watch":
        query = parse_qs(parsed.query, keep_blank_values=True)
        values = query.get("v", [])
        return values[0] if len(values) == 1 else None

    if hostname in _YOUTUBE_HOSTS and parsed.path.startswith("/shorts/"):
        segments = parsed.path.split("/")
        return segments[2] if len(segments) == 3 and segments[2] else None

    if hostname in _SHORT_HOSTS:
        segments = parsed.path.split("/")
        return segments[1] if len(segments) == 2 and segments[1] else None

    return None


@dataclass(frozen=True, slots=True)
class VideoReference:
    """Canonical video identity accepted by discovery services."""

    video_id: str

    @classmethod
    def parse(cls, value: object) -> VideoReference:
        """Parse a bare ID or supported HTTPS YouTube URL."""

        if not isinstance(value, str) or not value or any(char.isspace() for char in value):
            raise _invalid_reference()
        video_id = value if _is_video_id(value) else _parse_url(value)
        if video_id is None or not _is_video_id(video_id):
            raise _invalid_reference()
        return cls(video_id=video_id)

    @classmethod
    def from_input(cls, value: object) -> VideoReference:
        """Compatibility alias for callers that describe the input explicitly."""

        return cls.parse(value)


def parse_video_reference(value: object) -> VideoReference:
    """Return a validated immutable video reference."""

    return VideoReference.parse(value)
