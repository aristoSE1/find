"""Offline aggregation of explicitly supplied library metadata (FR-4)."""

from __future__ import annotations

from bisect import bisect_right
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime
from itertools import pairwise
from statistics import median

from youtube_intelligence_mcp.domain.contracts import DateRange, validate_enum, validate_integer
from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode

TIME_BASES = frozenset({"published_at", "playlist_added_at"})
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
class MonthlyCount:
    month: str
    count: int


@dataclass(frozen=True, slots=True)
class PeriodComparison:
    baseline_period: DateRange
    comparison_period: DateRange
    baseline_count: int
    comparison_count: int
    absolute_change: int
    percentage_change: float | None
    guidance: str | None = None


@dataclass(frozen=True, slots=True)
class EngagementTrends:
    time_basis: str
    dated_records: int
    missing_date_records: int
    invalid_date_records: int
    months: tuple[MonthlyCount, ...]
    comparison: PeriodComparison | None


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
    trends: EngagementTrends | None = None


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


def _validate_period(period: DateRange | None, *, field: str) -> None:
    if (
        not isinstance(period, DateRange)
        or type(period.start) is not date
        or type(period.end) is not date
        or period.start > period.end
    ):
        raise DomainError(
            ErrorCode.VALIDATION_ERROR,
            f"{field} has an invalid or missing date range.",
            f"Provide {field} as a date range with a start on or before its end.",
            {"field": field},
        )


def _observation_date(value: object) -> date | None:
    if not isinstance(value, str):
        return None
    value = value.strip()
    try:
        if len(value) == 10:
            parsed = date.fromisoformat(value)
            return parsed if parsed.isoformat() == value else None
        if "T" in value:
            timestamp = datetime.fromisoformat(value)
            if timestamp.tzinfo is not None:
                return timestamp.astimezone(UTC).date()
    except (ValueError, OverflowError):
        # Invalid provider data, including timestamps outside the UTC date range.
        return None
    return None


def _compare_periods(
    dates: Counter[date], baseline: DateRange, comparison: DateRange
) -> PeriodComparison:
    first = sum(count for day, count in dates.items() if baseline.start <= day <= baseline.end)
    second = sum(count for day, count in dates.items() if comparison.start <= day <= comparison.end)
    change = second - first
    return PeriodComparison(
        baseline,
        comparison,
        first,
        second,
        change,
        change / first * 100 if first else None,
        None if first else "Percentage change is undefined because the baseline has zero records.",
    )


def _build_trends(
    time_basis: str,
    dates: Counter[date],
    missing_dates: int,
    invalid_dates: int,
    baseline_period: DateRange | None,
    comparison_period: DateRange | None,
) -> EngagementTrends:
    months: Counter[str] = Counter()
    for day, count in dates.items():
        months[day.isoformat()[:7]] += count
    comparison = (
        _compare_periods(dates, baseline_period, comparison_period)
        if baseline_period is not None and comparison_period is not None
        else None
    )
    return EngagementTrends(
        time_basis,
        dates.total(),
        missing_dates,
        invalid_dates,
        tuple(MonthlyCount(month, count) for month, count in sorted(months.items())),
        comparison,
    )


def analyze_engagement(
    samples: Mapping[str, Iterable[object]],
    *,
    duration_cuts_seconds: Iterable[int] = DEFAULT_DURATION_CUTS,
    time_basis: str | None = None,
    baseline_period: DateRange | None = None,
    comparison_period: DateRange | None = None,
) -> EngagementAnalysis:
    """Summarize records grouped by caller-supplied source label.

    Each row is a sample observation. Missing or malformed fields are ignored
    independently, and rows with no usable analysis fields are counted as skipped.
    """
    if time_basis is not None or baseline_period is not None or comparison_period is not None:
        time_basis = validate_enum(
            time_basis, field="time_basis", allowed_values=TIME_BASES, example="published_at"
        )
    if baseline_period is not None or comparison_period is not None:
        _validate_period(baseline_period, field="baseline_period")
        _validate_period(comparison_period, field="comparison_period")

    cuts = _validated_cuts(duration_cuts_seconds)
    channels: Counter[str] = Counter()
    categories: Counter[str] = Counter()
    durations: list[int] = []
    band_counts = [0] * (len(cuts) + 1)
    item_count = skipped = 0
    dates: Counter[date] = Counter()
    missing_dates = invalid_dates = 0
    for records in samples.values():
        for record in records:
            if time_basis is not None:
                value = record.get(time_basis) if isinstance(record, Mapping) else None
                day = _observation_date(value)
                if day is not None:
                    dates[day] += 1
                elif value is None or (isinstance(value, str) and not value.strip()):
                    missing_dates += 1
                else:
                    invalid_dates += 1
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
            if not item_count and not dates
            else None
        ),
        trends=(
            _build_trends(
                time_basis, dates, missing_dates, invalid_dates, baseline_period, comparison_period
            )
            if time_basis is not None
            else None
        ),
    )
