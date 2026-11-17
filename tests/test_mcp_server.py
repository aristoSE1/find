"""Offline MCP contract, resource, and in-memory client coverage for S2-07."""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from datetime import UTC, datetime
from threading import Thread
from typing import TypeVar

import anyio
from mcp import Client

from youtube_intelligence_mcp.providers import (
    CreatedPlaylist,
    CreatedPlaylistItem,
    FakePlaylistWriteProvider,
)
from youtube_intelligence_mcp.transport.client_results import response_payload
from youtube_intelligence_mcp.transport.server import MCPDependencies, build_server

NOW = datetime(2026, 11, 16, 12, 0, tzinfo=UTC)
_ASYNC_TEST_TIMEOUT_SECONDS = 10
_T = TypeVar("_T")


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
            build_server(MCPDependencies(now=lambda: NOW)), raise_exceptions=False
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
                {"source_url": "https://www.youtube.com/watch?v=synthetic", "limit": 1},
            )
            assert result.is_error is False
            assert response_payload(result)["data"]["items"][0]["video_id"] == "video-alpha"

            quota = await client.read_resource("youtube://quota/status")
            quota_view = json.loads(quota.contents[0].text)
            assert quota_view == {
                "offline": True,
                "provider_calls": "synthetic-only by default",
                "remaining_units": 100,
            }

    run(scenario)


def test_domain_error_is_stable_and_invalid_confirmation_makes_no_write() -> None:
    providers: list[FakePlaylistWriteProvider] = []

    def factory(video_ids: tuple[str, ...]) -> FakePlaylistWriteProvider:
        provider = FakePlaylistWriteProvider(
            create_outcomes=[CreatedPlaylist("synthetic-playlist", "https://example.test/playlist")],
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
                {"source_url": "http://untrusted.example/video", "limit": 1},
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
