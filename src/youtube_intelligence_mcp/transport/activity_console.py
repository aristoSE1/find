"""Allowlisted local JSONL events and a plain-text console viewer (no MCP stdout)."""

from __future__ import annotations

import argparse
import hashlib
import json
import re
import sys
import threading
import time
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

TOOLS = {
    "find_similar_videos",
    "find_similar_channels",
    "recommend_videos",
    "analyze_engagement",
    "plan_playlist",
    "create_playlist",
    "capability",
}
STAGES = {"request", "cache", "quota", "provider", "result", "error", "proposal"}
CHOICES = {
    "operation": TOOLS,
    "cache": {"hit", "miss", "expired", "bypass"},
    "status": {"accepted", "refused", "success", "waiting_confirmation", "completed"},
}
NUMBERS = {
    "estimated_units",
    "attempted_units",
    "provider_calls",
    "duration_ms",
    "item_count",
    "total_seconds",
    "write_units",
}


def clean_event(value: object) -> dict[str, Any] | None:
    """Revalidate even local log files; reject terminal escapes and arbitrary text."""
    if (
        not isinstance(value, dict)
        or not isinstance(value.get("stage"), str)
        or value["stage"] not in STAGES
    ):
        return None
    result = {"stage": value["stage"]}
    for key in ("time", "request"):
        text = value.get(key)
        pattern = r"[0-9:]{8}" if key == "time" else r"[a-z0-9-]{1,48}"
        if isinstance(text, str) and re.fullmatch(pattern, text):
            result[key] = text
    for key, choices in CHOICES.items():
        if isinstance(value.get(key), str) and value[key] in choices:
            result[key] = value[key]
    # Operation names come from the official operation enum, not request input.
    from ..providers import ProviderOperation

    allowed = {op.value for op in ProviderOperation}
    if isinstance(value.get("provider_operation"), str) and value["provider_operation"] in allowed:
        result["provider_operation"] = value["provider_operation"]
    from ..domain.errors import ErrorCode

    if isinstance(value.get("code"), str) and value["code"] in {code.value for code in ErrorCode}:
        result["code"] = value["code"]
    for key in NUMBERS:
        number = value.get(key)
        if type(number) is int and 0 <= number <= 10**12:
            result[key] = number
    return result


class FileActivitySink:
    """One-process bounded local feed. Contains no arguments, IDs, titles or secrets."""

    def __init__(self, path: Path, *, max_bytes: int = 5_000_000):
        self.path = path
        self.max_bytes = max_bytes
        self._lock = threading.Lock()
        self._warned = False
        path.parent.mkdir(parents=True, exist_ok=True)
        # Verify writability at explicit startup; runtime failures stay non-fatal.
        with path.open("a", encoding="utf-8"):
            pass

    def emit(self, correlation_id: str, stage: str, **fields: Any) -> None:
        request = (
            correlation_id
            if re.fullmatch(r"mcp-correlation-[0-9]+", correlation_id)
            else ("request-" + hashlib.sha256(correlation_id.encode()).hexdigest()[:12])
        )
        event = clean_event(
            {
                **fields,
                "request": request,
                "stage": stage,
                "time": datetime.now(UTC).strftime("%H:%M:%S"),
            }
        )
        if event is None:
            return
        with self._lock:
            try:
                if self.path.stat().st_size >= self.max_bytes:
                    raise OSError
                with self.path.open("a", encoding="utf-8") as stream:
                    stream.write(json.dumps(event, sort_keys=True) + "\n")
            except OSError:
                if not self._warned:
                    print("Activity feed unavailable or full; backend continues.", file=sys.stderr)
                    self._warned = True


def format_event(value: object) -> str | None:
    event = clean_event(value)
    if event is None:
        return None
    detail = "  ".join(
        f"{k}={v}" for k, v in event.items() if k not in {"stage", "time", "request"}
    )
    return (
        f"{event.get('time', '--:--:--')} UTC  "
        f"[{event['stage'].upper():8}]  {event.get('request', '-'):24}  {detail}"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Watch the local MCP activity feed")
    parser.add_argument("path", type=Path)
    parser.add_argument("--follow", action="store_true")
    args = parser.parse_args()
    print("YOUTUBE MCP | LIVE ACTIVITY | UTC | local quota estimates")
    print("No credentials, library records or request payloads are displayed. Ctrl+C stops viewer.")
    position = 0
    dropping = False
    try:
        while True:
            if args.path.exists():
                with args.path.open(encoding="utf-8") as stream:
                    if args.path.stat().st_size < position:
                        position = 0
                    stream.seek(position)
                    while True:
                        line = stream.readline(16385)
                        if not line:
                            break
                        if dropping or len(line) > 16384:
                            dropping = not line.endswith("\n")
                            position = stream.tell()
                            continue
                        if not line.endswith("\n"):
                            break
                        position = stream.tell()
                        try:
                            formatted = format_event(json.loads(line))
                        except (ValueError, TypeError):
                            continue
                        if formatted:
                            print(formatted, flush=True)
            if not args.follow:
                break
            time.sleep(0.2)
    except KeyboardInterrupt:
        pass
    except (OSError, UnicodeError):
        parser.exit(1, "Unable to read activity feed; check its path and permissions.\n")


if __name__ == "__main__":
    main()
