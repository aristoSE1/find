"""MCP client result normalization for local contract checks and the harness."""

from __future__ import annotations

import json
from typing import Any

from mcp.types import CallToolResult, TextContent


def response_payload(result: CallToolResult) -> dict[str, Any]:
    """Return the documented JSON object from either MCP SDK result representation."""

    if result.structured_content is not None:
        return dict(result.structured_content)

    for content in result.content:
        if not isinstance(content, TextContent):
            continue
        object_start = content.text.find("{")
        if object_start == -1:
            continue
        decoded = json.loads(content.text[object_start:])
        if isinstance(decoded, dict):
            return decoded
    raise ValueError("MCP tool result did not contain a JSON object payload.")
