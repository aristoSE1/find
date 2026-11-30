"""FR-4 analyze_engagement through the in-memory MCP client (offline, synthetic samples)."""

from __future__ import annotations

import anyio
import pytest
from mcp import Client

from youtube_intelligence_mcp.transport.client_results import response_payload
from youtube_intelligence_mcp.transport.server import (
    FakeCapabilityProvider,
    MCPDependencies,
    build_server,
)

CHANNEL_A = "UC" + "a" * 22
CHANNEL_B = "UC" + "b" * 22
SAMPLES = {
    "liked_videos": [
        {
            "channel_id": CHANNEL_A,
            "category_id": "27",
            "duration_seconds": 300,
            "published_at": "2026-01-10",
            "playlist_added_at": "2026-03-01",
        },
        {
            "channel_id": CHANNEL_A,
            "category_id": "27",
            "duration_seconds": 900,
            "published_at": "2026-02-15T10:00:00Z",
        },
    ],
    "playlists": [
        {
            "channel_id": CHANNEL_B,
            "category_id": "10",
            "duration_seconds": 1500,
            "published_at": "2026-02-20",
            "playlist_added_at": "2026-03-05",
        },
        {"published_at": "not a date"},
        None,
    ],
}


def run(scenario):
    async def bounded():
        with anyio.fail_after(10):
            return await scenario()

    return anyio.run(bounded, backend="trio")


def call(arguments: dict, provider: FakeCapabilityProvider | None = None):
    deps = MCPDependencies(provider=provider or FakeCapabilityProvider())

    async def scenario():
        async with Client(build_server(deps), raise_exceptions=False) as client:
            return await client.call_tool("analyze_engagement", arguments)

    return run(scenario)


def data(arguments: dict) -> dict:
    result = call(arguments)
    assert result.is_error is False, response_payload(result)
    return response_payload(result)["data"]


def error(arguments: dict) -> dict:
    result = call(arguments)
    assert result.is_error is True
    return response_payload(result)["error"]


def test_tool_schema_exposes_structured_inputs_with_nothing_required() -> None:
    async def scenario():
        async with Client(build_server(MCPDependencies()), raise_exceptions=False) as client:
            tools = await client.list_tools()
            return next(tool for tool in tools.tools if tool.name == "analyze_engagement")

    tool = run(scenario)
    schema = tool.input_schema
    assert set(schema["properties"]) == {
        "video_id",
        "samples",
        "time_basis",
        "baseline_period",
        "comparison_period",
        "duration_cuts_seconds",
        "mode",
        "limit",
        "max_playlists",
    }
    assert not schema.get("required")
    assert "watch history" in tool.description


def test_legacy_video_id_input_is_unchanged() -> None:
    provider = FakeCapabilityProvider()
    result = call({"video_id": "video-alpha"}, provider)
    assert result.is_error is False
    assert response_payload(result)["data"] == {
        "video_id": "video-alpha",
        "sample_size": 0,
        "summary": "Synthetic engagement analysis; no live provider was contacted.",
    }
    assert [call.operation for call in provider.calls] == ["analyze_engagement"]


def test_populated_report_returns_distributions_durations_and_counts() -> None:
    provider = FakeCapabilityProvider()
    result = call({"samples": SAMPLES}, provider)
    report = response_payload(result)["data"]
    assert provider.calls == []
    assert report["sampled_sources"] == ["liked_videos", "playlists"]
    assert (report["item_count"], report["skipped_records"]) == (3, 2)
    assert report["channels"] == [
        {"value": CHANNEL_A, "count": 2, "proportion": pytest.approx(2 / 3)},
        {"value": CHANNEL_B, "count": 1, "proportion": pytest.approx(1 / 3)},
    ]
    assert [c["value"] for c in report["categories"]] == ["27", "10"]
    assert report["duration"] == {
        "count": 3,
        "total_seconds": 2700,
        "median_seconds": 900,
        "bands": [
            {"minimum_seconds": 0, "maximum_seconds_exclusive": 240, "count": 0},
            {"minimum_seconds": 240, "maximum_seconds_exclusive": 1200, "count": 2},
            {"minimum_seconds": 1200, "maximum_seconds_exclusive": None, "count": 1},
        ],
    }
    assert "not watch history" in report["watch_history_limitation"]
    assert report["guidance"] is None
    assert report["trends"] is None


def test_custom_duration_bands_are_supported() -> None:
    report = data({"samples": SAMPLES, "duration_cuts_seconds": [600]})
    assert [band["count"] for band in report["duration"]["bands"]] == [1, 2]


def test_empty_report_returns_guidance() -> None:
    report = data({"samples": {"liked_videos": []}})
    assert report["sampled_sources"] == ["liked_videos"]
    assert (report["item_count"], report["skipped_records"]) == (0, 0)
    assert report["channels"] == report["categories"] == []
    assert report["duration"]["median_seconds"] is None
    assert report["guidance"]
    assert "not watch history" in report["watch_history_limitation"]


