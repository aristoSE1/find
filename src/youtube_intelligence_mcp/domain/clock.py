"""Substitutable time dependency for deterministic policies."""

from __future__ import annotations

from typing import Protocol


class Clock(Protocol):
    """Provides only the wait behavior needed by retry policies."""

    def sleep(self, seconds: float) -> None:
        """Wait for the supplied non-negative duration."""
