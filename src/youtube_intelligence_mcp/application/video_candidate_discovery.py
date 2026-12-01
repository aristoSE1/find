"""Bounded public candidate discovery composed with offline video similarity."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, replace
from typing import Any

from youtube_intelligence_mcp.domain import DomainError, ErrorCode, VideoReference
from youtube_intelligence_mcp.domain.errors import ProviderFailureKind, provider_failure_error
from youtube_intelligence_mcp.providers import (
    PreflightedReadExecutor,
    ProviderAccess,
    ProviderFailure,
    ProviderOperation,
    ProviderRequest,
    QuotaBudget,
    QuotaEstimate,
)

from .video_discovery import VideoDiscoveryRequest
from .video_filters import VideoSimilarityFilters
from .video_metadata import VideoMetadata, project_video_metadata
from .video_similarity import VideoSimilarityResult, VideoSimilarityService


@dataclass(frozen=True, slots=True)
class VideoCandidateDiscoveryConfig:
    """Validated, non-secret bounds for one public similarity workflow."""

    remaining_budget: int
    maximum_candidates: int = 25
    hydrate_candidates: bool = False

    def __post_init__(self) -> None:
        if isinstance(self.remaining_budget, bool) or not isinstance(self.remaining_budget, int):
            raise _configuration_error("remaining_budget", "100")
        if self.remaining_budget < 0:
            raise _configuration_error("remaining_budget", "100")
        if isinstance(self.maximum_candidates, bool) or not isinstance(
            self.maximum_candidates, int
        ):
            raise _configuration_error("maximum_candidates", "25")
        if not 1 <= self.maximum_candidates <= 50:
            raise _configuration_error("maximum_candidates", "a value from 1 through 50")

    @property
    def budget(self) -> QuotaBudget:
        return QuotaBudget(self.remaining_budget)


@dataclass(frozen=True, slots=True)
class VideoCandidateDiscoveryResult:
    """Ranked candidates and the workflow-wide preflight estimate."""

    similarity: VideoSimilarityResult
    quota: QuotaEstimate
    candidates: tuple[VideoMetadata, ...] = ()
    partial: bool = False


class VideoCandidateDiscoveryService:
    """Preflight source and bounded search reads before any provider activity."""

    def __init__(
        self,
        executor: PreflightedReadExecutor,
        config: VideoCandidateDiscoveryConfig,
        similarity_service: VideoSimilarityService | None = None,
    ) -> None:
        self._executor = executor
        self._config = config
        self._similarity_service = similarity_service or VideoSimilarityService()
        for operation in (ProviderOperation.VIDEO_METADATA, ProviderOperation.VIDEO_SEARCH):
            try:
                self._executor.configured_cost(operation)
            except ValueError as error:
                raise _configuration_error(
                    "quota_policy", f"a configured {operation.value} cost"
                ) from error

    def find(
        self, request: VideoDiscoveryRequest, *, filters: VideoSimilarityFilters | None = None
    ) -> VideoCandidateDiscoveryResult:
        """Fetch, safely project, and rank public metadata through injected seams."""

        validated = _validate_request(request)
        candidate_limit = self._config.maximum_candidates
        operations = (ProviderOperation.VIDEO_METADATA, ProviderOperation.VIDEO_SEARCH)
        if self._config.hydrate_candidates:
            operations += (ProviderOperation.VIDEO_METADATA,)
        quota = self._executor.preflight(
            operations,
            self._config.budget,
        )
        try:
            source_response = self._executor.execute_after_preflight(
                ProviderRequest(
                    operation=ProviderOperation.VIDEO_METADATA,
                    access=ProviderAccess.PUBLIC,
                    parameters={"video_id": validated.video_id},
                )
            )
            if not source_response.records:
                raise provider_failure_error(ProviderFailureKind.ENTITY_NOT_FOUND)
            source = project_video_metadata(validated.video_id, source_response.records[0])
            candidate_response = self._executor.execute_after_preflight(
                ProviderRequest(
                    operation=ProviderOperation.VIDEO_SEARCH,
                    access=ProviderAccess.PUBLIC,
                    parameters={
                        "source_video_id": validated.video_id,
                        "limit": candidate_limit,
                        "query": source.title,
                    },
                )
            )
            partial = candidate_response.partial or (
                len(candidate_response.records) > candidate_limit
            )
            candidate_response = replace(
                candidate_response, records=candidate_response.records[:candidate_limit]
            )
            if self._config.hydrate_candidates:
                ids: list[str] = []
                for item in candidate_response.records:
                    try:
                        candidate_id = VideoReference.parse(item.get("video_id")).video_id
                    except (DomainError, AttributeError):
                        continue
                    if candidate_id != validated.video_id and candidate_id not in ids:
                        ids.append(candidate_id)
                if ids:
                    candidate_response = self._executor.execute_after_preflight(
                        ProviderRequest(
                            operation=ProviderOperation.VIDEO_METADATA,
                            access=ProviderAccess.PUBLIC,
                            parameters={"video_ids": ids[:50]},
                        )
                    )
                    partial = partial or candidate_response.partial
        except ProviderFailure as error:
            raise provider_failure_error(
                error.kind, retry_after_seconds=error.retry_after_seconds
            ) from error
        except DomainError:
            raise
        except Exception as error:
            raise DomainError(
                ErrorCode.INTERNAL_ERROR,
                "The similar-video discovery request could not be completed.",
                "Retry the request later or choose another public video.",
            ) from error

        candidates = _candidate_metadata(candidate_response.records, source.video_id)
        similarity = self._similarity_service.rank(source, candidates)
        if filters is not None and filters.active:
            candidates = tuple(candidate for candidate in candidates if filters.matches(candidate))
            eligible_ids = {candidate.video_id for candidate in candidates}
            similarity = replace(
                similarity,
                matches=tuple(
                    match for match in similarity.matches if match.video_id in eligible_ids
                ),
            )
        return VideoCandidateDiscoveryResult(
            similarity=similarity, quota=quota, candidates=candidates, partial=partial
        )


def _validate_request(request: object) -> VideoDiscoveryRequest:
    if not isinstance(request, VideoDiscoveryRequest):
        raise _configuration_error("request", "a validated video discovery request")
    reference = VideoReference.parse(request.video_id)
    if (
        isinstance(request.limit, bool)
        or not isinstance(request.limit, int)
        or not 1 <= request.limit <= 50
    ):
        raise _configuration_error("limit", "a value from 1 through 50")
    return VideoDiscoveryRequest(reference=reference, limit=request.limit)


def _candidate_metadata(records: object, source_video_id: str) -> tuple[VideoMetadata, ...]:
    if not isinstance(records, tuple):
        return ()
    candidates: list[VideoMetadata] = []
    for record in records:
        if not isinstance(record, Mapping) or _is_unavailable(record):
            continue
        try:
            video_id = VideoReference.parse(record.get("video_id")).video_id
        except DomainError:
            continue
        if video_id == source_video_id:
            continue
        candidates.append(project_video_metadata(video_id, record))
    return tuple(candidates)


def _is_unavailable(record: Mapping[str, Any]) -> bool:
    return record.get("available") is False or record.get("availability") in {
        "private",
        "deleted",
        "unavailable",
    }


def _configuration_error(field: str, example: str) -> DomainError:
    return DomainError(
        ErrorCode.VALIDATION_ERROR,
        f"{field} has an invalid value.",
        f"Provide {field} as {example}.",
        {"field": field, "example": example},
    )
