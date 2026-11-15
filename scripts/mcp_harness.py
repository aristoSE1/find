"""Launch the local fake-provider stdio server and exercise its read-only contract."""

from __future__ import annotations

import json
import sys

import anyio
from mcp import Client, StdioServerParameters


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
            {"source_url": "https://www.youtube.com/watch?v=synthetic", "limit": 1},
        )
        quota = await client.read_resource("youtube://quota/status")
        print(
            json.dumps(
                {
                    "tools": sorted(tool.name for tool in tools.tools),
                    "resources": sorted(str(resource.uri) for resource in resources.resources),
                    "read_only_success": result.is_error is False,
                    "structured_content": result.structured_content,
                    "quota": json.loads(quota.contents[0].text),
                },
                sort_keys=True,
            )
        )


if __name__ == "__main__":
    anyio.run(main)
