"""Executable local stdio composition root for S2-07."""

from __future__ import annotations

from .server import build_server


def main() -> None:
    """Run the local MCP server over the SDK's stdio transport."""

    build_server().run(transport="stdio")


if __name__ == "__main__":
    main()
