"""Offline authorization and quota coverage for FR-4 library retrieval."""

import pytest

from youtube_intelligence_mcp.application.authorized_engagement import AuthorizedEngagementService
from youtube_intelligence_mcp.application.playlist_writes import AuthenticatedOwnerContext
from youtube_intelligence_mcp.credentials import (
    AuthorizationState,
    CredentialAuthorization,
    FakeCredentialStore,
    OAuthScope,
)
from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode, ProviderFailureKind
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
from youtube_intelligence_mcp.providers.authorized_youtube import AuthorizedYouTubeProvider


class Clock:
    def sleep(self, seconds: float) -> None:
        pass


def service(provider, state=AuthorizationState.ACTIVE, budget=3):
    owner = AuthenticatedOwnerContext("synthetic-owner")
    store = FakeCredentialStore(
        {owner.value: CredentialAuthorization(state, frozenset({OAuthScope.YOUTUBE_READONLY}))}
    )
    executor = PreflightedReadExecutor(
        provider,
        QuotaPolicy({ProviderOperation.AUTHORIZED_LIBRARY: 1}),
        RetryExecutor(RetryPolicy(3, 0, 0), Clock(), lambda delay: delay),
    )
    return AuthorizedEngagementService(store, owner, executor, budget)


def test_authorized_sample_is_bounded_and_identifies_source() -> None:
    provider = FakeYouTubeProvider(
        [
            ProviderResponse(
                (
                    {
                        "channel_id": "channel",
                        "duration_seconds": 60,
                        "published_at": "2026-01-01T00:00:00Z",
                    },
                ),
                partial=True,
            )
        ]
    )
    result = service(provider).analyze(limit=1, time_basis="published_at")
    assert result.analysis.item_count == 1
    assert result.analysis.sampled_sources == ("liked_videos",)
    assert result.analysis.trends.dated_records == 1
    assert result.partial and result.quota.estimated_units == 3
    assert provider.calls[0].parameters == {"limit": 1}


@pytest.mark.parametrize(
    "state",
    [AuthorizationState.MISSING, AuthorizationState.EXPIRED, AuthorizationState.INSUFFICIENT_SCOPE],
)
def test_authorization_failure_has_no_provider_calls(state) -> None:
    provider = FakeYouTubeProvider()
    with pytest.raises(DomainError):
        service(provider, state).analyze()
    assert not provider.calls


def test_quota_rejection_and_invalid_input_have_no_provider_calls() -> None:
    provider = FakeYouTubeProvider()
    with pytest.raises(DomainError) as error:
        service(provider, budget=2).analyze()
    assert error.value.code is ErrorCode.QUOTA_EXCEEDED
    with pytest.raises(DomainError):
        service(provider).analyze(limit=51)
    assert not provider.calls


def test_provider_failure_is_normalized() -> None:
    provider = FakeYouTubeProvider([ProviderFailure(ProviderFailureKind.PERMISSION_DENIED)])
    with pytest.raises(DomainError) as error:
        service(provider).analyze()
    assert error.value.code is ErrorCode.PERMISSION_DENIED


def test_adapter_sample_preserves_scope_and_partial_without_exposing_page_token() -> None:
    class HTTP:
        calls = 0

        def request(self, method, path, *, params=None, body=None):
            self.calls += 1
            return {
                "items": [
                    {
                        "id": "aaaaaaaaaaa",
                        "snippet": {"channelId": "channel", "publishedAt": "2026-01-02T00:00:00Z"},
                        "contentDetails": {"duration": "PT2M"},
                    }
                ],
                "nextPageToken": "sensitive-page-marker",
            }

    http = HTTP()
    result = service(AuthorizedYouTubeProvider(http, "synthetic-owner")).analyze(
        time_basis="published_at"
    )
    assert http.calls == 1
    assert result.partial is True
    assert result.analysis.sampled_sources == ("liked_videos",)
    assert result.analysis.trends.dated_records == 1
    assert result.analysis.duration.total_seconds == 120
    assert "sensitive-page-marker" not in repr(result)


