"""Executable local stdio composition root for S2-07."""

from __future__ import annotations

import argparse
import os
import sqlite3
from pathlib import Path

import anyio

from ..application import PublicReadOperationsConfig
from ..persistence import SqliteStore
from ..providers import ProviderOperation, QuotaBudget, QuotaPolicy
from ..providers.channel_data import PublicChannelAPI
from ..providers.video_data import PublicVideoProvider
from .activity_console import FileActivitySink
from .oauth_setup import configured_runtime, restore_authorized_context
from .server import MCPDependencies, build_server


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser()
    parser.add_argument("--live-channels", action="store_true")
    parser.add_argument("--activity-log", type=Path, help="Optional sanitized local activity feed")
    parser.add_argument("--channel-candidates", type=int, default=10)
    parser.add_argument("--channel-upload-sample", type=int, default=3)
    parser.add_argument("--read-budget", type=int, default=100)
    parser.add_argument(
        "--daily-budget", "--daily-read-budget", dest="daily_read_budget", type=int, default=100
    )
    parser.add_argument("--write-budget", type=int, default=10_000)
    parser.add_argument("--database-path", type=Path)
    parser.add_argument("--oauth-client-file", type=Path)
    return parser


def _default_live_database() -> Path:
    if os.name == "nt":
        root = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    else:
        root = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    return root / "youtube-video-intelligence" / "state.sqlite3"


def _dependencies(args: argparse.Namespace, *, api_key: str | None) -> MCPDependencies:
    if args.live_channels and not api_key:
        raise ValueError("--live-channels requires YOUTUBE_API_KEY")
    if args.oauth_client_file is not None and not args.live_channels:
        raise ValueError("--oauth-client-file requires --live-channels for real provider data")
    if args.write_budget < 0:
        raise ValueError("--write-budget must be non-negative")
    QuotaBudget(args.read_budget)
    database = args.database_path or (_default_live_database() if args.live_channels else None)
    if database is not None:
        database = database.expanduser()
        database.parent.mkdir(parents=True, exist_ok=True, mode=0o700)
        store = SqliteStore(database)
        if os.name != "nt":
            database.chmod(0o600)
    else:
        store = SqliteStore(":memory:")
    deps = MCPDependencies(
        store=store,
        maximum_channel_candidates=args.channel_candidates,
        channel_upload_sample=args.channel_upload_sample,
        read_budget_units=args.read_budget,
        write_budget_units=args.write_budget,
        public_read_config=PublicReadOperationsConfig(daily_quota_budget=args.daily_read_budget),
    )
    if getattr(args, "activity_log", None) is not None:
        deps.activity = FileActivitySink(args.activity_log)
    if args.live_channels:
        # Public API-key configuration cannot authorize personal-library reads or writes.
        deps.allow_offline_fixtures = False
        deps.hydrate_video_candidates = True
        api = PublicChannelAPI(api_key)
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
                ProviderOperation.AUTHORIZED_SUBSCRIPTIONS: 1,
                ProviderOperation.AUTHORIZED_PLAYLISTS: 1,
                ProviderOperation.AUTHORIZED_PLAYLIST_ITEMS: 1,
                ProviderOperation.AUTHORIZED_VIDEO_METADATA: 1,
                ProviderOperation.PLAYLIST_CREATE: 50,
                ProviderOperation.PLAYLIST_ITEM_INSERT: 50,
            }
        )
    if args.oauth_client_file is not None:
        try:
            runtime = configured_runtime(args.oauth_client_file, deps.video_provider)
            deps.authorized_context_factory = lambda: restore_authorized_context(runtime)
            deps.close_authorization = runtime.close
            deps.hydrate_authorized_library = True
        except Exception:
            store.close()
            raise ValueError(
                "Unable to initialize authorization. Check the Desktop client file, native "
                "credential store and that no other server/auth process holds the account."
            ) from None
    return deps


def main() -> None:
    """Run the local MCP server over the SDK's stdio transport."""
    parser = _parser()
    args = parser.parse_args()
    try:
        deps = _dependencies(args, api_key=os.environ.get("YOUTUBE_API_KEY"))
    except ValueError as error:
        parser.error(str(error))
    except (OSError, sqlite3.Error):
        parser.error("Unable to open the local state database; check its path and permissions.")
    try:
        anyio.run(build_server(deps).run_stdio_async, backend="trio")
    finally:
        try:
            if deps.close_authorization is not None:
                deps.close_authorization()
        finally:
            deps.store.close()


if __name__ == "__main__":
    main()
