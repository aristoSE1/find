"""Bounded authorised-library recommendations with no credential exposure."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Any

from youtube_intelligence_mcp.credentials import (
    CredentialStore,
    WorkflowCapability,
    require_authorization,
)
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

from .playlist_writes import AuthenticatedOwnerContext

_VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{11}")


@dataclass(frozen=True, slots=True)
class RecommendationResult:
    items: tuple[dict[str, object], ...]
    quota: QuotaEstimate


class PreferenceRecommendationService:
    """Authorise first, then read bounded local preferences and public candidates."""

    def __init__(
        self,
        credentials: CredentialStore,
        owner: AuthenticatedOwnerContext,
        executor: PreflightedReadExecutor,
        budget: int = 100,
    ) -> None:
        self._credentials, self._owner = credentials, owner
        self._executor, self._budget = executor, budget

    def recommend(self, topic: str, limit: int) -> RecommendationResult:
        # Deliberately precedes both the authorised-library and public candidate reads.
        require_authorization(
            self._credentials, self._owner, WorkflowCapability.AUTHORIZED_LIBRARY_READ
        )
        quota = self._executor.preflight(
            (ProviderOperation.AUTHORIZED_LIBRARY, ProviderOperation.VIDEO_SEARCH)
            * self._executor.max_attempts,
            QuotaBudget(self._budget),
        )
        library = self._read(ProviderOperation.AUTHORIZED_LIBRARY, {"limit": 25})
        if not _terms(library):
            return RecommendationResult((), quota)
        candidates = self._read(
            ProviderOperation.VIDEO_SEARCH, {"topic": topic, "limit": min(limit, 25)}
        )
        preferred = _terms(library)
        ranked: dict[str, tuple[float, tuple[str, ...]]] = {}
        for record in candidates:
            if not isinstance(record, Mapping) or record.get("available") is False:
                continue
            video_id = record.get("video_id")
            if not isinstance(video_id, str) or _VIDEO_ID.fullmatch(video_id) is None:
                continue
            overlap = preferred.intersection(_terms((record,)))
            if not overlap:
                continue
            labels = (
                ("library_preference_match", "topic_match")
                if _topic_terms(topic).intersection(_terms((record,)))
                else ("library_preference_match",)
            )
            score = float(len(overlap))
            existing = ranked.get(video_id)
            if (
                existing is None
                or score > existing[0]
                or (score == existing[0] and labels < existing[1])
            ):
                ranked[video_id] = (score, labels)
        ordered = sorted(
            ((score, video_id, labels) for video_id, (score, labels) in ranked.items()),
            key=lambda item: (-item[0], item[1]),
        )
        return RecommendationResult(
            tuple(
                {"video_id": video_id, "score": score, "explanation": list(labels)}
                for score, video_id, labels in ordered[:limit]
            ),
            quota,
        )

    def _read(
        self, operation: ProviderOperation, parameters: Mapping[str, Any]
    ) -> tuple[Mapping[str, Any], ...]:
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
            ).records
        except ProviderFailure as error:
            raise provider_failure_error(
                error.kind, retry_after_seconds=error.retry_after_seconds
            ) from error


def _terms(records: tuple[Mapping[str, Any], ...] | tuple[object, ...]) -> set[str]:
    values: set[str] = set()
    for record in records:
        if not isinstance(record, Mapping):
            continue
        for key in ("title", "description", "category_id", "channel_title"):
            value = record.get(key)
            if isinstance(value, str):
                values.update(re.findall(r"[A-Za-z0-9]+", value.casefold()))
        tags = record.get("tags")
        if isinstance(tags, (tuple, list)):
            for tag in tags:
                if isinstance(tag, str):
                    values.update(re.findall(r"[A-Za-z0-9]+", tag.casefold()))
    return values


def _topic_terms(topic: str) -> set[str]:
    return set(re.findall(r"[A-Za-z0-9]+", topic.casefold()))
