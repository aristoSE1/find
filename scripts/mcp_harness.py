"""Launch the local fake-provider stdio server and exercise its read-only contract."""

from __future__ import annotations

import json
import sys
from collections.abc import Awaitable, Callable
from threading import Thread
from typing import TypeVar

import anyio
from mcp import Client, StdioServerParameters

from youtube_intelligence_mcp.transport.client_results import response_payload

_ASYNC_TIMEOUT_SECONDS = 15
_T = TypeVar("_T")


async def main() -> None:
    server = StdioServerParameters(
        command=sys.executable,
        args=["-m", "youtube_intelligence_mcp.transport.stdio"],
    )
    async with Client(server, raise_exceptions=False) as client:
        tools = await client.list_tools()
        resources = await client.list_resources()
        result = await client.call_tool(
            "find_similar_videos",
            {"video_reference": "https://www.youtube.com/watch?v=dQw4w9WgXcQ", "limit": 1},
        )
        channels = await client.call_tool("find_similar_channels", {"source_url": "@SystemsLab"})
        matches = response_payload(channels)["data"]["items"]
        if channels.is_error or [item["channel_id"] for item in matches] != [
            "UC" + "b" * 22,
            "UC" + "c" * 22,
        ]:
            raise AssertionError("Unexpected channel discovery result over stdio")
        planned = await client.call_tool(
            "plan_playlist",
            {
                "topic": "algorithms",
                "target_total_minutes": 10,
                "max_video_minutes": 10,
                "source_video_reference": "dQw4w9WgXcQ",
            },
        )
        proposal = response_payload(planned)["data"]
        if (
            planned.is_error
            or [item["video_id"] for item in proposal["items"]] != ["aaaaaaaaaaa"]
            or proposal["proposal_id"] is None
        ):
            raise AssertionError("Unexpected playlist plan over stdio")
        engagement = await client.call_tool(
            "analyze_engagement",
            {
                "samples": {
                    "liked_videos": [
                        {
                            "channel_id": "UC" + "a" * 22,
                            "duration_seconds": 300,
                            "published_at": "2026-01-10",
                        },
                        {
                            "channel_id": "UC" + "a" * 22,
                            "duration_seconds": 900,
                            "published_at": "2026-02-15",
                        },
                    ],
                    "playlists": [{"category_id": "27", "published_at": "2026-02-20"}],
                },
                "time_basis": "published_at",
                "baseline_period": {"start_date": "2026-01-01", "end_date": "2026-01-31"},
                "comparison_period": {"start_date": "2026-02-01", "end_date": "2026-02-28"},
            },
        )
        report = response_payload(engagement)["data"]
        comparison = report["trends"]["comparison"]
        if (
            engagement.is_error
            or report["item_count"] != 3
            or (comparison["baseline_count"], comparison["comparison_count"]) != (1, 2)
            or "not watch history" not in report["watch_history_limitation"]
        ):
            raise AssertionError("Unexpected engagement analysis over stdio")
        quota = await client.read_resource("youtube://quota/status")
        print(
            json.dumps(
                {
                    "tools": sorted(tool.name for tool in tools.tools),
                    "resources": sorted(str(resource.uri) for resource in resources.resources),
                    "read_only_success": result.is_error is False,
                    "payload": response_payload(result),
                    "plan_total_seconds": proposal["total_duration_seconds"],
                    "engagement_item_count": report["item_count"],
                    "quota": json.loads(quota.contents[0].text),
                },
                sort_keys=True,
            )
        )


def run_with_timeout(scenario: Callable[[], Awaitable[_T]]) -> _T:
    """Run the harness with a bounded watchdog around event-loop startup."""

    result: list[tuple[bool, _T | BaseException]] = []

    def worker() -> None:
        try:
            result.append((True, anyio.run(scenario, backend="trio")))
        except BaseException as error:
            result.append((False, error))

    thread = Thread(target=worker, name="s2-07-stdio-harness", daemon=True)
    thread.start()
    thread.join(_ASYNC_TIMEOUT_SECONDS)
    if thread.is_alive():
        raise TimeoutError(
            "The MCP stdio harness exceeded the 15-second watchdog while starting or "
            "running the event loop."
        )
    if not result:
        raise RuntimeError("The MCP stdio harness exited without a result.")
    succeeded, value = result[0]
    if not succeeded:
        raise value
    return value


if __name__ == "__main__":
    run_with_timeout(main)
