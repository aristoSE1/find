"""Provider execution ordered behind quota preflight and retry policies."""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass

from .contracts import ProviderOperation, ProviderRequest, ProviderResponse, YouTubeProvider
from .quota import QuotaBudget, QuotaEstimate, QuotaPolicy
from .retry import RetryExecutor


@dataclass(frozen=True)
class PreflightedReadResult:
    """One normalized read response paired with its preflight estimate."""

    response: ProviderResponse
    quota: QuotaEstimate


class PreflightedReadExecutor:
    """Ensures quota preflight completes before invoking the provider boundary."""

    def __init__(
        self,
        provider: YouTubeProvider,
        quota_policy: QuotaPolicy,
        retry_executor: RetryExecutor,
    ) -> None:
        self._provider = provider
        self._quota_policy = quota_policy
        self._retry_executor = retry_executor

    def execute(self, request: ProviderRequest, budget: QuotaBudget) -> PreflightedReadResult:
        """Preflight quota, then execute one provider read with bounded retry."""

        quota = self.preflight((request.operation,) * self._retry_executor.max_attempts, budget)
        response = self.execute_after_preflight(request)
        return PreflightedReadResult(response=response, quota=quota)

    def preflight(
        self, operations: Sequence[ProviderOperation], budget: QuotaBudget
    ) -> QuotaEstimate:
        """Estimate a complete workflow before it can invoke the provider."""

        return self._quota_policy.preflight(operations, budget)

    def execute_after_preflight(self, request: ProviderRequest) -> ProviderResponse:
        """Execute a read only after its containing workflow was preflighted."""

        return self._retry_executor.execute(lambda: self._provider.execute_read(request))

    def configured_cost(self, operation: ProviderOperation) -> int:
        """Expose a read-only configured cost for validated service wiring."""

        return self._quota_policy.cost_for(operation)

    @property
    def max_attempts(self) -> int:
        """Return the retry bound for quota planning."""
        return self._retry_executor.max_attempts
