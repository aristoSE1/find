"""Deterministic, provider-free metadata similarity scoring for S3-03."""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from math import isfinite, log, sqrt
from typing import Final

_FIELD_NAMES: Final = ("title", "description", "tags", "category", "channel")
_EXPLANATION_LABELS: Final = {
    "title": "title_similarity",
    "description": "description_similarity",
    "tags": "tag_similarity",
    "category": "category_similarity",
    "channel": "channel_similarity",
}
_TOKEN_PATTERN: Final = re.compile(r"[^\W_]+", re.UNICODE)


@dataclass(frozen=True, slots=True)
class VideoSimilarityWeights:
    """Validated metadata-field weights for the similarity baseline.

    The default weights sum to one. Custom weights may use any finite,
    non-negative scale as long as at least one field is positive.
    """

    title: float = 0.35
    description: float = 0.25
    tags: float = 0.20
    category: float = 0.10
    channel: float = 0.10

    def __post_init__(self) -> None:
        values = self.values
        for name, value in zip(_FIELD_NAMES, values, strict=True):
            if isinstance(value, bool) or not isinstance(value, (int, float)):
                raise ValueError(f"{name} weight must be a finite non-negative number.")
            if not isfinite(float(value)) or value < 0:
                raise ValueError(f"{name} weight must be a finite non-negative number.")
        if sum(values) <= 0:
            raise ValueError("At least one similarity weight must be positive.")

    @property
    def values(self) -> tuple[float, float, float, float, float]:
        """Return weights in the stable metadata-field order."""

        return (self.title, self.description, self.tags, self.category, self.channel)


DEFAULT_VIDEO_SIMILARITY_WEIGHTS: Final = VideoSimilarityWeights()


@dataclass(frozen=True, slots=True)
class VideoSimilarityDocument:
    """The provider-free metadata projection accepted by the scorer."""

    video_id: str
    title: str = ""
    description: str = ""
    tags: tuple[str, ...] = ()
    category: str = ""
    channel: str = ""


@dataclass(frozen=True, slots=True)
class RankedVideoSimilarity:
    """One deterministic similarity result without untrusted text."""

    video_id: str
    score: float
    explanation: tuple[str, ...]


def rank_video_similarity(
    source: VideoSimilarityDocument,
    candidates: Iterable[VideoSimilarityDocument],
    *,
    weights: VideoSimilarityWeights = DEFAULT_VIDEO_SIMILARITY_WEIGHTS,
) -> tuple[RankedVideoSimilarity, ...]:
    """Rank unique non-source candidates by weighted TF-IDF cosine similarity.

    Candidate duplicate selection is input-order independent: after source removal,
    the scorer chooses the lexicographically smallest normalized metadata signature
    for each canonical ID. Ties sort by canonical video ID.
    """

    _validate_document(source)
    if not isinstance(weights, VideoSimilarityWeights):
        raise ValueError("weights must be VideoSimilarityWeights.")

    selected_candidates = _unique_non_source_candidates(source.video_id, candidates)
    if not selected_candidates:
        return ()

    corpus = (source, *selected_candidates)
    field_vectors = {
        field: _tf_idf_vectors([_tokens_for(document, field) for document in corpus])
        for field in _FIELD_NAMES
    }
    weight_total = sum(weights.values)
    source_index = 0
    ranked: list[RankedVideoSimilarity] = []
    for candidate_index, candidate in enumerate(selected_candidates, start=1):
        contributions = tuple(
            weight
            * _cosine(
                field_vectors[field][source_index], field_vectors[field][candidate_index]
            )
            for field, weight in zip(_FIELD_NAMES, weights.values, strict=True)
        )
        score = sum(contributions) / weight_total
        ranked.append(
            RankedVideoSimilarity(
                video_id=candidate.video_id,
                score=score,
                explanation=_explanation(contributions),
            )
        )
    return tuple(sorted(ranked, key=lambda result: (-result.score, result.video_id)))


def _validate_document(document: object) -> None:
    if not isinstance(document, VideoSimilarityDocument):
        raise ValueError("source and candidates must be VideoSimilarityDocument instances.")
    if not isinstance(document.video_id, str) or not document.video_id:
        raise ValueError("video_id must be a non-empty string.")


def _unique_non_source_candidates(
    source_video_id: str, candidates: Iterable[VideoSimilarityDocument]
) -> tuple[VideoSimilarityDocument, ...]:
    normalized_candidates: list[VideoSimilarityDocument] = []
    for candidate in candidates:
        _validate_document(candidate)
        if candidate.video_id != source_video_id:
            normalized_candidates.append(candidate)

    unique: dict[str, VideoSimilarityDocument] = {}
    for candidate in sorted(normalized_candidates, key=_document_sort_key):
        unique.setdefault(candidate.video_id, candidate)
    return tuple(unique[video_id] for video_id in sorted(unique))


def _document_sort_key(document: VideoSimilarityDocument) -> tuple[str, tuple[str, ...]]:
    return (document.video_id, tuple(_normalized_field(document, field) for field in _FIELD_NAMES))


def _normalized_field(document: VideoSimilarityDocument, field: str) -> str:
    if field == "tags":
        values: Sequence[object] = document.tags if isinstance(document.tags, tuple) else ()
        return " ".join(_safe_text(value) for value in values)
    return _safe_text(getattr(document, field))


def _safe_text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _tokens_for(document: VideoSimilarityDocument, field: str) -> tuple[str, ...]:
    text = unicodedata.normalize("NFKC", _normalized_field(document, field)).casefold()
    return tuple(_TOKEN_PATTERN.findall(text))


def _tf_idf_vectors(documents: Sequence[tuple[str, ...]]) -> tuple[dict[str, float], ...]:
    document_frequency: Counter[str] = Counter()
    term_frequencies = [Counter(document) for document in documents]
    for frequencies in term_frequencies:
        document_frequency.update(frequencies.keys())

    document_count = len(documents)
    return tuple(
        {
            term: count * (log((document_count + 1) / (document_frequency[term] + 1)) + 1)
            for term, count in frequencies.items()
        }
        for frequencies in term_frequencies
    )


def _cosine(left: dict[str, float], right: dict[str, float]) -> float:
    if not left or not right:
        return 0.0
    numerator = sum(value * right.get(term, 0.0) for term, value in left.items())
    left_norm = sqrt(sum(value * value for value in left.values()))
    right_norm = sqrt(sum(value * value for value in right.values()))
    if left_norm == 0 or right_norm == 0:
        return 0.0
    return numerator / (left_norm * right_norm)


def _explanation(contributions: tuple[float, ...]) -> tuple[str, ...]:
    labelled = [
        (contribution, field_index, _EXPLANATION_LABELS[field])
        for field_index, (field, contribution) in enumerate(
            zip(_FIELD_NAMES, contributions, strict=True)
        )
        if contribution > 0
    ]
    if not labelled:
        return ("no_shared_metadata",)
    labelled.sort(key=lambda item: (-item[0], item[1]))
    return tuple(item[2] for item in labelled[:2])
