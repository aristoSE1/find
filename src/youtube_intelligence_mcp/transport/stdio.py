"""Executable local stdio composition root for S2-07."""

from __future__ import annotations

import argparse
import os

import anyio

from ..application import PublicReadOperationsConfig
from ..providers import ProviderOperation, QuotaPolicy
from ..providers.channel_data import PublicChannelAPI
from ..providers.video_data import PublicVideoProvider
from .server import MCPDependencies, build_server


def main() -> None:
    """Run the local MCP server over the SDK's stdio transport."""

    parser = argparse.ArgumentParser()
    parser.add_argument("--live-channels", action="store_true")
    parser.add_argument("--channel-candidates", type=int, default=10)
    parser.add_argument("--channel-upload-sample", type=int, default=3)
    parser.add_argument("--read-budget", type=int, default=100)
    parser.add_argument("--daily-read-budget", type=int, default=100)
    args = parser.parse_args()
    deps = MCPDependencies(
        maximum_channel_candidates=args.channel_candidates,
        channel_upload_sample=args.channel_upload_sample,
        read_budget_units=args.read_budget,
        public_read_config=PublicReadOperationsConfig(daily_quota_budget=args.daily_read_budget),
    )
    if args.live_channels:
        key = os.environ.get("YOUTUBE_API_KEY")
        if not key:
            parser.error("--live-channels requires YOUTUBE_API_KEY")
        api = PublicChannelAPI(key)
        deps.channel_read = api
        deps.video_provider = PublicVideoProvider(api)
        deps.quota_policy = QuotaPolicy(
            {
                ProviderOperation.VIDEO_METADATA: 1,
                ProviderOperation.VIDEO_SEARCH: 100,
                ProviderOperation.CHANNEL_METADATA: 1,
                ProviderOperation.CHANNEL_UPLOADS: 1,
                ProviderOperation.CHANNEL_SEARCH: 100,
                ProviderOperation.AUTHORIZED_LIBRARY: 1,
                ProviderOperation.PLAYLIST_CREATE: 50,
                ProviderOperation.PLAYLIST_ITEM_INSERT: 50,
            }
        )
    anyio.run(build_server(deps).run_stdio_async, backend="trio")


if __name__ == "__main__":
    main()
