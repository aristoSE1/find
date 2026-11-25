"""Offline integration coverage for S3-03b video candidate discovery."""

from __future__ import annotations

import pytest

from youtube_intelligence_mcp.application import (
    VideoCandidateDiscoveryConfig,
    VideoCandidateDiscoveryService,
    VideoDiscoveryService,
)
from youtube_intelligence_mcp.domain import DomainError, ErrorCode
from youtube_intelligence_mcp.domain.errors import ProviderFailureKind
from youtube_intelligence_mcp.providers import (
    FakeYouTubeProvider,
    PreflightedReadExecutor,
    ProviderFailure,
    ProviderOperation,
    ProviderResponse,
    QuotaPolicy,
    RetryExecutor,
    RetryPolicy,
)


class Clock:
    def sleep(self, seconds: float) -> None:
        del seconds


def make_service(
    provider: FakeYouTubeProvider, *, budget: int = 10
) -> VideoCandidateDiscoveryService:
    return VideoCandidateDiscoveryService(
        PreflightedReadExecutor(
            provider=provider,
            quota_policy=QuotaPolicy(
                {ProviderOperation.VIDEO_METADATA: 2, ProviderOperation.VIDEO_SEARCH: 3}
            ),
            retry_executor=RetryExecutor(RetryPolicy(1, 0, 0), Clock(), lambda delay: delay),
        ),
        VideoCandidateDiscoveryConfig(remaining_budget=budget, maximum_candidates=2),
    )


def request():
    return VideoDiscoveryService.prepare("dQw4w9WgXcQ", 10)


def test_discovery_preflights_complete_workflow_then_projects_and_ranks_candidates() -> None:
    provider = FakeYouTubeProvider(
        scripted_outcomes=[
            ProviderResponse(records=({"title": "Systems", "description": "Pipelines"},)),
            ProviderResponse(
                records=(
                    {"video_id": "aaaaaaaaaaa", "title": "systems", "description": "pipelines"},
                    {"video_id": "bbbbbbbbbbb", "availability": "private", "title": "hidden"},
                    {"video_id": "not-a-video-id", "title": "invalid"},
                )
            ),
        ]
    )

    result = make_service(provider).find(request())

    assert result.quota.estimated_units == 5
    assert [call.operation for call in provider.calls] == [
        ProviderOperation.VIDEO_METADATA,
        ProviderOperation.VIDEO_SEARCH,
    ]
    assert provider.calls[1].parameters == {
        "source_video_id": "dQw4w9WgXcQ",
        "limit": 2,
        "query": "Systems",
    }
    assert [match.video_id for match in result.similarity.matches] == ["aaaaaaaaaaa"]
    assert result.similarity.matches[0].explanation == (
        "title_similarity",
        "description_similarity",
    )


def test_empty_candidate_response_is_a_successful_empty_rank() -> None:
    provider = FakeYouTubeProvider(
        scripted_outcomes=[
            ProviderResponse(records=({"title": "Systems"},)),
            ProviderResponse(records=()),
        ]
    )

    result = make_service(provider).find(request())

    assert result.similarity.matches == ()
    assert len(provider.calls) == 2


def test_over_budget_rejects_before_source_or_candidate_provider_activity() -> None:
    provider = FakeYouTubeProvider()

    with pytest.raises(DomainError) as raised:
        make_service(provider, budget=4).find(request())

    assert raised.value.code is ErrorCode.QUOTA_EXCEEDED
    assert provider.calls == []


def test_normalized_provider_failure_is_safe_and_stops_before_candidate_search() -> None:
    provider = FakeYouTubeProvider(
        scripted_outcomes=[ProviderFailure(ProviderFailureKind.ENTITY_UNAVAILABLE)]
    )

    with pytest.raises(DomainError) as raised:
        make_service(provider).find(request())

    assert raised.value.code is ErrorCode.UNAVAILABLE
    assert len(provider.calls) == 1


def test_missing_optional_metadata_is_safe_and_malformed_candidates_are_omitted() -> None:
    provider = FakeYouTubeProvider(
        scripted_outcomes=[
            ProviderResponse(records=({"title": 12, "tags": object()},)),
            ProviderResponse(
                records=(
                    {"video_id": "aaaaaaaaaaa", "title": None, "tags": [" usable ", 2]},
                    {"video_id": None, "title": "ignored"},
                    "not-a-record",
                )
            ),
        ]
    )

    result = make_service(provider).find(request())

    assert [match.video_id for match in result.similarity.matches] == ["aaaaaaaaaaa"]
    assert result.similarity.matches[0].explanation == ("no_shared_metadata",)
