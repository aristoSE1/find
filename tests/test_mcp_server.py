"""Offline MCP contract, resource, and in-memory client coverage for S2-07."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime, timedelta
from threading import Thread
from typing import TypeVar

import anyio
import pytest
from mcp import Client

from youtube_intelligence_mcp.application import PublicReadOperationsConfig
from youtube_intelligence_mcp.domain.errors import ProviderFailureKind
from youtube_intelligence_mcp.persistence import CacheEntry, SqliteStore
from youtube_intelligence_mcp.providers import (
    CreatedPlaylist,
    CreatedPlaylistItem,
    FakePlaylistWriteProvider,
    FakeYouTubeProvider,
    ProviderFailure,
    ProviderOperation,
    ProviderResponse,
    QuotaPolicy,
)
from youtube_intelligence_mcp.providers.channel_data import PublicChannelAPI
from youtube_intelligence_mcp.providers.video_data import PublicVideoProvider
from youtube_intelligence_mcp.transport.client_results import response_payload
from youtube_intelligence_mcp.transport.server import (
    MCPDependencies,
    build_server,
)

NOW = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
_ASYNC_TEST_TIMEOUT_SECONDS = 10
_T = TypeVar("_T")


def test_ranked_display_projection_ignores_legacy_cached_representation() -> None:
    deps = MCPDependencies(now=lambda: NOW)
    deps.store.put_cache_entry(
        CacheEntry(
            "public-video-l1-c25",
            "dQw4w9WgXcQ",
            "public-read-v1",
            NOW,
            NOW + timedelta(minutes=15),
            {"items": [{"video_id": "aaaaaaaaaaa"}]},
        )
    )

    async def scenario():
        async with Client(build_server(deps), raise_exceptions=False) as client:
            response = await client.call_tool(
                "find_similar_videos", {"video_reference": "dQw4w9WgXcQ", "limit": 1}
            )
        item = response_payload(response)["data"]["items"][0]
        assert item["url"] == "https://www.youtube.com/watch?v=aaaaaaaaaaa"
        assert item["title"] == "Deterministic algorithms"
        assert item["duration_seconds"] == 540
        assert item["metadata_untrusted"] is True
        assert len(deps.video_provider.calls) == 2

    run(scenario)


def test_recommendation_retries_are_bounded_and_preflighted() -> None:
    async def scenario() -> None:
        provider = FakeYouTubeProvider(
            [
                ProviderFailure(ProviderFailureKind.RATE_LIMITED, retry_after_seconds=2),
                ProviderFailure(ProviderFailureKind.RATE_LIMITED, retry_after_seconds=2),
                ProviderFailure(ProviderFailureKind.RATE_LIMITED, retry_after_seconds=2),
            ]
        )
        async with Client(
            build_server(MCPDependencies(video_provider=provider)), raise_exceptions=False
        ) as client:
            result = await client.call_tool("recommend_videos", {"topic": "systems"})
            assert response_payload(result)["error"]["details"]["retry_after_seconds"] == 2
        assert len(provider.calls) == 3

        blocked = FakeYouTubeProvider()
        async with Client(
            build_server(MCPDependencies(video_provider=blocked, read_budget_units=5)),
            raise_exceptions=False,
        ) as client:
            result = await client.call_tool("recommend_videos", {"topic": "systems"})
            assert response_payload(result)["error"]["code"] == "quota_exceeded"
        assert blocked.calls == []

    run(scenario)


def run(scenario: Callable[[], Awaitable[_T]]) -> _T:
    """Run an async scenario with a watchdog around event-loop startup."""

    result: list[tuple[bool, _T | BaseException]] = []

    def worker() -> None:
        try:
            result.append((True, anyio.run(scenario, backend="trio")))
        except BaseException as error:
            result.append((False, error))

    thread = Thread(target=worker, name="s2-07-async-test", daemon=True)
    thread.start()
    thread.join(_ASYNC_TEST_TIMEOUT_SECONDS)
    if thread.is_alive():
        raise AssertionError(
            "Async MCP scenario exceeded the 10-second watchdog while starting or running "
            "the event loop. This must pass on the Python 3.11-3.13 CI matrix."
        )
    if not result:
        raise AssertionError("Async MCP scenario exited without a result.")
    succeeded, value = result[0]
    if not succeeded:
        raise value
    return value


def test_in_memory_harness_lists_tools_reads_resource_and_returns_structured_success() -> None:
    async def scenario() -> None:
        async with Client(
            build_server(MCPDependencies(now=lambda: NOW, monotonic_ms=lambda: 0)),
            raise_exceptions=False,
        ) as client:
            tools = await client.list_tools()
            assert {tool.name for tool in tools.tools} == {
                "find_similar_videos",
                "find_similar_channels",
                "recommend_videos",
                "analyze_engagement",
                "plan_playlist",
                "create_playlist",
            }
            resources = await client.list_resources()
            templates = await client.list_resource_templates()
            assert {resource.uri for resource in resources.resources} == {"youtube://quota/status"}
            assert {template.uri_template for template in templates.resource_templates} == {
                "youtube://proposals/{proposal_id}"
            }

            result = await client.call_tool(
                "find_similar_videos",
                {"video_reference": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "limit": 1},
            )
            assert result.is_error is False
            item = response_payload(result)["data"]["items"][0]
            assert item["video_id"] == "aaaaaaaaaaa"
            assert item["explanation"] == ["description_similarity", "title_similarity"]

            recommendations = await client.call_tool(
                "recommend_videos", {"topic": "systems", "limit": 1}
            )
            assert recommendations.is_error is False
            recommendation = response_payload(recommendations)["data"]["items"][0]
            assert recommendation["video_id"] == "aaaaaaaaaaa"
            assert recommendation["explanation"] == ["content_similarity", "topic_match"]

            quota = await client.read_resource("youtube://quota/status")
            quota_view = json.loads(quota.contents[0].text)
            assert quota_view["offline"] is True
            assert quota_view["public_reads"]["daily_budget_units"] == 100
            # Public discovery and the authorized recommendation path share one ledger.
            assert quota_view["public_reads"]["settled_attempted_units"] == 4
            assert quota_view["public_reads"]["daily_remaining_units"] == 96
            assert quota_view["public_reads"]["state_counts"] == {"succeeded": 2}

    run(scenario)


def test_default_video_fixture_supports_repeated_successful_reads() -> None:
    """The offline default remains stable after its first source-to-candidate read."""

    async def scenario() -> None:
        async with Client(
            build_server(MCPDependencies(now=lambda: NOW)), raise_exceptions=False
        ) as client:
            for video_reference in ("dQw4w9WgXcQ", "9bZkp7q19f0"):
                result = await client.call_tool(
                    "find_similar_videos", {"video_reference": video_reference, "limit": 1}
                )
                assert result.is_error is False
                item = response_payload(result)["data"]["items"][0]
                assert item["video_id"] == "aaaaaaaaaaa"
                assert item["explanation"] == ["description_similarity", "title_similarity"]

    run(scenario)


def test_video_retry_budget_refuses_before_provider_or_persistence() -> None:
    provider = FakeYouTubeProvider()
    dependencies = MCPDependencies(video_provider=provider, now=lambda: NOW, read_budget_units=2)

    async def scenario() -> None:
        async with Client(build_server(dependencies), raise_exceptions=False) as client:
            result = await client.call_tool(
                "find_similar_videos", {"video_reference": "dQw4w9WgXcQ", "limit": 1}
            )
            assert result.is_error
            payload = response_payload(result)
            diagnostic = dependencies.diagnostics.latest()
            assert diagnostic is not None
            assert diagnostic.correlation_id == payload["correlation_id"]
            assert diagnostic.as_dict() == {
                "correlation_id": payload["correlation_id"],
                "cache_outcome": "miss",
                "duration_ms": diagnostic.duration_ms,
                "estimated_quota_units": 6,
                "completed_quota_units": None,
                "provider_calls": 0,
                "terminal_status": "quota_refused",
            }

    run(scenario)
    assert provider.calls == []
    assert dependencies.store.list_quota_entries("public-read:2026-11-16") == ()
    assert (
        dependencies.store.get_cache_entry(
            "public-video-display2-l1-c25", "dQw4w9WgXcQ", "public-read-v1", NOW
        )
        is None
    )


def test_channel_retry_daily_budget_refuses_before_provider_or_ledger() -> None:
    calls = []

    def read(resource, params):
        calls.append(resource)
        raise AssertionError("provider must not be called")

    dependencies = MCPDependencies(
        now=lambda: NOW,
        maximum_channel_candidates=1,
        channel_upload_sample=0,
        read_budget_units=9,
        public_read_config=PublicReadOperationsConfig(daily_quota_budget=3),
        channel_read=read,
    )

    async def scenario() -> None:
        async with Client(build_server(dependencies), raise_exceptions=False) as client:
            result = await client.call_tool(
                "find_similar_channels", {"source_url": "UC" + "a" * 22, "limit": 1}
            )
            assert result.is_error

    run(scenario)
    assert calls == []
    assert dependencies.store.list_quota_entries("public-read:2026-11-16") == ()
    assert (
        dependencies.store.get_cache_entry(
            "public-channel-l1-c1-s0", "UC" + "a" * 22, "public-read-v1", NOW
        )
        is None
    )


def test_both_public_cache_hits_ignore_low_workflow_budget() -> None:
    dependencies = MCPDependencies(now=lambda: NOW)

    async def scenario() -> None:
        async with Client(build_server(dependencies), raise_exceptions=False) as client:
            for name, args in (
                ("find_similar_videos", {"video_reference": "dQw4w9WgXcQ", "limit": 1}),
                ("find_similar_channels", {"source_url": "UC" + "a" * 22, "limit": 1}),
            ):
                assert not (await client.call_tool(name, args)).is_error
        before = dependencies.store.list_quota_entries("public-read:2026-11-16")
        dependencies.read_budget_units = 0
        async with Client(build_server(dependencies), raise_exceptions=False) as client:
            for name, args in (
                ("find_similar_videos", {"video_reference": "dQw4w9WgXcQ", "limit": 1}),
                ("find_similar_channels", {"source_url": "UC" + "a" * 22, "limit": 1}),
            ):
                result = await client.call_tool(name, args)
                assert response_payload(result)["data"]["diagnostics"]["cache_outcome"] == "hit"
        assert dependencies.store.list_quota_entries("public-read:2026-11-16") == before

    run(scenario)


@pytest.mark.parametrize(
    "filter_args",
    [
        {"min_duration_seconds": 10},
        {"max_duration_seconds": 100},
        {"published_on_or_after": "2020-01-01"},
        {"published_on_or_before": "2024-01-01"},
        {"language": "en"},
        {"language": "fr"},
    ],
)
def test_video_cache_isolated_by_each_filter(filter_args) -> None:
    dependencies = MCPDependencies(now=lambda: NOW)

    async def scenario() -> None:
        async with Client(build_server(dependencies), raise_exceptions=False) as client:
            args = {"video_reference": "dQw4w9WgXcQ", "limit": 1}
            first = await client.call_tool("find_similar_videos", args)
            filtered = await client.call_tool("find_similar_videos", {**args, **filter_args})
            repeat = await client.call_tool("find_similar_videos", {**args, **filter_args})
            assert all(not result.is_error for result in (first, filtered, repeat))
            assert response_payload(filtered)["data"]["diagnostics"]["cache_outcome"] == "miss"
            assert response_payload(repeat)["data"]["diagnostics"]["cache_outcome"] == "hit"
            assert len(dependencies.store.list_quota_entries("public-read:2026-11-16")) == 2

    run(scenario)


def test_video_cache_separates_normalized_languages() -> None:
    dependencies = MCPDependencies(now=lambda: NOW)

    async def scenario() -> None:
        async with Client(build_server(dependencies), raise_exceptions=False) as client:
            args = {"video_reference": "dQw4w9WgXcQ", "limit": 1}
            outcomes = []
            for language in (" EN ", "fr", "en"):
                result = await client.call_tool(
                    "find_similar_videos", {**args, "language": language}
                )
                assert not result.is_error
                outcomes.append(response_payload(result)["data"]["diagnostics"]["cache_outcome"])
            assert outcomes == ["miss", "miss", "hit"]

    run(scenario)


@pytest.mark.parametrize("mode", ["success", "over_budget", "retry_failure"])
def test_live_video_mcp_cache_quota_and_retry_accounting(monkeypatch, mode: str) -> None:
    from youtube_intelligence_mcp.providers import ProviderOperation, QuotaPolicy

    calls = []

    class HTTP:
        def __init__(self, host, timeout):
            pass

        def request(self, method, path, headers):
            calls.append(path)
            self.path = path

        def getresponse(self):
            self.status = 500 if mode == "retry_failure" else 200
            return self

        def read(self):
            if mode == "retry_failure":
                return b'{"error":{"errors":[]}}'
            if "/videos?" in self.path:
                return b'{"items":[{"id":"dQw4w9WgXcQ","snippet":{"title":"Systems"}}]}'
            return b'{"items":[{"id":{"videoId":"aaaaaaaaaaa"},"snippet":{"title":"Systems"}}]}'

        def close(self):
            pass

    monkeypatch.setattr("youtube_intelligence_mcp.providers.channel_data.HTTPSConnection", HTTP)
    dependencies = MCPDependencies(
        video_provider=PublicVideoProvider(PublicChannelAPI("synthetic")),
        now=lambda: NOW,
        quota_policy=QuotaPolicy(
            {ProviderOperation.VIDEO_METADATA: 1, ProviderOperation.VIDEO_SEARCH: 100}
        ),
        read_budget_units=302 if mode == "over_budget" else 303,
        public_read_config=PublicReadOperationsConfig(daily_quota_budget=303),
    )

    async def scenario() -> None:
        async with Client(build_server(dependencies), raise_exceptions=False) as client:
            args = {"video_reference": "dQw4w9WgXcQ", "limit": 1}
            first = await client.call_tool("find_similar_videos", args)
            if mode == "success":
                assert not first.is_error
                ledger = dependencies.store.list_quota_entries("public-read:2026-11-16")
                assert ledger[0].consumed_units == 101
                second = await client.call_tool("find_similar_videos", args)
                assert response_payload(second)["data"]["diagnostics"]["cache_outcome"] == "hit"
                assert len(calls) == 2
                assert dependencies.store.list_quota_entries("public-read:2026-11-16") == ledger
            elif mode == "over_budget":
                assert first.is_error and calls == []
                assert dependencies.store.list_quota_entries("public-read:2026-11-16") == ()
                assert (
                    dependencies.store.get_cache_entry(
                        "public-video-display2-l1-c25", "dQw4w9WgXcQ", "public-read-v1", NOW
                    )
                    is None
                )
            else:
                assert first.is_error and len(calls) == 3
                summary = dependencies.store.quota_summary("public-read:2026-11-16")
                assert summary["state_counts"] == {"unknown": 1}
                assert summary["pending_reserved_units"] == 303
                assert dependencies.diagnostics.latest().completed_units == 3

    run(scenario)


@pytest.mark.parametrize("empty", [False, True])
def test_live_hydration_filtered_discovery_and_planner(monkeypatch, empty) -> None:
    from youtube_intelligence_mcp.providers import ProviderOperation, QuotaPolicy

    calls = []

    class HTTP:
        def __init__(self, host, timeout):
            pass

        def request(self, method, path, headers):
            self.path = path
            calls.append(path)

        def getresponse(self):
            self.status = 200
            return self

        def read(self):
            if "/search?" in self.path:
                items = [] if empty else [{"id": {"videoId": "aaaaaaaaaaa"}, "snippet": {}}]
                return json.dumps({"items": items, "nextPageToken": "private-page"}).encode()
            if "contentDetails" in self.path:
                return json.dumps(
                    {
                        "items": [
                            {
                                "id": "aaaaaaaaaaa",
                                "snippet": {"title": "Systems", "defaultAudioLanguage": "en-US"},
                                "contentDetails": {"duration": "PT5M"},
                                "status": {"privacyStatus": "public"},
                            }
                        ]
                    }
                ).encode()
            return b'{"items":[{"id":"dQw4w9WgXcQ","snippet":{"title":"Systems"}}]}'

        def close(self):
            pass

    monkeypatch.setattr("youtube_intelligence_mcp.providers.channel_data.HTTPSConnection", HTTP)
    dependencies = MCPDependencies(
        video_provider=PublicVideoProvider(PublicChannelAPI("synthetic")),
        now=lambda: NOW,
        hydrate_video_candidates=True,
        read_budget_units=306,
        public_read_config=PublicReadOperationsConfig(daily_quota_budget=1000),
        quota_policy=QuotaPolicy(
            {
                ProviderOperation.VIDEO_METADATA: 1,
                ProviderOperation.VIDEO_SEARCH: 100,
                ProviderOperation.PLAYLIST_CREATE: 50,
                ProviderOperation.PLAYLIST_ITEM_INSERT: 50,
            }
        ),
    )

    async def scenario():
        async with Client(build_server(dependencies), raise_exceptions=False) as client:
            result = await client.call_tool(
                "find_similar_videos",
                {
                    "video_reference": "dQw4w9WgXcQ",
                    "limit": 1,
                    "language": "en",
                    "min_duration_seconds": 60,
                },
            )
            assert not result.is_error
            data = response_payload(result)["data"]
            assert data["partial"] is True
            assert len(data["items"]) == (0 if empty else 1)
            if not empty:
                planned = await client.call_tool(
                    "plan_playlist",
                    {
                        "topic": "systems",
                        "target_total_minutes": 5,
                        "max_video_minutes": 5,
                        "source_video_reference": "dQw4w9WgXcQ",
                        "language": "en",
                    },
                )
                assert not planned.is_error
                plan = response_payload(planned)["data"]
                assert plan["items"][0]["duration_seconds"] == 300
                assert plan["partial"] is True
                assert "private-page" not in str(plan)

    run(scenario)
    assert sum("contentDetails" in path for path in calls) == (0 if empty else 2)


def test_cli_live_database_survives_restart_and_enforces_reservations(
    monkeypatch, tmp_path
) -> None:
    from youtube_intelligence_mcp.persistence import QuotaLedgerEntry
    from youtube_intelligence_mcp.transport import stdio

    calls = []

    class HTTP:
        def __init__(self, host, timeout):
            pass

        def request(self, method, path, headers):
            calls.append(path)
            self.path = path

        def getresponse(self):
            self.status = 200
            return self

        def read(self):
            if "/videos?" in self.path:
                return b'{"items":[{"id":"dQw4w9WgXcQ","snippet":{"title":"Systems"}}]}'
            return b'{"items":[]}'

        def close(self):
            pass

    monkeypatch.setattr("youtube_intelligence_mcp.providers.channel_data.HTTPSConnection", HTTP)
    args = stdio._parser().parse_args(
        [
            "--live-channels",
            "--read-budget",
            "306",
            "--daily-read-budget",
            "306",
            "--database-path",
            str(tmp_path / "nested" / "state.sqlite3"),
        ]
    )
    first = stdio._dependencies(args, api_key="synthetic")
    first.now = lambda: NOW

    async def read(deps, video_id):
        async with Client(build_server(deps), raise_exceptions=False) as client:
            return await client.call_tool(
                "find_similar_videos", {"video_reference": video_id, "limit": 1}
            )

    assert not run(lambda: read(first, "dQw4w9WgXcQ")).is_error
    pending = first.store.reserve_quota_entry(
        QuotaLedgerEntry("public-read:2026-11-16", "synthetic", 150, None, NOW), daily_budget=306
    )
    unknown = first.store.reserve_quota_entry(
        QuotaLedgerEntry("public-read:2026-11-16", "synthetic", 50, None, NOW), daily_budget=306
    )
    first.store.record_quota_attempt(unknown, 1)
    first.store.settle_quota_entry(unknown, "unknown")
    assert pending != unknown
    first.store.close()

    second = stdio._dependencies(args, api_key="synthetic")
    second.now = lambda: NOW
    cached = run(lambda: read(second, "dQw4w9WgXcQ"))
    assert response_payload(cached)["data"]["diagnostics"]["cache_outcome"] == "hit"
    before = second.store.list_quota_entries("public-read:2026-11-16")
    refused = run(lambda: read(second, "9bZkp7q19f0"))
    assert refused.is_error and len(calls) == 2
    assert second.store.list_quota_entries("public-read:2026-11-16") == before
    summary = second.store.quota_summary("public-read:2026-11-16")
    assert summary["state_counts"] == {"succeeded": 1, "pending": 1, "unknown": 1}
    assert summary["settled_attempted_units"] == 101
    assert summary["pending_reserved_units"] == 200
    second.store.close()


@pytest.mark.parametrize(
    "setting", ["maximum_video_candidates", "maximum_channel_candidates", "channel_upload_sample"]
)
def test_cache_request_shape_isolated_across_compositions(tmp_path, setting: str) -> None:
    store = SqliteStore(tmp_path / "shared.sqlite")
    first = MCPDependencies(store=store, now=lambda: NOW)
    second = MCPDependencies(store=store, now=lambda: NOW)
    setattr(second, setting, getattr(first, setting) + 1)
    name, args = (
        ("find_similar_videos", {"video_reference": "dQw4w9WgXcQ", "limit": 1})
        if setting == "maximum_video_candidates"
        else ("find_similar_channels", {"source_url": "UC" + "a" * 22, "limit": 1})
    )

    async def scenario() -> None:
        for dependencies in (first, second):
            async with Client(build_server(dependencies), raise_exceptions=False) as client:
                result = await client.call_tool(name, args)
                assert not result.is_error
                assert response_payload(result)["data"]["diagnostics"]["cache_outcome"] == "miss"
        assert len(store.list_quota_entries("public-read:2026-11-16")) == 2

    run(scenario)
    store.close()


def test_domain_error_is_stable_and_invalid_confirmation_makes_no_write() -> None:
    providers: list[FakePlaylistWriteProvider] = []

    def factory(video_ids: tuple[str, ...]) -> FakePlaylistWriteProvider:
        provider = FakePlaylistWriteProvider(
            create_outcomes=[
                CreatedPlaylist("synthetic-playlist", "https://example.test/playlist")
            ],
            insert_outcomes=[
                CreatedPlaylistItem(f"item-{index}") for index, _ in enumerate(video_ids)
            ],
        )
        providers.append(provider)
        return provider

    async def scenario() -> None:
        dependencies = MCPDependencies(
            now=lambda: NOW,
            playlist_provider_factory=factory,
        )
        async with Client(build_server(dependencies), raise_exceptions=False) as client:
            invalid = await client.call_tool(
                "find_similar_videos",
                {"video_reference": "http://untrusted.example/video", "limit": 1},
            )
            assert invalid.is_error is True
            error = response_payload(invalid)
            assert error["error"]["code"] == "validation_error"
            assert error["error"]["recovery"]
            assert error["correlation_id"] == "mcp-correlation-1"

            planned = await client.call_tool(
                "plan_playlist",
                {
                    "topic": "algorithms",
                    "target_total_minutes": 10,
                    "max_video_minutes": 10,
                    "source_video_reference": "dQw4w9WgXcQ",
                    "title": "Synthetic",
                },
            )
            assert planned.is_error is False
            proposal = response_payload(planned)["data"]
            refused = await client.call_tool(
                "create_playlist",
                {
                    "proposal_id": proposal["proposal_id"],
                    "content_hash": proposal["content_hash"],
                    "confirmed": False,
                },
            )
            assert refused.is_error is True
            refused_error = response_payload(refused)
            assert refused_error["error"]["code"] == "confirmation_mismatch"
            assert refused_error["error"]["recovery"]
            assert len(providers) == 1
            assert providers[0].create_calls == []
            assert providers[0].insert_calls == []

    run(scenario)


@pytest.mark.parametrize(
    ("video_reference", "expected_id"),
    [
        ("dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://www.youtube.com/shorts/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://youtu.be/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
    ],
)
def test_find_similar_videos_passes_canonical_id_to_provider(
    video_reference: str, expected_id: str
) -> None:
    provider = FakeYouTubeProvider(
        scripted_outcomes=[
            ProviderResponse(records=({"title": "Systems"},)),
            ProviderResponse(records=({"video_id": "aaaaaaaaaaa", "title": "Systems"},)),
        ]
    )

    async def scenario() -> None:
        async with Client(
            build_server(MCPDependencies(video_provider=provider, now=lambda: NOW)),
            raise_exceptions=False,
        ) as client:
            result = await client.call_tool(
                "find_similar_videos", {"video_reference": video_reference, "limit": 1}
            )
            assert result.is_error is False

    run(scenario)
    assert [call.operation.value for call in provider.calls] == ["video_metadata", "video_search"]
    assert provider.calls[0].parameters == {"video_id": expected_id}
    assert provider.calls[1].parameters["source_video_id"] == expected_id


@pytest.mark.parametrize(
    "video_reference",
    [
        "http://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://evil.example/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ&v=otherid",
        "https://user:password@www.youtube.com/watch?v=dQw4w9WgXcQ",
    ],
)
def test_find_similar_videos_invalid_reference_makes_zero_provider_calls(
    video_reference: str,
) -> None:
    provider = FakeYouTubeProvider()

    async def scenario() -> None:
        async with Client(
            build_server(MCPDependencies(video_provider=provider, now=lambda: NOW)),
            raise_exceptions=False,
        ) as client:
            result = await client.call_tool(
                "find_similar_videos", {"video_reference": video_reference, "limit": 1}
            )
            assert result.is_error is True
            error = response_payload(result)["error"]
            assert error["code"] == "validation_error"
            assert error["recovery"]

    run(scenario)
    assert provider.calls == []


def test_similarity_filters_scan_bounded_pool_before_limiting_ranked_results() -> None:
    async def scenario() -> None:
        rows = (
            {
                "video_id": "aaaaaaaaaaa",
                "title": "Systems",
                "duration_seconds": 9,
                "published_at": "2026-01-10",
            },
            {
                "video_id": "bbbbbbbbbbb",
                "title": "Different",
                "duration_seconds": 10,
                "published_at": "2026-01-10",
            },
            {
                "video_id": "ccccccccccc",
                "title": "Different",
                "duration_seconds": 20,
                "published_at": "2026-01-21T00:30:00+01:00",
            },
            {"video_id": "ddddddddddd", "title": "Systems", "published_at": "2026-01-10"},
            {"video_id": "eeeeeeeeeee", "title": "Systems", "duration_seconds": 15},
            {
                "video_id": "fffffffffff",
                "title": "Systems",
                "duration_seconds": 15,
                "published_at": "2026-02-30",
            },
            {
                "video_id": "ggggggggggg",
                "title": "Systems",
                "duration_seconds": 15,
                "published_at": "2026-01-21",
            },
            {
                "video_id": "hhhhhhhhhhh",
                "title": "Systems",
                "duration_seconds": 21,
                "published_at": "2026-01-10",
            },
            {
                "video_id": "iiiiiiiiiii",
                "title": "Systems",
                "duration_seconds": 15,
                "published_at": "2026-01-09",
            },
        )

        def respond(request):
            if request.operation is ProviderOperation.VIDEO_METADATA:
                return ProviderResponse(records=({"title": "Systems"},))
            return ProviderResponse(records=rows[: request.parameters["limit"]])

        provider = FakeYouTubeProvider(default_response=respond)
        deps = MCPDependencies(video_provider=provider, maximum_video_candidates=len(rows))
        async with Client(build_server(deps), raise_exceptions=False) as client:

            async def discover(**options):
                result = await client.call_tool(
                    "find_similar_videos", {"video_reference": "dQw4w9WgXcQ", **options}
                )
                assert result.is_error is False
                return response_payload(result)["data"]

            unrestricted = await discover(limit=len(rows))
            legacy = await discover(limit=1)
            assert [item["video_id"] for item in legacy["items"]] == ["aaaaaaaaaaa"]
            bounds = dict(
                min_duration_seconds=10,
                max_duration_seconds=20,
                published_on_or_after="2026-01-10",
                published_on_or_before="2026-01-20",
            )
            filtered = await discover(limit=2, **bounds)
            first = await discover(limit=1, **bounds)
            assert [item["video_id"] for item in filtered["items"]] == [
                "bbbbbbbbbbb",
                "ccccccccccc",
            ]
            assert first["items"] == filtered["items"][:1]
            assert filtered["items"] == [
                item
                for item in unrestricted["items"]
                if item["video_id"] in {"bbbbbbbbbbb", "ccccccccccc"}
            ]
            assert filtered["estimated_quota_units"] == legacy["estimated_quota_units"]

        assert [call.parameters["limit"] for call in provider.calls[1::2]] == [
            len(rows),
            len(rows),
            len(rows),
            len(rows),
        ]

    run(scenario)


@pytest.mark.parametrize(
    ("filters", "field"),
    [
        ({"min_duration_seconds": True}, "min_duration_seconds"),
        ({"min_duration_seconds": "10"}, "min_duration_seconds"),
        ({"max_duration_seconds": 5.5}, "max_duration_seconds"),
        ({"max_duration_seconds": -1}, "max_duration_seconds"),
        ({"min_duration_seconds": 20, "max_duration_seconds": 10}, "max_duration_seconds"),
        ({"published_on_or_after": 20260101}, "published_on_or_after"),
        ({"published_on_or_after": "2026-02-30"}, "published_on_or_after"),
        ({"published_on_or_before": "2026-01-01T00:00:00Z"}, "published_on_or_before"),
        (
            {"published_on_or_after": "2026-02-01", "published_on_or_before": "2026-01-31"},
            "published_on_or_before",
        ),
    ],
)
def test_invalid_similarity_filters_give_recovery_and_make_no_provider_calls(
    filters, field
) -> None:
    async def scenario() -> None:
        provider = FakeYouTubeProvider()
        async with Client(
            build_server(MCPDependencies(video_provider=provider)), raise_exceptions=False
        ) as client:
            result = await client.call_tool(
                "find_similar_videos", {"video_reference": "dQw4w9WgXcQ", **filters}
            )
            error = response_payload(result)["error"]
            assert error["code"] == "validation_error"
            assert error["details"]["field"] == field
            assert field in error["recovery"]
        assert provider.calls == []

    run(scenario)


def test_filtered_similarity_respects_preflight_budget() -> None:
    async def scenario() -> None:
        provider = FakeYouTubeProvider()
        async with Client(
            build_server(MCPDependencies(video_provider=provider, read_budget_units=0)),
            raise_exceptions=False,
        ) as client:
            result = await client.call_tool(
                "find_similar_videos",
                {"video_reference": "dQw4w9WgXcQ", "max_duration_seconds": 10},
            )
            assert response_payload(result)["error"]["code"] == "quota_exceeded"
        assert provider.calls == []

    run(scenario)


def test_similarity_refuses_budget_that_covers_only_the_first_attempts() -> None:
    async def scenario() -> None:
        provider = FakeYouTubeProvider()
        policy = QuotaPolicy(
            {ProviderOperation.VIDEO_METADATA: 2, ProviderOperation.VIDEO_SEARCH: 7}
        )
        deps = MCPDependencies(video_provider=provider, quota_policy=policy, read_budget_units=26)
        async with Client(build_server(deps), raise_exceptions=False) as client:
            result = await client.call_tool(
                "find_similar_videos", {"video_reference": "dQw4w9WgXcQ"}
            )
            error = response_payload(result)["error"]
            assert error["code"] == "quota_exceeded"
            assert error["recovery"]
        assert provider.calls == []

    run(scenario)


@pytest.mark.parametrize(
    ("failure", "code", "attempts"),
    [
        (ProviderFailureKind.RATE_LIMITED, "rate_limited", 3),
        (ProviderFailureKind.PERMISSION_DENIED, "permission_denied", 1),
    ],
)
def test_similarity_read_failure_bounds_attempts_and_maps_errors(failure, code, attempts) -> None:
    async def scenario() -> None:
        provider = FakeYouTubeProvider(
            [ProviderFailure(failure, retry_after_seconds=0.5) for _ in range(4)]
        )
        async with Client(
            build_server(MCPDependencies(video_provider=provider)), raise_exceptions=False
        ) as client:
            result = await client.call_tool(
                "find_similar_videos", {"video_reference": "dQw4w9WgXcQ"}
            )
            error = response_payload(result)["error"]
            assert error["code"] == code
            assert error["recovery"]
            if failure is ProviderFailureKind.RATE_LIMITED:
                assert error["details"]["retry_after_seconds"] == 0.5
        assert [request.operation for request in provider.calls] == [
            ProviderOperation.VIDEO_METADATA
        ] * attempts

    run(scenario)
