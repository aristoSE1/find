"""Bounded authorized metadata hydration through the real adapter and fake HTTP."""

import pytest

from youtube_intelligence_mcp.application.authorized_engagement import AuthorizedEngagementService
from youtube_intelligence_mcp.application.library_hydration import (
    hydrate_library_records,
    planned_library_operations,
)
from youtube_intelligence_mcp.application.recommendations import PreferenceRecommendationService
from youtube_intelligence_mcp.credentials import (
    AuthorizationState,
    CredentialAuthorization,
    FakeCredentialStore,
    OAuthScope,
)
from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode
from youtube_intelligence_mcp.domain.owner import AuthenticatedOwnerContext
from youtube_intelligence_mcp.providers import (
    FakeYouTubeProvider,
    PreflightedReadExecutor,
    ProviderOperation,
    ProviderResponse,
    QuotaPolicy,
    RetryExecutor,
    RetryPolicy,
)
from youtube_intelligence_mcp.providers.authorized_youtube import (
    AuthorizedYouTubeProvider,
    ReadProviderRouter,
)


class Clock:
    def sleep(self, seconds):
        pass


class HTTP:
    def __init__(self):
        self.calls = []

    def request(self, method, path, *, params=None, body=None):
        self.calls.append((path, params))
        if path.endswith("/videos") and "myRating" in params:
            return {"items": [{"id": "aaaaaaaaaaa", "snippet": {"title": "systems"}}]}
        if path.endswith("/videos"):
            return {
                "items": [
                    {
                        "id": "aaaaaaaaaaa",
                        "snippet": {
                            "title": "systems",
                            "channelId": "UC" + "a" * 22,
                            "categoryId": "27",
                            "publishedAt": "2025-01-01T00:00:00Z",
                        },
                        "contentDetails": {"duration": "PT5M"},
                    }
                ]
            }
        if path.endswith("/subscriptions"):
            return {"items": []}
        if path.endswith("/playlists"):
            return {"items": [{"id": "playlist"}]}
        return {
            "items": [
                {
                    "snippet": {
                        "title": "old",
                        "publishedAt": "2026-02-01T00:00:00Z",
                        "resourceId": {"videoId": "bbbbbbbbbbb"},
                    }
                }
            ]
        }


def make(budget=100):
    owner = AuthenticatedOwnerContext("owner")
    credentials = FakeCredentialStore(
        {
            "owner": CredentialAuthorization(
                AuthorizationState.ACTIVE, frozenset({OAuthScope.YOUTUBE_READONLY})
            )
        }
    )
    http = HTTP()
    public = FakeYouTubeProvider(
        [ProviderResponse(({"video_id": "ccccccccccc", "title": "systems"},))]
    )
    provider = ReadProviderRouter(AuthorizedYouTubeProvider(http, owner.value), public)
    costs = {operation: 1 for operation in ProviderOperation}
    executor = PreflightedReadExecutor(
        provider, QuotaPolicy(costs), RetryExecutor(RetryPolicy(1, 0, 0), Clock(), lambda d: d)
    )
    return owner, credentials, http, public, executor, budget


def test_plan_batch_bound_and_liked_only():
    assert planned_library_operations(None, 25, True) == (
        ProviderOperation.AUTHORIZED_LIBRARY,
        ProviderOperation.AUTHORIZED_VIDEO_METADATA,
    )
    assert (
        planned_library_operations(2, 50, True).count(ProviderOperation.AUTHORIZED_VIDEO_METADATA)
        == 3
    )


def test_engagement_hydrates_in_one_batch_and_preserves_addition_basis():
    owner, credentials, http, _, executor, budget = make()
    result = AuthorizedEngagementService(
        credentials, owner, executor, budget, hydrate_library=True
    ).analyze(limit=25, max_playlists=1, time_basis="playlist_added_at")
    assert len(http.calls) == 5
    assert http.calls[-1][1]["id"] == "aaaaaaaaaaa,bbbbbbbbbbb"
    assert result.partial is True
    assert result.analysis.duration.total_seconds == 300
    assert result.analysis.trends.dated_records == 1
    assert result.analysis.trends.missing_date_records == 1


def test_recommendation_hydration_preflight_and_source_provenance():
    owner, credentials, http, public, executor, _ = make()
    with pytest.raises(DomainError) as error:
        PreferenceRecommendationService(
            credentials, owner, executor, 6, hydrate_library=True
        ).recommend("systems", 1, max_playlists=1)
    assert error.value.code is ErrorCode.QUOTA_EXCEEDED
    assert http.calls == [] and public.calls == []
    result = PreferenceRecommendationService(
        credentials, owner, executor, 7, hydrate_library=True
    ).recommend("systems", 1, max_playlists=1)
    assert result.library_partial is True
    assert result.items[0]["library_sources"] == ["liked_videos"]


def test_hydration_deduplicates_across_sources_and_respects_batch_limit():
    records = [{"source": "liked_videos", "video_id": f"{n:011d}"} for n in range(51)]
    records += [
        {"source": "playlists", "video_id": "00000000000", "playlist_added_at": "2026-01-01"},
        {"source": "subscriptions", "channel_id": "UC" + "a" * 22},
    ]
    provider = FakeYouTubeProvider(
        default_response=lambda request: ProviderResponse(
            tuple(
                {"video_id": value, "title": "video"} for value in request.parameters["video_ids"]
            )
        )
    )
    executor = PreflightedReadExecutor(
        provider,
        QuotaPolicy({ProviderOperation.AUTHORIZED_VIDEO_METADATA: 1}),
        RetryExecutor(RetryPolicy(1, 0, 0), Clock(), lambda d: d),
    )
    hydrated, partial = hydrate_library_records(executor, records)
    assert [len(call.parameters["video_ids"]) for call in provider.calls] == [50, 1]
    assert not partial and hydrated[-2]["playlist_added_at"] == "2026-01-01"
    assert hydrated[-2]["source"] == "playlists" and hydrated[-1] == records[-1]
