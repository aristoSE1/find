import pytest

from youtube_intelligence_mcp.application.engagement import (
    DurationBand,
    DurationSummary,
    Frequency,
    analyze_engagement,
)
from youtube_intelligence_mcp.domain.errors import DomainError


def test_frequencies_use_available_fields_and_break_ties_by_id() -> None:
    records = [
        {"channel_id": "b", "category_id": "22"},
        {"channel_id": "a", "category_id": "22"},
        {"channel_id": "b", "category_id": "10"},
        {"channel_id": "a"},
        {"duration_seconds": 330},
        {"channel_id": "c"},
    ]
    result = analyze_engagement({"subscriptions": records[:2], "liked": records[2:]})
    assert result.channels == (
        Frequency("a", 2, 2 / 5),
        Frequency("b", 2, 2 / 5),
        Frequency("c", 1, 1 / 5),
    )
    assert result.categories == (Frequency("22", 2, 2 / 3), Frequency("10", 1, 1 / 3))
    assert result.sampled_sources == ("liked", "subscriptions")
    assert result.item_count == 6
    assert result.skipped_records == 0
    assert "not watch history" in result.watch_history_limitation
    assert result.guidance is None
    assert result == analyze_engagement(
        {"liked": reversed(records[2:]), "subscriptions": reversed(records[:2])}
    )


def test_duration_summary_uses_half_open_bands_and_even_median() -> None:
    durations = (0, 9, 10, 19, 20, 25)
    result = analyze_engagement(
        {"liked": [{"duration_seconds": seconds} for seconds in durations]},
        duration_cuts_seconds=(10, 20),
    )
    assert result.duration == DurationSummary(
        6, 83, 14.5, (DurationBand(0, 10, 2), DurationBand(10, 20, 2), DurationBand(20, None, 2))
    )


def test_partial_rows_contribute_and_unusable_rows_are_counted_once() -> None:
    result = analyze_engagement(
        {
            "uploaded": [
                {"channel_id": "  a ", "duration_seconds": True},
                {"category_id": "10", "duration_seconds": -1},
                {"duration_seconds": 12, "category_id": []},
                {"duration_seconds": "123", "channel_id": " "},
                {"duration_seconds": 10**400},
                None,
            ]
        }
    )
    assert result.channels == (Frequency("a", 1, 1),)
    assert result.categories == (Frequency("10", 1, 1),)
    assert result.duration.count == 1
    assert result.duration.median_seconds == 12
    assert (result.item_count, result.skipped_records) == (3, 3)


def test_empty_report_keeps_sources_and_returns_guidance() -> None:
    result = analyze_engagement({"empty": [], "unusable": [{}]}, duration_cuts_seconds=())
    assert result.sampled_sources == ("empty", "unusable")
    assert (result.item_count, result.skipped_records) == (0, 1)
    assert result.channels == result.categories == ()
    assert result.duration == DurationSummary(0, 0, None, (DurationBand(0, None, 0),))
    assert result.guidance
    assert analyze_engagement({}).sampled_sources == ()


@pytest.mark.parametrize("cuts", [(True,), (0,), (10, 10), (20, 10), (10.5,)])
def test_invalid_band_cutoffs_have_field_and_recovery(cuts) -> None:
    with pytest.raises(DomainError) as error:
        analyze_engagement({}, duration_cuts_seconds=cuts)
    payload = error.value.as_dict()
    assert payload["code"] == "validation_error"
    assert payload["details"]["field"] == "duration_cuts_seconds"
    assert payload["recovery"]
