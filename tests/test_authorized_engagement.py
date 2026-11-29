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
