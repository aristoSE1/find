"""Run real MCP calls against offline fixtures and optionally open a Windows console."""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from uuid import uuid4

import anyio
from mcp import Client, StdioServerParameters

from youtube_intelligence_mcp.transport.client_results import response_payload


async def demo(path: Path) -> None:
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
                result = await client.call_tool(
                    "find_similar_videos", {"video_reference": "dQw4w9WgXcQ", "limit": 1}
                )
                if result.is_error:
                    raise RuntimeError
            result = await client.call_tool(
                "plan_playlist",
                {
                    "topic": "algorithms",
                    "source_video_reference": "dQw4w9WgXcQ",
                    "target_total_minutes": 10,
                    "max_video_minutes": 10,
                },
            )
            if result.is_error or not response_payload(result)["data"]["proposal_id"]:
                raise RuntimeError
    print(
        json.dumps({"offline_demo": "passed", "real_account_writes": 0, "activity_log": str(path)})
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--open-console", action="store_true")
    args = parser.parse_args()
    path = Path("tmp") / f"activity-demo-{uuid4().hex[:8]}.jsonl"
    path.parent.mkdir(exist_ok=True)
    if args.open_console:
        if sys.platform != "win32":
            parser.error("Use the documented viewer in another terminal on this platform.")
        subprocess.Popen(
            [
                sys.executable,
                "-m",
                "youtube_intelligence_mcp.transport.activity_console",
                str(path),
                "--follow",
            ],
            creationflags=subprocess.CREATE_NEW_CONSOLE,
        )
    try:
        anyio.run(demo, path, backend="trio")
    except Exception:
        parser.exit(1, "Activity demonstration failed; inspect local checks.\n")


if __name__ == "__main__":
    main()
