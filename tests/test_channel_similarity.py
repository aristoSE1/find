import pytest

from youtube_intelligence_mcp.scoring.channel_similarity import (
    ChannelSimilarityDocument,
    rank_channel_similarity,
)


def test_ranking_uses_channel_and_upload_metadata() -> None:
    source = ChannelSimilarityDocument(
        "source", description="physics lessons", upload_metadata="quantum mechanics"
    )
    similar = ChannelSimilarityDocument(
        "similar", description="physics lessons", upload_metadata="quantum mechanics"
    )
    unrelated = ChannelSimilarityDocument("other", description="cooking recipes")
    results = rank_channel_similarity(source, [unrelated, similar])
    assert [item.channel_id for item in results] == ["similar", "other"]
    assert results[0].explanation == ("description_similarity", "upload_metadata_similarity")
    assert results[1].explanation == ("no_shared_metadata",)


def test_duplicates_source_and_ties_are_deterministic() -> None:
    source = ChannelSimilarityDocument("source", topics=("science",))
    candidates = [
        ChannelSimilarityDocument("b"),
        ChannelSimilarityDocument("a"),
        source,
        ChannelSimilarityDocument("b", topics=("science",)),
    ]
    assert rank_channel_similarity(source, candidates) == rank_channel_similarity(
        source, reversed(candidates)
    )
    assert [item.channel_id for item in rank_channel_similarity(source, candidates)] == ["a", "b"]


def test_missing_metadata_and_invalid_documents() -> None:
    result = rank_channel_similarity(
        ChannelSimilarityDocument("source"), [ChannelSimilarityDocument("empty")]
    )
    assert result[0].score == 0
    assert result[0].explanation == ("no_shared_metadata",)
    with pytest.raises(ValueError):
        rank_channel_similarity(ChannelSimilarityDocument(""), [])
    with pytest.raises(ValueError):
        rank_channel_similarity(ChannelSimilarityDocument("source"), [None])
