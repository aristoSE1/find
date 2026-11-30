"""Quota-preflighted topic discovery for offline playlist planning."""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from typing import Any

from youtube_intelligence_mcp.domain import DomainError, VideoReference
from youtube_intelligence_mcp.domain.contracts import validate_integer, validate_text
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

from .playlist_planning import PlaylistCandidate
from .video_metadata import project_video_metadata

_WORDS = re.compile(r"[^\W_]+", re.UNICODE)


@dataclass(frozen=True, slots=True)
class TopicDiscoveryResult:
    candidates: tuple[PlaylistCandidate, ...]
    quota: QuotaEstimate
    partial: bool


class TopicCandidateDiscoveryService:
    """Discover bounded public candidates with an injectable preflighted executor."""

    def __init__(self, executor: PreflightedReadExecutor, *, budget: int, hydrate: bool = False):
        self._executor = executor
        self._budget = QuotaBudget(budget)
        if not isinstance(hydrate, bool):
            raise ValueError("hydrate must be a boolean")
        self._hydrate = hydrate

    def find(self, topic: object, limit: object = 25) -> TopicDiscoveryResult:
        topic = validate_text(topic, field="topic", max_length=256)
        limit = validate_integer(limit, field="limit", minimum=1, maximum=50, example="25")
        operations = (ProviderOperation.VIDEO_SEARCH,)
        if self._hydrate:
            operations += (ProviderOperation.VIDEO_METADATA,)
        quota = self._executor.preflight(operations, self._budget)
        try:
            page = self._executor.execute_after_preflight(
                ProviderRequest(
                    ProviderOperation.VIDEO_SEARCH,
                    ProviderAccess.PUBLIC,
                    {"query": topic, "limit": limit},
                )
            )
            partial = page.partial
            ids: list[str] = []
            for record in page.records[:limit]:
                try:
                    value = VideoReference.parse(record.get("video_id")).video_id
                except (AttributeError, DomainError):
                    continue
                if record.get("video_id") != value or _unavailable(record):
                    continue
                if value not in ids:
                    ids.append(value)
            records = page.records[:limit]
            if self._hydrate and ids:
                hydrated = self._executor.execute_after_preflight(
                    ProviderRequest(
                        ProviderOperation.VIDEO_METADATA,
                        ProviderAccess.PUBLIC,
                        {"video_ids": ids},
                    )
                )
                partial = partial or hydrated.partial
                records = hydrated.records
        except ProviderFailure as error:
            raise provider_failure_error(
                error.kind, retry_after_seconds=error.retry_after_seconds
            ) from error

        topic_words = _tokens(topic)
        selected: dict[str, PlaylistCandidate] = {}
        for record in records:
            if not isinstance(record, dict) or _unavailable(record):
                continue
            try:
                video_id = VideoReference.parse(record.get("video_id")).video_id
            except DomainError:
                continue
            if record.get("video_id") != video_id or video_id not in ids:
                continue
            metadata = project_video_metadata(video_id, record)
            terms = _tokens(" ".join((metadata.title, metadata.description, *metadata.tags)))
            score = len(topic_words & terms) / len(topic_words) if topic_words else 0.0
            candidate = PlaylistCandidate(
                video_id, metadata.duration_seconds, score, metadata.language
            )
            old = selected.get(video_id)
            if old is None or _choice(candidate) < _choice(old):
                selected[video_id] = candidate
        return TopicDiscoveryResult(
            tuple(sorted(selected.values(), key=lambda item: (-item.relevance, item.video_id))),
            quota,
            partial,
        )


def _tokens(value: str) -> set[str]:
    return set(_WORDS.findall(unicodedata.normalize("NFKC", value).casefold()))


def _unavailable(record: dict[str, Any]) -> bool:
    return record.get("available") is False or record.get("availability") in (
        "private",
        "deleted",
        "unavailable",
    )


def _choice(item: PlaylistCandidate) -> tuple[float, int, str]:
    return (
        -item.relevance,
        item.duration_seconds if item.duration_seconds is not None else -1,
        item.language or "",
    )
