"""Offline aggregation of explicitly supplied library metadata (FR-4)."""

from __future__ import annotations

from bisect import bisect_right
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import pairwise
from statistics import median

from youtube_intelligence_mcp.domain.contracts import validate_integer
from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode

DEFAULT_DURATION_CUTS = (240, 1200)
MAX_DURATION_SECONDS = 2**63 - 1
WATCH_HISTORY_LIMITATION = "This analysis describes supplied library metadata, not watch history."


@dataclass(frozen=True, slots=True)
class Frequency:
    """Count and share of records with a known value for this field."""

    value: str
    count: int
    proportion: float


@dataclass(frozen=True, slots=True)
class DurationBand:
    """A half-open interval in seconds with an optional unbounded upper end."""

    minimum_seconds: int
    maximum_seconds_exclusive: int | None
    count: int


@dataclass(frozen=True, slots=True)
class DurationSummary:
    count: int
    total_seconds: int
    median_seconds: int | float | None
    bands: tuple[DurationBand, ...]


@dataclass(frozen=True, slots=True)
class EngagementAnalysis:
    sampled_sources: tuple[str, ...]
    item_count: int
    skipped_records: int
    channels: tuple[Frequency, ...]
    categories: tuple[Frequency, ...]
    duration: DurationSummary
    watch_history_limitation: str = WATCH_HISTORY_LIMITATION
    guidance: str | None = None


def _validated_cuts(values: Iterable[int]) -> tuple[int, ...]:
    cuts = tuple(
        validate_integer(
            value,
            field="duration_cuts_seconds",
            minimum=1,
            maximum=MAX_DURATION_SECONDS,
            example="240",
        )
        for value in values
    )
    if any(lower >= upper for lower, upper in pairwise(cuts)):
        raise DomainError(
            ErrorCode.VALIDATION_ERROR,
            "Duration band boundaries must be strictly increasing.",
            "Provide unique boundaries in increasing order, such as [240, 1200].",
            {"field": "duration_cuts_seconds"},
        )
    return cuts


def _identifier(value: object) -> str | None:
    return (value.strip() or None) if isinstance(value, str) else None


def _frequencies(counts: Counter[str]) -> tuple[Frequency, ...]:
    total = counts.total()
    return tuple(
        Frequency(value, count, count / total)
        for value, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
    )


def analyze_engagement(
    samples: Mapping[str, Iterable[object]],
    *,
    duration_cuts_seconds: Iterable[int] = DEFAULT_DURATION_CUTS,
) -> EngagementAnalysis:
    """Summarize records grouped by caller-supplied source label.

    Each row is a sample observation. Missing or malformed fields are ignored
    independently, and rows with no usable analysis fields are counted as skipped.
    """
    cuts = _validated_cuts(duration_cuts_seconds)
    channels: Counter[str] = Counter()
    categories: Counter[str] = Counter()
    durations: list[int] = []
    band_counts = [0] * (len(cuts) + 1)
    item_count = skipped = 0
    for records in samples.values():
        for record in records:
            if not isinstance(record, Mapping):
                skipped += 1
                continue
            channel = _identifier(record.get("channel_id"))
            category = _identifier(record.get("category_id"))
            duration = record.get("duration_seconds")
            duration_known = type(duration) is int and 0 <= duration <= MAX_DURATION_SECONDS
            if channel is None and category is None and not duration_known:
                skipped += 1
                continue
            item_count += 1
            if channel is not None:
                channels[channel] += 1
            if category is not None:
                categories[category] += 1
            if duration_known:
                durations.append(duration)
                band_counts[bisect_right(cuts, duration)] += 1

    bands = tuple(
        DurationBand(lower, upper, count)
        for lower, upper, count in zip((0, *cuts), (*cuts, None), band_counts, strict=True)
    )
    return EngagementAnalysis(
        sampled_sources=tuple(sorted(samples)),
        item_count=item_count,
        skipped_records=skipped,
        channels=_frequencies(channels),
        categories=_frequencies(categories),
        duration=DurationSummary(
            len(durations), sum(durations), median(durations) if durations else None, bands
        ),
        guidance=(
            "Supply library records with a channel ID, category ID, or duration to run an analysis."
            if not item_count
            else None
        ),
    )
