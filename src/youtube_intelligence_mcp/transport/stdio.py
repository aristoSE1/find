"""Executable local stdio composition root for S2-07."""

from __future__ import annotations

import anyio

from .server import build_server


def main() -> None:
    """Run the local MCP server over the SDK's stdio transport."""

    anyio.run(build_server().run_stdio_async, backend="trio")


if __name__ == "__main__":
    main()
