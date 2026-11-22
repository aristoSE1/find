import pytest

from youtube_intelligence_mcp.domain.durations import parse_iso8601_duration
from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode


@pytest.mark.parametrize(
    ("value", "seconds"),
    [
        ("PT45S", 45),
        ("PT4M13S", 253),
        ("PT1H", 3600),
        ("PT1H2M3S", 3723),
        ("P1DT2H", 93600),
        ("P0D", 0),
        ("PT0S", 0),
    ],
)
def test_youtube_durations_convert_to_seconds(value: str, seconds: int) -> None:
    assert parse_iso8601_duration(value) == seconds


@pytest.mark.parametrize(
    "value",
    ["", "P", "PT", "1H", "PT1.5M", "P1W", "P1M", "P1Y", "PT-5S", "pt5s", " PT5S", None, 300],
)
def test_malformed_or_ambiguous_durations_are_validation_errors(value: object) -> None:
    with pytest.raises(DomainError) as error:
        parse_iso8601_duration(value, field="duration")
    assert error.value.code is ErrorCode.VALIDATION_ERROR
    assert error.value.as_dict()["details"]["field"] == "duration"


@pytest.mark.parametrize("value", ["PT" + "9" * 5000 + "S", "PT١S", "P٤D"])
def test_oversized_and_non_ascii_digit_durations_are_validation_errors(value: str) -> None:
    with pytest.raises(DomainError) as error:
        parse_iso8601_duration(value, field="duration")
    assert error.value.code is ErrorCode.VALIDATION_ERROR
    assert error.value.as_dict()["details"]["field"] == "duration"
