"""Replaceable similarity and recommendation scoring implementations."""

from .video_similarity import (
    DEFAULT_VIDEO_SIMILARITY_WEIGHTS,
    RankedVideoSimilarity,
    VideoSimilarityDocument,
    VideoSimilarityWeights,
    rank_video_similarity,
)

__all__ = [
    "DEFAULT_VIDEO_SIMILARITY_WEIGHTS",
    "RankedVideoSimilarity",
    "VideoSimilarityDocument",
    "VideoSimilarityWeights",
    "rank_video_similarity",
]

