"""FR-1 regression: the requested result limit must not shrink the search pool."""

from datetime import UTC, datetime, timedelta

import anyio
import pytest
from mcp import Client

from youtube_intelligence_mcp.persistence import CacheEntry
from youtube_intelligence_mcp.providers.video_data import PublicVideoProvider
from youtube_intelligence_mcp.transport.client_results import response_payload
from youtube_intelligence_mcp.transport.server import MCPDependencies, build_server


@pytest.mark.parametrize(
    "candidate_pool,oversized,expected_hydration",
    [(3, False, "aaaaaaaaaaa,bbbbbbbbbbb"), (2, True, "aaaaaaaaaaa")],
)
def test_mcp_search_pool_survives_source_first_and_keeps_output_limit(
    candidate_pool, oversized, expected_hydration
):
    calls = []

    def read(endpoint, params):
        calls.append((endpoint, dict(params)))
        if endpoint == "search":
            items = [
                {"id": {"videoId": "dQw4w9WgXcQ"}, "snippet": {"title": "systems"}},
                {"id": {"videoId": "aaaaaaaaaaa"}, "snippet": {"title": "systems"}},
                {"id": {"videoId": "bbbbbbbbbbb"}, "snippet": {"title": "systems"}},
            ]
            return items if oversized else items[: int(params["maxResults"])]
        ids = str(params["id"]).split(",")
        return [
            {
                "id": value,
                "snippet": {"title": "systems"},
                "contentDetails": {"duration": "PT5M"},
                "status": {"privacyStatus": "public"},
            }
            for value in ids
        ]

    async def scenario():
        with anyio.fail_after(10):
            deps = MCPDependencies(
                video_provider=PublicVideoProvider(read),
                hydrate_video_candidates=True,
                maximum_video_candidates=candidate_pool,
            )
            now = datetime(2026, 12, 2, tzinfo=UTC)
            deps.now = lambda: now
            deps.store.put_cache_entry(
                CacheEntry(
                    f"public-video-display1-l1-c{candidate_pool}-hydrated",
                    "dQw4w9WgXcQ",
                    "public-read-v1",
                    now,
                    now + timedelta(minutes=15),
                    {"items": [], "partial": False},
                )
            )
            async with Client(build_server(deps), raise_exceptions=False) as client:
                response = await client.call_tool(
                    "find_similar_videos", {"video_reference": "dQw4w9WgXcQ", "limit": 1}
                )
                assert not response.is_error
                data = response_payload(response)["data"]
                assert [item["video_id"] for item in data["items"]] == ["aaaaaaaaaaa"]
                assert data["estimated_quota_units"] == 9
                assert data["partial"] is oversized
                again = await client.call_tool(
                    "find_similar_videos", {"video_reference": "dQw4w9WgXcQ", "limit": 1}
                )
                assert response_payload(again)["data"]["diagnostics"]["cache_outcome"] == "hit"

    anyio.run(scenario, backend="trio")
    assert [endpoint for endpoint, _ in calls] == ["videos", "search", "videos"]
    assert calls[1][1]["maxResults"] == candidate_pool
    assert calls[2][1]["id"] == expected_hydration
