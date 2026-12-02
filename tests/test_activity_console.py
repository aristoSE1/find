"""NFR-OBS-1/SEC-5: real stdio events, redaction, quota and cache behavior."""

import json
import sys

import anyio
from mcp import Client, StdioServerParameters

from youtube_intelligence_mcp.domain.activity import emit_activity
from youtube_intelligence_mcp.transport.activity_console import (
    FileActivitySink,
    clean_event,
    format_event,
)
from youtube_intelligence_mcp.transport.client_results import response_payload


def test_feed_rejects_payloads_and_terminal_control(tmp_path):
    path = tmp_path / "events.jsonl"
    sink = FileActivitySink(path)
    sink.emit(
        "secret-owner-token",
        "request",
        operation="find_similar_videos",
        token="VERY_SECRET",
        title="\x1b[31mINJECT",
        provider_operation=["bad"],
    )
    content = path.read_text()
    assert "VERY_SECRET" not in content and "INJECT" not in content
    assert "secret-owner-token" not in content
    assert clean_event({"stage": []}) is None
    assert format_event({"stage": "error", "code": "\x1b[31mSECRET"}) == (
        "--:--:-- UTC  [ERROR   ]  -                         "
    )
    assert "request-" in content
    sink = FileActivitySink(path, max_bytes=0)
    sink.emit("mcp-correlation-1", "error", code="internal_error")
    assert path.read_text() == content


def test_broken_monitor_does_not_change_backend():
    class Broken:
        def emit(self, *args, **kwargs):
            raise RuntimeError("secret")

    emit_activity(Broken(), "request", "request")


def test_actual_stdio_activity_and_protocol_isolation(tmp_path):
    path = tmp_path / "events.jsonl"

    async def run():
        server = StdioServerParameters(
            command=sys.executable,
            args=[
                "-m",
                "youtube_intelligence_mcp.transport.stdio",
                "--activity-log",
                str(path),
                "--daily-budget",
                "1000",
            ],
        )
        with anyio.fail_after(30):
            async with Client(server, raise_exceptions=False) as client:
                for _ in range(2):
                    r = await client.call_tool(
                        "find_similar_videos", {"video_reference": "dQw4w9WgXcQ", "limit": 1}
                    )
                    assert not r.is_error
                r = await client.call_tool(
                    "find_similar_videos",
                    {"video_reference": "https://invalid.example/PRIVATE_SECRET", "limit": 1},
                )
                assert r.is_error
                r = await client.call_tool(
                    "plan_playlist",
                    {
                        "topic": "algorithms",
                        "source_video_reference": "dQw4w9WgXcQ",
                        "target_total_minutes": 10,
                        "max_video_minutes": 10,
                    },
                )
                plan = response_payload(r)["data"]
                assert plan["proposal_id"]
                confirmation = {
                    "proposal_id": plan["proposal_id"],
                    "content_hash": plan["content_hash"],
                    "confirmed": False,
                }
                refused = await client.call_tool("create_playlist", confirmation)
                assert refused.is_error
                before = path.read_text()
                assert "playlist_create" not in before
                confirmation["confirmed"] = True
                created = await client.call_tool("create_playlist", confirmation)
                assert not created.is_error

    anyio.run(run, backend="trio")
    content = path.read_text()
    events = [json.loads(line) for line in content.splitlines()]
    assert "PRIVATE_SECRET" not in content and "algorithms" not in content
    first = [e for e in events if e["request"] == "mcp-correlation-1"]
    assert [e["stage"] for e in first] == [
        "request",
        "cache",
        "quota",
        "provider",
        "provider",
        "result",
    ]
    second = [e for e in events if e["request"] == "mcp-correlation-2"]
    assert [e["stage"] for e in second] == ["request", "cache", "result"]
    assert second[1]["cache"] == "hit" and second[-1]["provider_calls"] == 0
    assert any(e.get("code") == "validation_error" for e in events)
    proposals = [e for e in events if e["stage"] == "proposal"]
    assert len(proposals) == 1 and proposals[0]["status"] == "waiting_confirmation"
    assert events[-1]["stage"] == "result" and events[-1]["status"] == "completed"
    assert any(e.get("code") == "confirmation_mismatch" for e in events)
    assert any(e.get("provider_operation") == "playlist_create" for e in events)


def test_quota_refusal_has_no_attempt_event(tmp_path):
    from youtube_intelligence_mcp.application.video_filters import VideoSimilarityFilters
    from youtube_intelligence_mcp.transport.server import MCPDependencies, MCPServerComposition

    sink = FileActivitySink(tmp_path / "events.jsonl")
    composition = MCPServerComposition(MCPDependencies(activity=sink, read_budget_units=0))
    import pytest
    from mcp.server.mcpserver.exceptions import ToolError

    with pytest.raises(ToolError):
        composition._guarded(
            lambda: composition._find_similar_videos(
                "dQw4w9WgXcQ", 1, VideoSimilarityFilters(), "mcp-correlation-1"
            ),
            operation_name="find_similar_videos",
            correlation_id="mcp-correlation-1",
        )
    events = [json.loads(line) for line in sink.path.read_text().splitlines()]
    assert not any(e["stage"] == "provider" for e in events)
    assert any(e.get("status") == "refused" for e in events)


def test_viewer_snapshot_skips_malformed_and_oversized_lines(tmp_path):
    import subprocess

    path = tmp_path / "events.jsonl"
    path.write_text(
        "X" * 20000
        + "\nnot-json\n"
        + json.dumps(
            {"stage": "request", "operation": "find_similar_videos", "title": "SECRET\u001b[31m"}
        )
        + "\n",
        encoding="utf-8",
    )
    run = subprocess.run(
        [sys.executable, "-m", "youtube_intelligence_mcp.transport.activity_console", str(path)],
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert run.returncode == 0
    assert "find_similar_videos" in run.stdout
    assert "SECRET" not in run.stdout and "\u001b" not in run.stdout


def test_legacy_engagement_refusals_keep_the_tool_name(tmp_path):
    import pytest
    from mcp.server.mcpserver.exceptions import ToolError

    from youtube_intelligence_mcp.application.engagement_requests import SAMPLE_ONLY_OPTIONS
    from youtube_intelligence_mcp.transport.server import MCPDependencies, MCPServerComposition

    for allow_fixtures in (False, True):
        sink = FileActivitySink(tmp_path / f"legacy-{allow_fixtures}.jsonl")
        composition = MCPServerComposition(
            MCPDependencies(activity=sink, allow_offline_fixtures=allow_fixtures)
        )
        options = dict.fromkeys(SAMPLE_ONLY_OPTIONS)
        options[next(iter(options))] = 1
        with pytest.raises(ToolError):
            composition._legacy_engagement("dQw4w9WgXcQ", options)
        event = json.loads(sink.path.read_text().splitlines()[0])
        assert event["operation"] == "analyze_engagement"
