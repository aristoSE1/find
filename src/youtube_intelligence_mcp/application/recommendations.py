"""Bounded authorised-library recommendations with no credential exposure.

Preferences come only from supplied authorised-library metadata (liked videos,
subscriptions and playlist items). They are not watch history.
"""

from __future__ import annotations

import re
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from youtube_intelligence_mcp.credentials import (
    CredentialStore,
    WorkflowCapability,
    require_authorization,
)
from youtube_intelligence_mcp.domain.channel_references import CHANNEL_ID
from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode, provider_failure_error
from youtube_intelligence_mcp.providers import (
    PreflightedReadExecutor,
    ProviderAccess,
    ProviderFailure,
    ProviderOperation,
    ProviderRequest,
    ProviderResponse,
    QuotaBudget,
    QuotaEstimate,
)
from youtube_intelligence_mcp.scoring.preference_scoring import (
    DEFAULT_PREFERENCE_WEIGHTS,
    PreferenceWeights,
    ScoredCandidate,
    build_profile,
    score_candidates,
    topic_tokens,
)

from .playlist_writes import AuthenticatedOwnerContext

_VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")
LIBRARY_SAMPLE = 25
CANDIDATE_POOL = 25
MAX_EXCLUDED_VIDEOS = 200
MAX_EXCLUDED_CHANNELS = 50
EMPTY_MESSAGES: dict[str, str] = {
    "no_usable_library_signals": (
        "The supplied library metadata has no usable titles, tags, channels or categories, "
        "so no preference profile could be built. Like, subscribe or save videos to a "
        "playlist, then try again."
    ),
    "no_matching_candidates": (
        "No eligible candidate matched the library preferences after exclusions. "
        "Try a broader topic or fewer exclusions."
    ),
}


@dataclass(frozen=True, slots=True)
class RecommendationResult:
    items: tuple[dict[str, object], ...]
    quota: QuotaEstimate
    empty_reason: str | None = None
    partial_sources: tuple[str, ...] = ()

    @property
    def partial(self) -> bool:
        """Report whether any bounded provider stage has more results."""
        return bool(self.partial_sources)

    @property
    def library_partial(self) -> bool:
        """Compatibility view of the authorized-library truncation flag."""
        return "authorized_library" in self.partial_sources


def _exclusions(
    values: object, *, field: str, pattern: re.Pattern[str], maximum: int, example: str
) -> frozenset[str]:
    """Validate optional exclusion IDs before any authorisation or provider activity."""

    def error() -> DomainError:
        return DomainError(
            ErrorCode.VALIDATION_ERROR,
            f"{field} has an invalid value.",
            f"Provide {field} as a list of at most {maximum} canonical IDs such as {example}.",
            {"field": field, "example": example},
        )

    if values is None:
        return frozenset()
    if not isinstance(values, (list, tuple)) or len(values) > maximum:
        raise error()
    if not all(isinstance(value, str) and pattern.fullmatch(value) for value in values):
        raise error()
    return frozenset(values)


class PreferenceRecommendationService:
    """Authorise first, then read bounded local preferences and public candidates."""

    def __init__(
        self,
        credentials: CredentialStore,
        owner: AuthenticatedOwnerContext,
        executor: PreflightedReadExecutor,
        budget: int = 100,
        *,
        now: Callable[[], datetime] | None = None,
        weights: PreferenceWeights = DEFAULT_PREFERENCE_WEIGHTS,
    ) -> None:
        self._credentials, self._owner = credentials, owner
        self._executor, self._budget = executor, budget
        self._now = now or (lambda: datetime.now(UTC))
        self._weights = weights

    def recommend(
        self,
        topic: str,
        limit: int,
        *,
        exclude_video_ids: object = None,
        exclude_channel_ids: object = None,
    ) -> RecommendationResult:
        excluded_videos = _exclusions(
            exclude_video_ids,
            field="exclude_video_ids",
            pattern=_VIDEO_ID,
            maximum=MAX_EXCLUDED_VIDEOS,
            example="dQw4w9WgXcQ",
        )
        excluded_channels = _exclusions(
            exclude_channel_ids,
            field="exclude_channel_ids",
            pattern=CHANNEL_ID,
            maximum=MAX_EXCLUDED_CHANNELS,
            example="UC" + "x" * 22,
        )
        # Deliberately precedes both the authorised-library and public candidate reads.
        require_authorization(
            self._credentials, self._owner, WorkflowCapability.AUTHORIZED_LIBRARY_READ
        )
        quota = self._executor.preflight(
            (ProviderOperation.AUTHORIZED_LIBRARY, ProviderOperation.VIDEO_SEARCH),
            QuotaBudget(self._budget),
        )
        library = self._read(ProviderOperation.AUTHORIZED_LIBRARY, {"limit": LIBRARY_SAMPLE})
        profile = build_profile(library.records)
        if not profile.usable:
            sources = ("authorized_library",) if library.partial else ()
            return RecommendationResult((), quota, "no_usable_library_signals", sources)
        candidates = self._read(
            ProviderOperation.VIDEO_SEARCH, {"topic": topic, "limit": CANDIDATE_POOL}
        )
        eligible: list[tuple[str, Mapping[str, Any]]] = []
        for record in candidates.records:
            if not isinstance(record, Mapping) or record.get("available") is False:
                continue
            video_id = record.get("video_id")
            if not isinstance(video_id, str) or _VIDEO_ID.fullmatch(video_id) is None:
                continue
            # Exclusions apply before ranking and the limit, so they never shrink the result.
            if video_id in excluded_videos or record.get("channel_id") in excluded_channels:
                continue
            eligible.append((video_id, record))
        best: dict[str, ScoredCandidate] = {}
        for item in score_candidates(
            profile,
            eligible,
            topic_tokens=topic_tokens(topic),
            reference=self._now(),
            weights=self._weights,
        ):
            current = best.get(item.video_id)
            if current is None or _duplicate_key(item) < _duplicate_key(current):
                best[item.video_id] = item
        ordered = sorted(best.values(), key=lambda item: (-item.score, item.video_id))
        items = tuple(
            {
                "video_id": item.video_id,
                "score": item.score,
                "explanation": list(item.explanation),
                "library_sources": list(item.library_sources),
            }
            for item in ordered[:limit]
        )
        partial_sources = tuple(
            label
            for label, truncated in (
                ("authorized_library", library.partial),
                ("public_candidates", candidates.partial),
            )
            if truncated
        )
        return RecommendationResult(
            items, quota, None if items else "no_matching_candidates", partial_sources
        )

    def _read(
        self, operation: ProviderOperation, parameters: Mapping[str, Any]
    ) -> ProviderResponse:
        try:
            return self._executor.execute_after_preflight(
                ProviderRequest(
                    operation,
                    (
                        ProviderAccess.AUTHORIZED
                        if operation is ProviderOperation.AUTHORIZED_LIBRARY
                        else ProviderAccess.PUBLIC
                    ),
                    parameters,
                )
            )
        except ProviderFailure as error:
            raise provider_failure_error(
                error.kind, retry_after_seconds=error.retry_after_seconds
            ) from error


def _duplicate_key(item: ScoredCandidate) -> tuple[float, tuple[str, ...], tuple[str, ...]]:
    """Order-independent choice between duplicate records for one video ID."""

    return (-item.score, item.explanation, item.library_sources)
