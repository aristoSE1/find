"""Bounded retry policy with injectable timing and jitter."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeVar

from youtube_intelligence_mcp.domain.clock import Clock

from .contracts import ProviderFailure

Result = TypeVar("Result")


@dataclass(frozen=True)
class RetryPolicy:
    """Configurable bounds for transient provider retries."""

    max_attempts: int
    initial_delay_seconds: float
    maximum_delay_seconds: float

    def __post_init__(self) -> None:
        if self.max_attempts < 1:
            raise ValueError("max_attempts must be at least one")
        if self.initial_delay_seconds < 0:
            raise ValueError("initial_delay_seconds must not be negative")
        if self.maximum_delay_seconds < self.initial_delay_seconds:
            raise ValueError("maximum_delay_seconds must be at least initial_delay_seconds")


class RetryExecutor:
    """Retries only normalized transient failures and never retries unknown failures."""

    def __init__(
        self,
        policy: RetryPolicy,
        clock: Clock,
        jitter: Callable[[float], float],
    ) -> None:
        self._policy = policy
        self._clock = clock
        self._jitter = jitter

    @property
    def max_attempts(self) -> int:
        """Return the retry bound for quota planning."""
        return self._policy.max_attempts

    def execute(self, operation: Callable[[], Result]) -> Result:
        """Execute an operation with bounded backoff for transient failures."""

        for attempt in range(1, self._policy.max_attempts + 1):
            try:
                return operation()
            except ProviderFailure as error:
                if not error.is_transient or attempt == self._policy.max_attempts:
                    raise
                self._clock.sleep(self._delay_for(error, attempt))
        raise AssertionError("Retry loop must return or raise")

    @property
    def max_attempts(self) -> int:
        """Return the configured bound for quota planning."""
        return self._policy.max_attempts

    def _delay_for(self, error: ProviderFailure, attempt: int) -> float:
        if error.retry_after_seconds is not None:
            delay = error.retry_after_seconds
        else:
            delay = self._policy.initial_delay_seconds * (2 ** (attempt - 1))
        bounded_delay = min(delay, self._policy.maximum_delay_seconds)
        return min(max(self._jitter(bounded_delay), 0), self._policy.maximum_delay_seconds)
