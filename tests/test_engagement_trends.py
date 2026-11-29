from datetime import date, datetime

import pytest

from youtube_intelligence_mcp.application.engagement import MonthlyCount, analyze_engagement
from youtube_intelligence_mcp.domain.contracts import DateRange
from youtube_intelligence_mcp.domain.errors import DomainError


def test_explicit_basis_uses_only_the_selected_date_field() -> None:
    rows = [
        {
            "channel_id": "a",
            "published_at": "2026-02-01T00:30:00+01:00",
            "playlist_added_at": "2026-03-01",
        },
        {"category_id": "22", "playlist_added_at": "2026-03-02"},
        {"duration_seconds": 60, "published_at": "2026-02-02"},
        {"published_at": "2026-02-03"},
        {"published_at": "2026-02-30", "playlist_added_at": "2026-03-03"},
        {"published_at": "2026-02-01T12:00:00"},
        None,
    ]
    plain = analyze_engagement({"playlist": rows})
    result = analyze_engagement({"playlist": iter(rows)}, time_basis="published_at")
    assert plain.trends is None
    assert result.sampled_sources == plain.sampled_sources
    assert (result.item_count, result.skipped_records) == (3, 4)
    assert (result.channels, result.categories, result.duration) == (
        plain.channels,
        plain.categories,
        plain.duration,
    )

    trends = result.trends
    assert trends is not None
    assert trends.time_basis == "published_at"
    assert trends.months == (MonthlyCount("2026-01", 1), MonthlyCount("2026-02", 2))
    assert (trends.dated_records, trends.missing_date_records, trends.invalid_date_records) == (
        3,
        2,
        2,
    )
    assert "not watch history" in result.watch_history_limitation
    assert result == analyze_engagement({"playlist": reversed(rows)}, time_basis="published_at")

    added = analyze_engagement({"playlist": rows}, time_basis="playlist_added_at").trends
    assert added is not None
    assert added.time_basis == "playlist_added_at"
    assert added.months == (MonthlyCount("2026-03", 3),)
    assert (added.dated_records, added.missing_date_records, added.invalid_date_records) == (
        3,
        4,
        0,
    )


@pytest.mark.parametrize(
    ("first", "second", "change", "percent"),
    [
        (("2026-01-01", "2026-01-31"), ("2026-02-01", "2026-02-28"), 1, 50.0),
        (("2026-02-01", "2026-02-28"), ("2026-03-01", "2026-03-01"), -3, -100.0),
        (("2026-03-01", "2026-03-01"), ("2026-01-01", "2026-01-31"), 2, None),
    ],
)
def test_period_comparison_has_inclusive_boundaries(first, second, change, percent) -> None:
    rows = [
        {"published_at": day}
        for day in (
            "2026-01-01",
            "2026-01-31",
            "2026-02-01",
            "2026-02-01",
            "2026-02-28",
            "2026-04-01",
        )
    ]
    result = analyze_engagement(
        {"liked": rows},
        time_basis="published_at",
        baseline_period=DateRange.from_values(*first),
        comparison_period=DateRange.from_values(*second),
    )
    comparison = result.trends.comparison
    assert comparison.absolute_change == change
    assert comparison.percentage_change == percent
    assert (comparison.guidance is not None) == (percent is None)


def test_empty_samples_keep_date_basis_and_compare_zero_counts() -> None:
    day = DateRange.from_values("2026-01-01", "2026-01-01")
    result = analyze_engagement(
        {"liked": []}, time_basis="published_at", baseline_period=day, comparison_period=day
    )
    assert result.guidance
    assert result.trends.time_basis == "published_at"
    assert result.trends.months == ()
    assert result.trends.dated_records == 0
    comparison = result.trends.comparison
    assert (comparison.baseline_count, comparison.comparison_count, comparison.absolute_change) == (
        0,
        0,
        0,
    )
    assert comparison.percentage_change is None
    assert comparison.guidance


@pytest.mark.parametrize(
    ("options", "field"),
    [
        ({"time_basis": "watch_history"}, "time_basis"),
        ({"baseline_period": DateRange(date.min, date.max)}, "time_basis"),
        (
            {"time_basis": "published_at", "baseline_period": DateRange(date.min, date.max)},
            "comparison_period",
        ),
        (
            {"time_basis": "published_at", "comparison_period": DateRange(date.min, date.max)},
            "baseline_period",
        ),
        (
            {"time_basis": "published_at", "baseline_period": DateRange(date.max, date.min)},
            "baseline_period",
        ),
        (
            {"time_basis": "published_at", "baseline_period": DateRange(datetime.min, date.max)},
            "baseline_period",
        ),
    ],
)
def test_invalid_options_fail_before_consuming_samples(options, field) -> None:
    def records():
        pytest.fail("Invalid options must fail before reading sample rows.")
        yield {}

    with pytest.raises(DomainError) as error:
        analyze_engagement({"liked": records()}, **options)
    payload = error.value.as_dict()
    assert payload["code"] == "validation_error"
    assert payload["details"]["field"] == field
    assert payload["recovery"]
