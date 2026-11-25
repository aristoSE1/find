"""Deterministic FR-3.3 preference scoring over supplied authorised-library metadata.

The profile is built only from records returned by the authorised library read
(liked videos, subscriptions and playlist items). It is not watch history.
All inputs are untrusted provider data: malformed values count as missing.
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from math import log, sqrt
from statistics import median
from typing import Any, Final

from youtube_intelligence_mcp.domain.channel_references import CHANNEL_ID

_TOKEN: Final = re.compile(r"[^\W_]+", re.UNICODE)
_CATEGORY: Final = re.compile(r"[0-9]{1,4}")
_CONTENT_FIELDS: Final = ("title", "description", "channel_title")
RECENCY_WINDOW_DAYS: Final = 365

# Fixed explanation labels, in reporting order.
EXPLANATION_LABELS: Final = (
    "content_similarity",
    "channel_preference",
    "category_preference",
    "recency",
    "duration_preference",
    "topic_match",
)
LIBRARY_SOURCE_LABELS: Final = ("liked_videos", "playlists", "subscriptions")


@dataclass(frozen=True, slots=True)
class PreferenceWeights:
    """Signal weights for the combined score; they must sum to 1."""

    content: float = 0.45
    channel: float = 0.20
    category: float = 0.15
    recency: float = 0.10
    duration: float = 0.10

    def as_tuple(self) -> tuple[float, float, float, float, float]:
        return (self.content, self.channel, self.category, self.recency, self.duration)


DEFAULT_PREFERENCE_WEIGHTS: Final = PreferenceWeights()


@dataclass(frozen=True, slots=True)
class PreferenceProfile:
    """Aggregated, local-only summary of supplied library metadata."""

    content_tokens: tuple[str, ...]
    channel_counts: Mapping[str, int]
    category_counts: Mapping[str, int]
    median_duration_seconds: float | None
    source_tokens: Mapping[str, frozenset[str]]
    source_channels: Mapping[str, frozenset[str]]
    source_categories: Mapping[str, frozenset[str]]

    @property
    def usable(self) -> bool:
        """True when any content, channel or category preference evidence exists."""

        return bool(self.content_tokens or self.channel_counts or self.category_counts)


@dataclass(frozen=True, slots=True)
class ScoredCandidate:
    video_id: str
    score: float
    explanation: tuple[str, ...]
    library_sources: tuple[str, ...]


def tokens(record: Mapping[str, Any]) -> tuple[str, ...]:
    parts = [record.get(field) for field in _CONTENT_FIELDS]
    tags = record.get("tags")
    if isinstance(tags, (list, tuple)):
        parts.extend(tags)
    text = " ".join(part for part in parts if isinstance(part, str))
    return tuple(_TOKEN.findall(unicodedata.normalize("NFKC", text).casefold()))


def _channel(record: Mapping[str, Any]) -> str | None:
    value = record.get("channel_id")
    return value if isinstance(value, str) and CHANNEL_ID.fullmatch(value) else None


def _category(record: Mapping[str, Any]) -> str | None:
    value = record.get("category_id")
    return value if isinstance(value, str) and _CATEGORY.fullmatch(value) else None


def _duration(record: Mapping[str, Any]) -> int | None:
    value = record.get("duration_seconds")
    if isinstance(value, bool) or not isinstance(value, int) or value <= 0:
        return None
    return value


def _published(record: Mapping[str, Any]) -> datetime | None:
    value = record.get("published_at")
    if not isinstance(value, str) or len(value) > 40:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=UTC)


def _source(record: Mapping[str, Any]) -> str | None:
    value = record.get("source")
    return value if value in LIBRARY_SOURCE_LABELS else None


def build_profile(records: Iterable[object]) -> PreferenceProfile:
    """Summarise library records; malformed records and fields are ignored."""

    content: list[str] = []
    channels: Counter[str] = Counter()
    categories: Counter[str] = Counter()
    durations: list[int] = []
    by_source: dict[str, tuple[set[str], set[str], set[str]]] = {}
    for record in records:
        if not isinstance(record, Mapping):
            continue
        record_tokens = tokens(record)
        channel, category, duration = _channel(record), _category(record), _duration(record)
        content.extend(record_tokens)
        if channel:
            channels[channel] += 1
        if category:
            categories[category] += 1
        if duration:
            durations.append(duration)
        source = _source(record)
        if source:
            bucket = by_source.setdefault(source, (set(), set(), set()))
            bucket[0].update(record_tokens)
            if channel:
                bucket[1].add(channel)
            if category:
                bucket[2].add(category)
    return PreferenceProfile(
        content_tokens=tuple(content),
        channel_counts=dict(channels),
        category_counts=dict(categories),
        median_duration_seconds=float(median(durations)) if durations else None,
        source_tokens={key: frozenset(value[0]) for key, value in by_source.items()},
        source_channels={key: frozenset(value[1]) for key, value in by_source.items()},
        source_categories={key: frozenset(value[2]) for key, value in by_source.items()},
    )


def _tf_idf(documents: Sequence[tuple[str, ...]]) -> list[dict[str, float]]:
    frequency: Counter[str] = Counter()
    counts = [Counter(document) for document in documents]
    for item in counts:
        frequency.update(item.keys())
    total = len(documents)
    return [
        {term: n * (log((total + 1) / (frequency[term] + 1)) + 1) for term, n in item.items()}
        for item in counts
    ]


def _cosine(left: Mapping[str, float], right: Mapping[str, float]) -> float:
    numerator = sum(value * right.get(term, 0.0) for term, value in left.items())
    norms = sqrt(sum(v * v for v in left.values())) * sqrt(sum(v * v for v in right.values()))
    return numerator / norms if norms else 0.0


def _share(counts: Mapping[str, int], key: str | None) -> float:
    if not key or key not in counts:
        return 0.0
    return counts[key] / max(counts.values())


def score_candidates(
    profile: PreferenceProfile,
    candidates: Sequence[tuple[str, Mapping[str, Any]]],
    *,
    topic_tokens: frozenset[str],
    reference: datetime,
    weights: PreferenceWeights = DEFAULT_PREFERENCE_WEIGHTS,
) -> list[ScoredCandidate]:
    """Score each (video_id, record) pair; candidates without preference evidence are dropped.

    A candidate needs content, channel or category evidence. Recency and duration
    only adjust the score of a candidate that already matches a preference.
    """

    if round(sum(weights.as_tuple()), 9) != 1.0:
        raise ValueError("preference weights must sum to 1")
    candidate_tokens = [tokens(record) for _, record in candidates]
    vectors = _tf_idf([profile.content_tokens, *candidate_tokens])
    scored: list[ScoredCandidate] = []
    for (video_id, record), words, vector in zip(
        candidates, candidate_tokens, vectors[1:], strict=True
    ):
        channel, category = _channel(record), _category(record)
        published, duration = _published(record), _duration(record)
        signals = (
            _cosine(vectors[0], vector) if profile.content_tokens else 0.0,
            _share(profile.channel_counts, channel),
            _share(profile.category_counts, category),
            (
                max(0.0, 1 - max(0, (reference - published).days) / RECENCY_WINDOW_DAYS)
                if published
                else 0.0
            ),
            (
                min(duration, profile.median_duration_seconds)
                / max(duration, profile.median_duration_seconds)
                if duration and profile.median_duration_seconds
                else 0.0
            ),
        )
        if not any(signals[:3]):
            continue
        labels = [
            label for label, value in zip(EXPLANATION_LABELS, signals, strict=False) if value > 0
        ]
        word_set = frozenset(words)
        if topic_tokens & word_set:
            labels.append("topic_match")
        sources = sorted(
            source
            for source in profile.source_tokens
            if (profile.source_tokens[source] & word_set)
            or (channel and channel in profile.source_channels[source])
            or (category and category in profile.source_categories[source])
        )
        score = round(sum(w * s for w, s in zip(weights.as_tuple(), signals, strict=True)), 6)
        scored.append(ScoredCandidate(video_id, score, tuple(labels), tuple(sources)))
    return scored


def topic_tokens(topic: str) -> frozenset[str]:
    return frozenset(_TOKEN.findall(unicodedata.normalize("NFKC", topic).casefold()))
