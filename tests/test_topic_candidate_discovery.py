"""Offline topic discovery tests for FR-5.1 and FR-6."""

import pytest

from youtube_intelligence_mcp.application.topic_candidate_discovery import (
    TopicCandidateDiscoveryService,
)
from youtube_intelligence_mcp.domain import DomainError
from youtube_intelligence_mcp.providers import (
    FakeYouTubeProvider,
    PreflightedReadExecutor,
    ProviderOperation,
    ProviderResponse,
    QuotaPolicy,
    RetryExecutor,
    RetryPolicy,
)


class Clock:
    def sleep(self, seconds):
        raise AssertionError("no retries expected")


def service(responses, *, budget=10, hydrate=False):
    provider = FakeYouTubeProvider(scripted_outcomes=responses)
    executor = PreflightedReadExecutor(
        provider,
        QuotaPolicy({ProviderOperation.VIDEO_SEARCH: 1, ProviderOperation.VIDEO_METADATA: 1}),
        RetryExecutor(RetryPolicy(2, 0, 0), Clock(), lambda delay: delay),
    )
    return TopicCandidateDiscoveryService(executor, budget=budget, hydrate=hydrate), provider


def test_rank_deduplicate_filter_invalid_and_preserve_partial():
    records = (
        {"video_id": "bbbbbbbbbbb", "title": "algebra"},
        {"video_id": "aaaaaaaaaaa", "title": "algebra"},
        {"video_id": "aaaaaaaaaaa", "title": "unrelated"},
        {"video_id": "ccccccccccc", "available": False},
        {"video_id": "bad"},
    )
    discover, provider = service([ProviderResponse(records, partial=True)])
    result = discover.find("algebra", 10)
    assert [item.video_id for item in result.candidates] == ["aaaaaaaaaaa", "bbbbbbbbbbb"]
    assert result.partial is True and result.quota.estimated_units == 2
    assert len(provider.calls) == 1


def test_hydration_is_one_bounded_call_and_combines_partial():
    discover, provider = service(
        [
            ProviderResponse(({"video_id": "aaaaaaaaaaa"}, {"video_id": "aaaaaaaaaaa"})),
            ProviderResponse(
                ({"video_id": "aaaaaaaaaaa", "title": "topic", "duration_seconds": 30},),
                partial=True,
            ),
        ],
        hydrate=True,
    )
    result = discover.find("topic", 10)
    assert result.candidates[0].duration_seconds == 30 and result.partial
    assert provider.calls[1].parameters == {"video_ids": ["aaaaaaaaaaa"]}
    assert result.quota.estimated_units == 4


def test_empty_search_skips_hydration():
    discover, provider = service([ProviderResponse((), partial=True)], hydrate=True)
    result = discover.find("topic")
    assert result.candidates == () and result.partial and len(provider.calls) == 1


@pytest.mark.parametrize("topic,limit", [("", 1), ("x" * 257, 1), ("valid", 0), ("valid", 51)])
def test_invalid_inputs_are_rejected_before_reads(topic, limit):
    discover, provider = service([])
    with pytest.raises(DomainError):
        discover.find(topic, limit)
    assert provider.calls == []


def test_short_retry_budget_rejects_before_any_read():
    discover, provider = service([], budget=3, hydrate=True)
    with pytest.raises(DomainError):
        discover.find("topic")
    assert provider.calls == []
