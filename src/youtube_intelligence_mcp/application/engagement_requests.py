"""MCP-boundary validation and response views for offline engagement analysis (FR-4).

The tool analyses caller-supplied library samples only. It makes no provider call,
so it consumes no quota, and it never describes the data as watch history.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from youtube_intelligence_mcp.domain.contracts import DateRange
from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode

from .engagement import DEFAULT_DURATION_CUTS, EngagementAnalysis, analyze_engagement

MAX_SOURCES = 10
MAX_RECORDS_PER_SOURCE = 500
MAX_TOTAL_RECORDS = 2000
MAX_DURATION_CUTS = 10
_SOURCE_LABEL = re.compile(r"[A-Za-z0-9_-]{1,32}")
_PERIOD_KEYS = frozenset({"start_date", "end_date"})
SAMPLE_ONLY_OPTIONS = (
    "time_basis",
    "baseline_period",
    "comparison_period",
    "duration_cuts_seconds",
)


def _invalid(field: str, message: str, recovery: str, example: str) -> DomainError:
    return DomainError(
        ErrorCode.VALIDATION_ERROR, message, recovery, {"field": field, "example": example}
    )


@dataclass(frozen=True, slots=True)
class EngagementRequest:
    samples: Mapping[str, list[Any]]
    time_basis: str | None
    baseline_period: DateRange | None
    comparison_period: DateRange | None
    duration_cuts_seconds: tuple[int, ...]


def _samples(value: object) -> dict[str, list[Any]]:
    recovery = (
        f"Provide samples as an object mapping up to {MAX_SOURCES} source labels "
        f"(letters, digits, '-' or '_', at most 32 characters) to lists of records, with at "
        f"most {MAX_RECORDS_PER_SOURCE} records per source and {MAX_TOTAL_RECORDS} in total."
    )
    example = '{"liked_videos": [{"channel_id": "UC...", "duration_seconds": 300}]}'
    if not isinstance(value, Mapping) or len(value) > MAX_SOURCES:
        raise _invalid("samples", "samples has an invalid value.", recovery, example)
    total = 0
    for label, records in value.items():
        if not isinstance(label, str) or not _SOURCE_LABEL.fullmatch(label):
            raise _invalid(
                "samples", "samples contains an invalid source label.", recovery, example
            )
        if not isinstance(records, list) or len(records) > MAX_RECORDS_PER_SOURCE:
            raise _invalid("samples", "samples contains an invalid record list.", recovery, example)
        total += len(records)
    if total > MAX_TOTAL_RECORDS:
        raise _invalid("samples", "samples contains too many records.", recovery, example)
    return dict(value)


def _period(value: object, *, field: str) -> DateRange | None:
    if value is None:
        return None
    recovery = (
        f"Provide {field} as an object with ISO 8601 start_date and end_date, "
        "with the start on or before the end. Both dates are inclusive."
    )
    example = '{"start_date": "2026-01-01", "end_date": "2026-01-31"}'
    if not isinstance(value, Mapping) or set(value) != _PERIOD_KEYS:
        raise _invalid(field, f"{field} has an invalid value.", recovery, example)
    try:
        return DateRange.from_values(value["start_date"], value["end_date"])
    except DomainError as error:
        raise _invalid(field, f"{field} has an invalid date range.", recovery, example) from error


def _cuts(value: object) -> tuple[int, ...]:
    if value is None:
        return DEFAULT_DURATION_CUTS
    if not isinstance(value, list) or len(value) > MAX_DURATION_CUTS:
        raise _invalid(
            "duration_cuts_seconds",
            "duration_cuts_seconds has an invalid value.",
            f"Provide at most {MAX_DURATION_CUTS} strictly increasing positive whole seconds.",
            "[240, 1200]",
        )
    return tuple(value)


def engagement_request(
    *,
    samples: object,
    time_basis: object = None,
    baseline_period: object = None,
    comparison_period: object = None,
    duration_cuts_seconds: object = None,
) -> EngagementRequest:
    """Validate the structured samples mode before any record is analysed."""

    return EngagementRequest(
        samples=_samples(samples),
        time_basis=time_basis,  # type: ignore[arg-type]  # the engine validates the enum
        baseline_period=_period(baseline_period, field="baseline_period"),
        comparison_period=_period(comparison_period, field="comparison_period"),
        duration_cuts_seconds=_cuts(duration_cuts_seconds),
    )


def run_engagement(request: EngagementRequest) -> EngagementAnalysis:
    """Delegate to the offline engine, which owns every aggregation rule."""

    return analyze_engagement(
        request.samples,
        duration_cuts_seconds=request.duration_cuts_seconds,
        time_basis=request.time_basis,
        baseline_period=request.baseline_period,
        comparison_period=request.comparison_period,
    )


def _range_view(period: DateRange) -> dict[str, str]:
    return {"start_date": period.start.isoformat(), "end_date": period.end.isoformat()}


def engagement_view(analysis: EngagementAnalysis) -> dict[str, Any]:
    """JSON-safe view of an analysis; it contains only aggregates of supplied samples."""

    trends = analysis.trends
    comparison = trends.comparison if trends else None
    return {
        "sampled_sources": list(analysis.sampled_sources),
        "item_count": analysis.item_count,
        "skipped_records": analysis.skipped_records,
        "channels": [vars_of(item) for item in analysis.channels],
        "categories": [vars_of(item) for item in analysis.categories],
        "duration": {
            "count": analysis.duration.count,
            "total_seconds": analysis.duration.total_seconds,
            "median_seconds": analysis.duration.median_seconds,
            "bands": [vars_of(band) for band in analysis.duration.bands],
        },
        "watch_history_limitation": analysis.watch_history_limitation,
        "guidance": analysis.guidance,
        "trends": None
        if trends is None
        else {
            "time_basis": trends.time_basis,
            "dated_records": trends.dated_records,
            "missing_date_records": trends.missing_date_records,
            "invalid_date_records": trends.invalid_date_records,
            "months": [vars_of(month) for month in trends.months],
            "comparison": None
            if comparison is None
            else {
                "baseline_period": _range_view(comparison.baseline_period),
                "comparison_period": _range_view(comparison.comparison_period),
                "baseline_count": comparison.baseline_count,
                "comparison_count": comparison.comparison_count,
                "absolute_change": comparison.absolute_change,
                "percentage_change": comparison.percentage_change,
                "guidance": comparison.guidance,
            },
        },
    }


def vars_of(value: object) -> dict[str, Any]:
    return {name: getattr(value, name) for name in value.__slots__}  # type: ignore[attr-defined]
