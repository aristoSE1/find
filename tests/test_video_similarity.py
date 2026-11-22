"""Offline regression tests for the deterministic S3-03 video ranker."""

from __future__ import annotations

from math import inf

import pytest

from youtube_intelligence_mcp.application.video_metadata import VideoMetadata
from youtube_intelligence_mcp.application.video_similarity import VideoSimilarityService
from youtube_intelligence_mcp.domain import DomainError, ErrorCode
from youtube_intelligence_mcp.scoring.video_similarity import (
    VideoSimilarityDocument,
    VideoSimilarityWeights,
    rank_video_similarity,
)

SOURCE_ID = "dQw4w9WgXcQ"


def _metadata(video_id: str, **changes: object) -> VideoMetadata:
    values: dict[str, object] = {
        "video_id": video_id,
        "title": "Distributed systems patterns",
        "description": "Event pipelines and resilient services.",
        "tags": ("Python", "architecture"),
        "channel_id": "channel-id",
        "channel_title": "Engineering Studio",
        "category_id": "28",
        "duration_seconds": 120,
        "published_at": "2026-01-01T00:00:00Z",
    }
    values.update(changes)
    return VideoMetadata(**values)  # type: ignore[arg-type]


def test_ranker_uses_all_five_documented_metadata_fields() -> None:
    source = VideoSimilarityDocument(
        SOURCE_ID,
        "Distributed systems",
        "Event pipelines",
        ("Python",),
        "28",
        "Engineering Studio",
    )
    match = VideoSimilarityDocument(
        "aaaaaaaaaaa",
        "distributed SYSTEMS",
        "event pipelines",
        ("python",),
        "28",
        "engineering studio",
    )

    result = rank_video_similarity(source, (match,))

    assert result[0].video_id == "aaaaaaaaaaa"
    assert result[0].score == pytest.approx(1.0)
    assert result[0].explanation == ("title_similarity", "description_similarity")


def test_ranker_orders_score_ties_by_canonical_video_id() -> None:
    source = VideoSimilarityDocument(SOURCE_ID, title="shared topic")
    candidates = (
        VideoSimilarityDocument("zzzzzzzzzzz", title="shared topic"),
        VideoSimilarityDocument("aaaaaaaaaaa", title="shared topic"),
    )

    result = rank_video_similarity(source, candidates)

    assert [item.video_id for item in result] == ["aaaaaaaaaaa", "zzzzzzzzzzz"]


def test_ranker_excludes_source_and_selects_duplicates_independently_of_input_order() -> None:
    source = VideoSimilarityDocument(SOURCE_ID, title="shared topic")
    less_similar = VideoSimilarityDocument("aaaaaaaaaaa", title="zebra topic")
    more_similar = VideoSimilarityDocument("aaaaaaaaaaa", title="shared topic")
    candidates = (source, less_similar, more_similar)

    forward = rank_video_similarity(source, candidates)
    reversed_order = rank_video_similarity(source, tuple(reversed(candidates)))

    assert forward == reversed_order
    assert [item.video_id for item in forward] == ["aaaaaaaaaaa"]
    assert forward[0].score == pytest.approx(0.35)


def test_missing_tags_and_descriptions_reduce_evidence_without_failing() -> None:
    source = _metadata(SOURCE_ID, description="", tags=())
    candidate = _metadata("aaaaaaaaaaa", description="", tags=(), title="unrelated")

    result = VideoSimilarityService().rank(source, (candidate,))

    assert result.source_video_id == SOURCE_ID
    assert result.matches[0].score == pytest.approx(0.2)
    assert result.matches[0].explanation == ("category_similarity", "channel_similarity")


def test_ranker_uses_safe_fixed_explanation_when_no_metadata_overlaps() -> None:
    source = VideoSimilarityDocument(SOURCE_ID, title="source")
    candidate = VideoSimilarityDocument("aaaaaaaaaaa", title="candidate")

    result = rank_video_similarity(source, (candidate,))

    assert result[0].score == 0.0
    assert result[0].explanation == ("no_shared_metadata",)


@pytest.mark.parametrize(
    "weights",
    (
        {"title": -0.1},
        {"description": inf},
        {"tags": True},
        {"title": 0, "description": 0, "tags": 0, "category": 0, "channel": 0},
    ),
)
def test_weights_reject_invalid_or_non_positive_configurations(weights: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        VideoSimilarityWeights(**weights)  # type: ignore[arg-type]


def test_application_mapper_rejects_noncanonical_metadata_ids() -> None:
    source = _metadata("not-a-video-id")

    with pytest.raises(DomainError) as raised:
        VideoSimilarityService().rank(source, ())

    assert raised.value.code is ErrorCode.VALIDATION_ERROR
    assert raised.value.as_dict()["details"] == {
        "field": "video_id",
        "accepted_format": "an 11-character YouTube video ID",
    }
