"""Executable local stdio composition root for S2-07."""

from __future__ import annotations

import argparse
import os

import anyio

from ..providers.channel_data import PublicChannelAPI
from .server import MCPDependencies, build_server


def main() -> None:
    """Run the local MCP server over the SDK's stdio transport."""

    parser = argparse.ArgumentParser()
    parser.add_argument("--live-channels", action="store_true")
    parser.add_argument("--channel-candidates", type=int, default=10)
    parser.add_argument("--channel-upload-sample", type=int, default=3)
    parser.add_argument("--read-budget", type=int, default=100)
    args = parser.parse_args()
    deps = MCPDependencies(
        maximum_channel_candidates=args.channel_candidates,
        channel_upload_sample=args.channel_upload_sample,
        read_budget_units=args.read_budget,
    )
    if args.live_channels:
        key = os.environ.get("YOUTUBE_API_KEY")
        if not key:
            parser.error("--live-channels requires YOUTUBE_API_KEY")
        deps.channel_read = PublicChannelAPI(key)
    anyio.run(build_server(deps).run_stdio_async, backend="trio")


if __name__ == "__main__":
    main()
