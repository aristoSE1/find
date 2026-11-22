"""Bounded authorised-library recommendations with no credential exposure."""
# ruff: noqa: E501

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
    ProviderAccess,
    ProviderFailure,
    ProviderOperation,
    ProviderRequest,
    QuotaBudget,
    QuotaEstimate,
    QuotaPolicy,
    YouTubeProvider,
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
        provider: YouTubeProvider,
        quota_policy: QuotaPolicy,
        budget: int = 100,
    ) -> None:
        self._credentials, self._owner, self._provider = credentials, owner, provider
        self._quota_policy, self._budget = quota_policy, budget

    def recommend(self, topic: str, limit: int) -> RecommendationResult:
        # Deliberately precedes both the authorised-library and public candidate reads.
        require_authorization(
            self._credentials, self._owner, WorkflowCapability.AUTHORIZED_LIBRARY_READ
        )
        quota = self._quota_policy.preflight(
            (ProviderOperation.AUTHORIZED_LIBRARY, ProviderOperation.VIDEO_SEARCH),
            QuotaBudget(self._budget),
        )
        library = self._read(
            ProviderOperation.AUTHORIZED_LIBRARY, ProviderAccess.AUTHORIZED, {"limit": 25}
        )
        if not _terms(library):
            return RecommendationResult((), quota)
        candidates = self._read(
            ProviderOperation.VIDEO_SEARCH,
            ProviderAccess.PUBLIC,
            {"topic": topic, "limit": min(limit, 25)},
        )
        preferred = _terms(library)
        ranked: list[tuple[float, str, tuple[str, ...]]] = []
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
            ranked.append((float(len(overlap)), video_id, labels))
        ranked.sort(key=lambda item: (-item[0], item[1]))
        return RecommendationResult(
            tuple(
                {"video_id": video_id, "score": score, "explanation": list(labels)}
                for score, video_id, labels in ranked[:limit]
            ),
            quota,
        )

    def _read(
        self, operation: ProviderOperation, access: ProviderAccess, parameters: Mapping[str, Any]
    ):
        try:
            return self._provider.execute_read(
                ProviderRequest(operation, access, parameters)
            ).records
        except ProviderFailure as error:
            raise provider_failure_error(error.kind) from error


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
