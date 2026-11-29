"""Authorized, bounded library retrieval for the engagement analysis engine."""

from dataclasses import dataclass

from youtube_intelligence_mcp.credentials import (
    CredentialStore,
    WorkflowCapability,
    require_authorization,
)
from youtube_intelligence_mcp.domain.contracts import DateRange, validate_integer
from youtube_intelligence_mcp.domain.errors import provider_failure_error
from youtube_intelligence_mcp.providers import (
    PreflightedReadExecutor,
    ProviderAccess,
    ProviderFailure,
    ProviderOperation,
    ProviderRequest,
    QuotaBudget,
    QuotaEstimate,
)

from .engagement import EngagementAnalysis, analyze_engagement
from .playlist_writes import AuthenticatedOwnerContext


@dataclass(frozen=True, slots=True)
class AuthorizedEngagementResult:
    analysis: EngagementAnalysis
    quota: QuotaEstimate
    sample_limit: int
    partial: bool


class AuthorizedEngagementService:
    """Read one bounded liked-video sample after authorization and quota preflight."""

    def __init__(
        self,
        credentials: CredentialStore,
        owner: AuthenticatedOwnerContext,
        executor: PreflightedReadExecutor,
        budget: int,
    ) -> None:
        self._credentials, self._owner, self._executor, self._budget = (
            credentials,
            owner,
            executor,
            budget,
        )

    def analyze(
        self,
        *,
        limit: int = 25,
        time_basis: str | None = None,
        baseline_period: DateRange | None = None,
        comparison_period: DateRange | None = None,
    ) -> AuthorizedEngagementResult:
        limit = validate_integer(limit, field="limit", minimum=1, maximum=50, example="25")
        options = dict(
            time_basis=time_basis,
            baseline_period=baseline_period,
            comparison_period=comparison_period,
        )
        analyze_engagement({}, **options)
        require_authorization(
            self._credentials, self._owner, WorkflowCapability.AUTHORIZED_LIBRARY_READ
        )
        quota = self._executor.preflight(
            (ProviderOperation.AUTHORIZED_LIBRARY,), QuotaBudget(self._budget)
        )
        try:
            response = self._executor.execute_after_preflight(
                ProviderRequest(
                    ProviderOperation.AUTHORIZED_LIBRARY,
                    ProviderAccess.AUTHORIZED,
                    {"limit": limit},
                )
            )
        except ProviderFailure as error:
            raise provider_failure_error(
                error.kind, retry_after_seconds=error.retry_after_seconds
            ) from error
        analysis = analyze_engagement({"liked_videos": response.records[:limit]}, **options)
        return AuthorizedEngagementResult(analysis, quota, limit, response.partial)