def test_multi_source_preflight_and_bounded_playlist_reads() -> None:
    owner = AuthenticatedOwnerContext("synthetic-owner")
    store = FakeCredentialStore(
        {
            owner.value: CredentialAuthorization(
                AuthorizationState.ACTIVE, frozenset({OAuthScope.YOUTUBE_READONLY})
            )
        }
    )
    provider = FakeYouTubeProvider(
        [
            ProviderResponse(({"channel_id": "liked"},)),
            ProviderResponse(({"channel_id": "subscribed"},)),
            ProviderResponse(({"playlist_id": "one"}, {"playlist_id": "two"})),
            ProviderResponse(({"channel_id": "playlist", "playlist_added_at": "2026-01-02"},)),
        ]
    )
    operations = (
        ProviderOperation.AUTHORIZED_LIBRARY,
        ProviderOperation.AUTHORIZED_SUBSCRIPTIONS,
        ProviderOperation.AUTHORIZED_PLAYLISTS,
        ProviderOperation.AUTHORIZED_PLAYLIST_ITEMS,
    )
    executor = PreflightedReadExecutor(
        provider,
        QuotaPolicy(dict.fromkeys(operations, 1)),
        RetryExecutor(RetryPolicy(1, 0, 0), Clock(), lambda delay: delay),
    )
    result = AuthorizedEngagementService(store, owner, executor, 4).analyze(
        max_playlists=1, time_basis="playlist_added_at"
    )
    assert result.quota.estimated_units == 4
    assert result.partial is True
    assert result.analysis.sampled_sources == ("liked_videos", "playlists")
    assert result.subscription_channel_count == 1
    assert result.analysis.trends.dated_records == 1
    assert len(provider.calls) == 4
    blocked = FakeYouTubeProvider()
    executor = PreflightedReadExecutor(
        blocked,
        QuotaPolicy(dict.fromkeys(operations, 1)),
        RetryExecutor(RetryPolicy(1, 0, 0), Clock(), lambda delay: delay),
    )
    with pytest.raises(DomainError):
        AuthorizedEngagementService(store, owner, executor, 3).analyze(max_playlists=1)
    assert blocked.calls == []


@pytest.mark.parametrize("liked", [True, False])
def test_subscriptions_never_enter_video_denominators_or_dates(liked: bool) -> None:
    owner = AuthenticatedOwnerContext("synthetic-owner")
    store = FakeCredentialStore(
        {
            owner.value: CredentialAuthorization(
                AuthorizationState.ACTIVE, frozenset({OAuthScope.YOUTUBE_READONLY})
            )
        }
    )
    provider = FakeYouTubeProvider(
        [
            ProviderResponse(({"channel_id": "A", "published_at": "2026-01-01"},) if liked else ()),
            ProviderResponse(({"channel_id": "B"},)),
            ProviderResponse(()),
        ]
    )
    costs = {
        operation: 1
        for operation in (
            ProviderOperation.AUTHORIZED_LIBRARY,
            ProviderOperation.AUTHORIZED_SUBSCRIPTIONS,
            ProviderOperation.AUTHORIZED_PLAYLISTS,
        )
    }
    executor = PreflightedReadExecutor(
        provider,
        QuotaPolicy(costs),
        RetryExecutor(RetryPolicy(1, 0, 0), Clock(), lambda delay: delay),
    )
    result = AuthorizedEngagementService(store, owner, executor, 3).analyze(
        max_playlists=0, time_basis="published_at"
    )
    assert result.subscription_channel_count == 1
    assert result.analysis.item_count == int(liked)
    assert [(v.value, v.proportion) for v in result.analysis.channels] == (
        [("A", 1.0)] if liked else []
    )
    assert result.analysis.trends.missing_date_records == 0