def test_published_at_basis_reports_monthly_trends_and_date_coverage() -> None:
    trends = data({"samples": SAMPLES, "time_basis": "published_at"})["trends"]
    assert trends["time_basis"] == "published_at"
    assert trends["months"] == [
        {"month": "2026-01", "count": 1},
        {"month": "2026-02", "count": 2},
    ]
    assert (trends["dated_records"], trends["missing_date_records"]) == (3, 1)
    assert trends["invalid_date_records"] == 1
    assert trends["comparison"] is None


def test_playlist_added_at_basis_uses_only_that_field() -> None:
    trends = data({"samples": SAMPLES, "time_basis": "playlist_added_at"})["trends"]
    assert trends["time_basis"] == "playlist_added_at"
    assert trends["months"] == [{"month": "2026-03", "count": 2}]
    assert (trends["dated_records"], trends["missing_date_records"]) == (2, 3)


def test_period_comparison_is_inclusive_and_handles_a_zero_baseline() -> None:
    compared = data(
        {
            "samples": SAMPLES,
            "time_basis": "published_at",
            "baseline_period": {"start_date": "2026-01-10", "end_date": "2026-01-31"},
            "comparison_period": {"start_date": "2026-02-01", "end_date": "2026-02-20"},
        }
    )["trends"]["comparison"]
    assert compared["baseline_period"] == {"start_date": "2026-01-10", "end_date": "2026-01-31"}
    assert (compared["baseline_count"], compared["comparison_count"]) == (1, 2)
    assert compared["absolute_change"] == 1
    assert compared["percentage_change"] == 100.0
    assert compared["guidance"] is None

    zero = data(
        {
            "samples": SAMPLES,
            "time_basis": "published_at",
            "baseline_period": {"start_date": "2025-01-01", "end_date": "2025-12-31"},
            "comparison_period": {"start_date": "2026-01-01", "end_date": "2026-12-31"},
        }
    )["trends"]["comparison"]
    assert (zero["baseline_count"], zero["comparison_count"]) == (0, 3)
    assert zero["percentage_change"] is None
    assert zero["guidance"]


PERIOD = {"start_date": "2026-01-01", "end_date": "2026-01-31"}


@pytest.mark.parametrize(
    ("arguments", "field"),
    [
        ({}, "samples"),
        ({"video_id": "video-alpha", "samples": SAMPLES}, "samples"),
        ({"video_id": "video-alpha", "time_basis": "published_at"}, "time_basis"),
        ({"video_id": "video-alpha", "duration_cuts_seconds": [60]}, "duration_cuts_seconds"),
        ({"video_id": "bad id!"}, "video_id"),
        ({"samples": {"bad label!": []}}, "samples"),
        ({"samples": {f"s{n}": [] for n in range(11)}}, "samples"),
        ({"samples": {"liked": [{}] * 501}}, "samples"),
        ({"samples": {f"s{n}": [{}] * 400 for n in range(6)}}, "samples"),
        ({"samples": SAMPLES, "time_basis": "watch_history"}, "time_basis"),
        (
            {"samples": SAMPLES, "baseline_period": PERIOD, "comparison_period": PERIOD},
            "time_basis",
        ),
        (
            {"samples": SAMPLES, "time_basis": "published_at", "baseline_period": PERIOD},
            "comparison_period",
        ),
        (
            {"samples": SAMPLES, "time_basis": "published_at", "comparison_period": PERIOD},
            "baseline_period",
        ),
        (
            {
                "samples": SAMPLES,
                "time_basis": "published_at",
                "comparison_period": PERIOD,
                "baseline_period": {"start_date": "2026-02-01"},
            },
            "baseline_period",
        ),
        (
            {
                "samples": SAMPLES,
                "time_basis": "published_at",
                "comparison_period": PERIOD,
                "baseline_period": {"start_date": "2026-02-30", "end_date": "2026-03-01"},
            },
            "baseline_period",
        ),
        (
            {
                "samples": SAMPLES,
                "time_basis": "published_at",
                "baseline_period": PERIOD,
                "comparison_period": {"start_date": "2026-03-01", "end_date": "2026-02-01"},
            },
            "comparison_period",
        ),
        ({"samples": SAMPLES, "duration_cuts_seconds": [1200, 240]}, "duration_cuts_seconds"),
        (
            {"samples": SAMPLES, "duration_cuts_seconds": list(range(1, 13))},
            "duration_cuts_seconds",
        ),
    ],
)
def test_malformed_requests_return_stable_field_specific_errors(arguments, field) -> None:
    payload = error(arguments)
    assert payload["code"] == "validation_error"
    assert payload["details"]["field"] == field
    assert payload["recovery"]


def test_json_type_mismatches_are_rejected_by_the_tool_schema() -> None:
    for arguments in ({"samples": "liked"}, {"samples": {"liked": "x"}}, {"time_basis": 3}):
        assert call(arguments).is_error is True
