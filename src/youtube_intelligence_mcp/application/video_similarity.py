"""Application mapping from S3-02 metadata to offline similarity scoring."""

from __future__ import annotations

from collections.abc import Iterable
from dataclasses import dataclass

from youtube_intelligence_mcp.domain import DomainError, ErrorCode, VideoReference
from youtube_intelligence_mcp.scoring.video_similarity import (
    DEFAULT_VIDEO_SIMILARITY_WEIGHTS,
    RankedVideoSimilarity,
    VideoSimilarityDocument,
    VideoSimilarityWeights,
    rank_video_similarity,
)

from .video_metadata import VideoMetadata


@dataclass(frozen=True, slots=True)
class VideoSimilarityResult:
    """Ranked offline baseline results for one validated source video."""

    source_video_id: str
    matches: tuple[RankedVideoSimilarity, ...]


class VideoSimilarityService:
    """Map application metadata into the pure, replaceable scoring component."""

    def __init__(self, weights: VideoSimilarityWeights = DEFAULT_VIDEO_SIMILARITY_WEIGHTS) -> None:
        self._weights = weights

    def rank(
        self, source: VideoMetadata, candidates: Iterable[VideoMetadata]
    ) -> VideoSimilarityResult:
        """Exclude the source and duplicate candidates, then rank offline."""

        source_document = _document_from_metadata(source)
        candidate_documents = tuple(_document_from_metadata(candidate) for candidate in candidates)
        return VideoSimilarityResult(
            source_video_id=source_document.video_id,
            matches=rank_video_similarity(
                source_document, candidate_documents, weights=self._weights
            ),
        )


def _document_from_metadata(metadata: object) -> VideoSimilarityDocument:
    if not isinstance(metadata, VideoMetadata):
        raise _invalid_metadata()
    try:
        video_id = VideoReference.parse(metadata.video_id).video_id
    except DomainError as error:
        raise _invalid_metadata() from error
    return VideoSimilarityDocument(
        video_id=video_id,
        title=_safe_text(metadata.title),
        description=_safe_text(metadata.description),
        tags=_safe_tags(metadata.tags),
        category=_safe_text(metadata.category_id),
        channel=_safe_text(metadata.channel_title),
    )


def _safe_text(value: object) -> str:
    return value.strip() if isinstance(value, str) else ""


def _safe_tags(value: object) -> tuple[str, ...]:
    if not isinstance(value, tuple):
        return ()
    return tuple(item.strip() for item in value if isinstance(item, str) and item.strip())


def _invalid_metadata() -> DomainError:
    return DomainError(
        ErrorCode.VALIDATION_ERROR,
        "Video metadata has an invalid video ID.",
        "Read canonical public metadata before ranking videos.",
        {"field": "video_id", "accepted_format": "an 11-character YouTube video ID"},
    )
