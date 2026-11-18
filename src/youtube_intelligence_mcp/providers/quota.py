"""Configurable quota estimation and preflight policy."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass

from youtube_intelligence_mcp.domain.errors import ProviderFailureKind, provider_failure_error

from .contracts import ProviderOperation


@dataclass(frozen=True)
class QuotaBudget:
    """Configured remaining budget for the current workflow window."""

    remaining_units: int

    def __post_init__(self) -> None:
        if isinstance(self.remaining_units, bool) or not isinstance(self.remaining_units, int):
            raise ValueError("remaining_units must be an integer")
        if self.remaining_units < 0:
            raise ValueError("remaining_units must not be negative")


@dataclass(frozen=True)
class QuotaEstimate:
    """Estimated cost and available budget produced before provider activity."""

    estimated_units: int
    remaining_units: int


class QuotaPolicy:
    """Estimates operation costs from caller-supplied, replaceable configuration."""

    def __init__(self, operation_costs: Mapping[ProviderOperation, int]) -> None:
        self._operation_costs = dict(operation_costs)
        for operation, cost in self._operation_costs.items():
            if isinstance(cost, bool) or not isinstance(cost, int):
                raise ValueError(f"Cost for {operation.value} must be an integer")
            if cost < 0:
                raise ValueError(f"Cost for {operation.value} must not be negative")

    def estimate(self, operations: Sequence[ProviderOperation]) -> int:
        """Estimate the configurable quota cost of all planned operations."""

        try:
            return sum(self._operation_costs[operation] for operation in operations)
        except KeyError as error:
            raise ValueError(f"No configured quota cost for {error.args[0].value}") from error

    def cost_for(self, operation: ProviderOperation) -> int:
        """Return one configured operation cost for service wiring checks."""

        try:
            return self._operation_costs[operation]
        except KeyError as error:
            raise ValueError(f"No configured quota cost for {operation.value}") from error

    def preflight(
        self,
        operations: Sequence[ProviderOperation],
        budget: QuotaBudget,
    ) -> QuotaEstimate:
        """Reject an over-budget workflow before a provider call can occur."""

        estimate = QuotaEstimate(
            estimated_units=self.estimate(operations),
            remaining_units=budget.remaining_units,
        )
        if estimate.estimated_units > estimate.remaining_units:
            raise provider_failure_error(ProviderFailureKind.QUOTA_EXCEEDED)
        return estimate
