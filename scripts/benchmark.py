"""Bounded offline reference measurements for planner and cached MCP reads."""

from __future__ import annotations

import json
import math
import platform
import sys
import time
from datetime import UTC, datetime

import anyio
from mcp import Client

from youtube_intelligence_mcp.application.playlist_planning import (
    PlaylistCandidate,
    PlaylistConstraints,
    plan_playlist,
)
from youtube_intelligence_mcp.providers import (
    FakeYouTubeProvider,
    ProviderOperation,
    ProviderResponse,
    QuotaPolicy,
)
from youtube_intelligence_mcp.transport.client_results import response_payload
from youtube_intelligence_mcp.transport.server import MCPDependencies, build_server


def p95(values: list[float]) -> float:
    """Nearest-rank 95th percentile; samples are seconds."""
    if not values:
        raise ValueError("at least one sample is required")
    return sorted(values)[math.ceil(0.95 * len(values)) - 1]


def planner_measurement() -> tuple[float, int]:
    constraints = PlaylistConstraints.from_values(
        topic="synthetic benchmark", target_total_minutes=600, max_video_minutes=1
    )
    candidates = [PlaylistCandidate(f"v{index:010d}", 60, index / 500) for index in range(500)]
    policy = QuotaPolicy(
        {ProviderOperation.PLAYLIST_CREATE: 1, ProviderOperation.PLAYLIST_ITEM_INSERT: 1}
    )
    start = time.perf_counter()
    plan = plan_playlist(constraints, candidates, quota_policy=policy)
    elapsed = time.perf_counter() - start
    return elapsed, len(plan.items)


async def warm_measurement(samples: int = 25) -> tuple[list[float], int, int]:
    def respond(request):
        if request.operation is ProviderOperation.VIDEO_METADATA:
            return ProviderResponse(({"title": "synthetic benchmark"},))
        return ProviderResponse(
            tuple(
                {"video_id": f"v{index:010d}", "title": "synthetic benchmark"}
                for index in range(25)
            )
        )

    dependencies = MCPDependencies(
        now=lambda: datetime(2026, 1, 1, tzinfo=UTC),
        video_provider=FakeYouTubeProvider(default_response=respond),
    )
    arguments = {"video_reference": "dQw4w9WgXcQ", "limit": 25}
    try:
        async with Client(build_server(dependencies), raise_exceptions=False) as client:
            first = await client.call_tool("find_similar_videos", arguments)
            if first.is_error:
                raise RuntimeError("cold fixture failed")
            if len(response_payload(first)["data"]["items"]) != 25:
                raise RuntimeError("fixture did not produce 25 candidates")
            before_calls = len(dependencies.video_provider.calls)
            before_ledger = dependencies.store.list_quota_entries("public-read:2026-01-01")
            durations = []
            for _ in range(samples):
                start = time.perf_counter()
                result = await client.call_tool("find_similar_videos", arguments)
                durations.append(time.perf_counter() - start)
                if (
                    result.is_error
                    or response_payload(result)["data"]["diagnostics"]["cache_outcome"] != "hit"
                ):
                    raise RuntimeError("warm fixture did not return a cache hit")
            calls = len(dependencies.video_provider.calls) - before_calls
            ledger = len(dependencies.store.list_quota_entries("public-read:2026-01-01")) - len(
                before_ledger
            )
            return durations, calls, ledger
    finally:
        dependencies.store.close()


def main() -> int:
    planner_seconds, selected = planner_measurement()
    durations, extra_calls, extra_ledger = anyio.run(warm_measurement, backend="trio")
    percentile = p95(durations)
    ok = (
        planner_seconds < 1
        and selected == 50
        and percentile < 2
        and extra_calls == 0
        and extra_ledger == 0
    )
    print(
        json.dumps(
            {
                "python": platform.python_version(),
                "platform": platform.platform(),
                "processor": platform.processor(),
                "planner_candidates": 500,
                "planner_seconds": planner_seconds,
                "planner_selected": selected,
                "warm_samples": len(durations),
                "warm_p95_seconds": percentile,
                "warm_extra_provider_calls": extra_calls,
                "warm_extra_ledger_entries": extra_ledger,
                "planner_threshold_seconds": 1,
                "warm_p95_threshold_seconds": 2,
                "offline_only": True,
                "passed": ok,
            },
            sort_keys=True,
        )
    )
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
