"""Optional operational event port; never accepts provider payloads."""

from contextlib import suppress
from typing import Any, Protocol


class ActivitySink(Protocol):
    def emit(self, correlation_id: str, stage: str, **fields: Any) -> None: ...


def emit_activity(
    sink: ActivitySink | None, correlation_id: str, stage: str, **fields: Any
) -> None:
    """Monitoring failures must not change account, quota or protocol behavior."""
    if sink is not None:
        with suppress(Exception):
            sink.emit(correlation_id, stage, **fields)
