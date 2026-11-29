"""Validated filters for projected video similarity candidates."""

from dataclasses import dataclass
from datetime import date
from typing import cast

from youtube_intelligence_mcp.domain.contracts import validate_integer
from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode
from youtube_intelligence_mcp.domain.metadata_dates import metadata_calendar_date

from .playlist_planning import _language
from .video_metadata import VideoMetadata


@dataclass(frozen=True, slots=True)
class VideoSimilarityFilters:
    min_duration_seconds: int | None = None
    max_duration_seconds: int | None = None
    published_on_or_after: date | None = None
    published_on_or_before: date | None = None
    language: str | None = None

    def __post_init__(self) -> None:
        object.__setattr__(self, "language", _language(self.language))
        minimum = _duration_bound(self.min_duration_seconds, "min_duration_seconds")
        maximum = _duration_bound(self.max_duration_seconds, "max_duration_seconds")
        start, end = self.published_on_or_after, self.published_on_or_before
        for field, value in (
            ("published_on_or_after", start),
            ("published_on_or_before", end),
        ):
            if value is not None and type(value) is not date:
                raise _invalid_bound(field, "a calendar date such as 2026-01-31 (YYYY-MM-DD)")
        if minimum is not None and maximum is not None and maximum < minimum:
            raise _invalid_bound("max_duration_seconds", "a number at least min_duration_seconds")
        if start is not None and end is not None and end < start:
            raise _invalid_bound(
                "published_on_or_before", "a date on or after published_on_or_after"
            )

    @classmethod
    def from_values(
        cls,
        *,
        min_duration_seconds: object = None,
        max_duration_seconds: object = None,
        published_on_or_after: object = None,
        published_on_or_before: object = None,
        language: object = None,
    ) -> "VideoSimilarityFilters":
        # The constructor validates duration inputs without coercing their types.
        return cls(
            cast(int | None, min_duration_seconds),
            cast(int | None, max_duration_seconds),
            _date_bound(published_on_or_after, "published_on_or_after"),
            _date_bound(published_on_or_before, "published_on_or_before"),
            _language(language),
        )

    @property
    def active(self) -> bool:
        return self._has_duration or self._has_date or self.language is not None

    @property
    def _has_duration(self) -> bool:
        return self.min_duration_seconds is not None or self.max_duration_seconds is not None

    @property
    def _has_date(self) -> bool:
        return self.published_on_or_after is not None or self.published_on_or_before is not None

    def matches(self, candidate: VideoMetadata) -> bool:
        """Require usable metadata for each active filter."""
        if self.language is not None and (
            candidate.language is None
            or candidate.language.split("-")[0] != self.language.split("-")[0]
        ):
            return False
        if self._has_duration:
            duration = candidate.duration_seconds
            if (
                duration is None
                or (self.min_duration_seconds is not None and duration < self.min_duration_seconds)
                or (self.max_duration_seconds is not None and duration > self.max_duration_seconds)
            ):
                return False
        if not self._has_date:
            return True
        published = metadata_calendar_date(candidate.published_at)
        return (
            published is not None
            and (self.published_on_or_after is None or published >= self.published_on_or_after)
            and (self.published_on_or_before is None or published <= self.published_on_or_before)
        )


def _duration_bound(value: object, field: str) -> int | None:
    if value is None:
        return None
    return validate_integer(value, field=field, minimum=0, maximum=2**63 - 1, example="300")


def _date_bound(value: object, field: str) -> date | None:
    if value is None:
        return None
    parsed = metadata_calendar_date(value)
    if parsed is None or not isinstance(value, str) or parsed.isoformat() != value:
        raise _invalid_bound(field, "a calendar date such as 2026-01-31 (YYYY-MM-DD)")
    return parsed


def _invalid_bound(field: str, accepted_format: str) -> DomainError:
    return DomainError(
        ErrorCode.VALIDATION_ERROR,
        f"{field} has an invalid value.",
        f"Provide {field} as {accepted_format}.",
        {"field": field, "accepted_format": accepted_format},
    )
