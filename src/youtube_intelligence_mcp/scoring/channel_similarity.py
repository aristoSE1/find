"""Offline channel similarity over prepared public metadata."""

from collections.abc import Iterable
from dataclasses import dataclass

from youtube_intelligence_mcp.scoring.video_similarity import (
    VideoSimilarityDocument,
    VideoSimilarityWeights,
    rank_video_similarity,
)


@dataclass(frozen=True, slots=True)
class ChannelSimilarityDocument:
    """Profile and aggregated metadata from a bounded sample of uploads."""

    channel_id: str
    title: str = ""
    description: str = ""
    topics: tuple[str, ...] = ()
    categories: str = ""
    upload_metadata: str = ""


@dataclass(frozen=True, slots=True)
class RankedChannelSimilarity:
    channel_id: str
    score: float
    explanation: tuple[str, ...]


# Field positions correspond to the existing provider-free TF-IDF scorer.
_CHANNEL_WEIGHTS = VideoSimilarityWeights(
    title=0.15, description=0.25, tags=0.20, category=0.15, channel=0.25
)
_LABELS = {
    "title_similarity": "title_similarity",
    "description_similarity": "description_similarity",
    "tag_similarity": "topic_similarity",
    "category_similarity": "category_similarity",
    "channel_similarity": "upload_metadata_similarity",
    "no_shared_metadata": "no_shared_metadata",
}


def _project(document: ChannelSimilarityDocument) -> VideoSimilarityDocument:
    if not isinstance(document, ChannelSimilarityDocument):
        raise ValueError("source and candidates must be ChannelSimilarityDocument instances.")
    return VideoSimilarityDocument(
        video_id=document.channel_id,
        title=document.title,
        description=document.description,
        tags=document.topics,
        category=document.categories,
        channel=document.upload_metadata,
    )


def rank_channel_similarity(
    source: ChannelSimilarityDocument, candidates: Iterable[ChannelSimilarityDocument]
) -> tuple[RankedChannelSimilarity, ...]:
    """Rank unique candidate channels using weighted metadata cosine similarity."""

    ranked = rank_video_similarity(
        _project(source),
        (_project(candidate) for candidate in candidates),
        weights=_CHANNEL_WEIGHTS,
    )
    return tuple(
        RankedChannelSimilarity(
            channel_id=result.video_id,
            score=result.score,
            explanation=tuple(_LABELS[label] for label in result.explanation),
        )
        for result in ranked
    )
