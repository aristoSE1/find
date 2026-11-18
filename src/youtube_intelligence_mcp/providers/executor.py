"""Provider execution ordered behind quota preflight and retry policies."""

from __future__ import annotations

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

        quota = self._quota_policy.preflight((request.operation,), budget)
        response = self._retry_executor.execute(lambda: self._provider.execute_read(request))
        return PreflightedReadResult(response=response, quota=quota)

    def configured_cost(self, operation: ProviderOperation) -> int:
        """Expose a read-only configured cost for validated service wiring."""

        return self._quota_policy.cost_for(operation)
