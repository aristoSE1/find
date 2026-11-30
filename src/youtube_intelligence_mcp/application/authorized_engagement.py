"""Authorized, bounded library retrieval for the engagement analysis engine."""

import re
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
from .library_hydration import hydrate_library_records, planned_library_operations
from .playlist_writes import AuthenticatedOwnerContext


@dataclass(frozen=True, slots=True)
class AuthorizedEngagementResult:
    analysis: EngagementAnalysis
    quota: QuotaEstimate
    sample_limit: int
    partial: bool
    subscription_channel_count: int = 0


class AuthorizedEngagementService:
    """Read one bounded liked-video sample after authorization and quota preflight."""

    def __init__(
        self,
        credentials: CredentialStore,
        owner: AuthenticatedOwnerContext,
        executor: PreflightedReadExecutor,
        budget: int,
        *,
        hydrate_library: bool = False,
    ) -> None:
        self._credentials, self._owner, self._executor, self._budget = (
            credentials,
            owner,
            executor,
            budget,
        )
        if not isinstance(hydrate_library, bool):
            raise ValueError("hydrate_library must be a boolean")
        self._hydrate_library = hydrate_library

    def analyze(
        self,
        *,
        limit: int = 25,
        time_basis: str | None = None,
        baseline_period: DateRange | None = None,
        comparison_period: DateRange | None = None,
        max_playlists: int | None = None,
    ) -> AuthorizedEngagementResult:
        limit = validate_integer(limit, field="limit", minimum=1, maximum=50, example="25")
        options = dict(
            time_basis=time_basis,
            baseline_period=baseline_period,
            comparison_period=comparison_period,
        )
        analyze_engagement({}, **options)
        if max_playlists is not None:
            max_playlists = validate_integer(
                max_playlists, field="max_playlists", minimum=0, maximum=10, example="2"
            )
        require_authorization(
            self._credentials, self._owner, WorkflowCapability.AUTHORIZED_LIBRARY_READ
        )
        plan = planned_library_operations(max_playlists, limit, self._hydrate_library)
        quota = self._executor.preflight(plan, QuotaBudget(self._budget))
        try:
            response = self._executor.execute_after_preflight(
                ProviderRequest(
                    ProviderOperation.AUTHORIZED_LIBRARY,
                    ProviderAccess.AUTHORIZED,
                    {"limit": limit},
                )
            )
            samples = {"liked_videos": response.records[:limit]}
            subscription_channel_count = 0
            partial = response.partial
            if max_playlists is not None:
                subscriptions = self._executor.execute_after_preflight(
                    ProviderRequest(
                        ProviderOperation.AUTHORIZED_SUBSCRIPTIONS,
                        ProviderAccess.AUTHORIZED,
                        {"limit": limit},
                    )
                )
                playlists = self._executor.execute_after_preflight(
                    ProviderRequest(
                        ProviderOperation.AUTHORIZED_PLAYLISTS,
                        ProviderAccess.AUTHORIZED,
                        {"limit": limit},
                    )
                )
                subscription_channel_count = sum(
                    1
                    for record in subscriptions.records[:limit]
                    if isinstance(record, dict)
                    and isinstance(record.get("channel_id"), str)
                    and bool(record["channel_id"].strip())
                )
                partial = partial or subscriptions.partial or playlists.partial
                ids = []
                for record in playlists.records:
                    value = record.get("playlist_id")
                    if (
                        isinstance(value, str)
                        and re.fullmatch(r"[A-Za-z0-9_-]{1,128}", value)
                        and value not in ids
                    ):
                        ids.append(value)
                partial = partial or len(ids) > max_playlists
                entries = []
                for playlist_id in ids[:max_playlists]:
                    page = self._executor.execute_after_preflight(
                        ProviderRequest(
                            ProviderOperation.AUTHORIZED_PLAYLIST_ITEMS,
                            ProviderAccess.AUTHORIZED,
                            {"limit": limit, "playlist_id": playlist_id},
                        )
                    )
                    entries.extend(page.records[:limit])
                    partial = partial or page.partial
                samples["playlists"] = tuple(entries)
            if self._hydrate_library:
                sources = tuple(samples)
                lengths = [len(samples[source]) for source in sources]
                combined = tuple(record for source in sources for record in samples[source])
                hydrated, missing = hydrate_library_records(self._executor, combined)
                offset = 0
                for source, length in zip(sources, lengths, strict=True):
                    samples[source] = hydrated[offset : offset + length]
                    offset += length
                partial = partial or missing
        except ProviderFailure as error:
            raise provider_failure_error(
                error.kind, retry_after_seconds=error.retry_after_seconds
            ) from error
        analysis = analyze_engagement(samples, **options)
        return AuthorizedEngagementResult(
            analysis, quota, limit, partial, subscription_channel_count
        )
