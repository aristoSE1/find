"""Offline MCP contract, resource, and in-memory client coverage for S2-07."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from threading import Thread
from typing import TypeVar

import anyio
import pytest
from mcp import Client

from youtube_intelligence_mcp.application import PublicReadOperationsConfig
from youtube_intelligence_mcp.domain.errors import ProviderFailureKind
from youtube_intelligence_mcp.persistence import SqliteStore
from youtube_intelligence_mcp.providers import (
    CreatedPlaylist,
    CreatedPlaylistItem,
    FakePlaylistWriteProvider,
    FakeYouTubeProvider,
    ProviderFailure,
    ProviderResponse,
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
            assert recommendation["explanation"] == ["library_preference_match", "topic_match"]

            quota = await client.read_resource("youtube://quota/status")
            quota_view = json.loads(quota.contents[0].text)
            assert quota_view["offline"] is True
            assert quota_view["public_reads"]["daily_budget_units"] == 100
            assert quota_view["public_reads"]["settled_attempted_units"] == 2
            assert quota_view["public_reads"]["daily_remaining_units"] == 98
            assert quota_view["public_reads"]["state_counts"] == {"succeeded": 1}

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
            "public-video-l1-c25", "dQw4w9WgXcQ", "public-read-v1", NOW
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
                        "public-video-l1-c25", "dQw4w9WgXcQ", "public-read-v1", NOW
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
            "303",
            "--daily-read-budget",
            "303",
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
        QuotaLedgerEntry("public-read:2026-11-16", "synthetic", 150, None, NOW), daily_budget=303
    )
    unknown = first.store.reserve_quota_entry(
        QuotaLedgerEntry("public-read:2026-11-16", "synthetic", 50, None, NOW), daily_budget=303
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
                {"video_ids": ["video-alpha"], "title": "Synthetic", "privacy": "private"},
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
