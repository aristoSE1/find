"""Offline FR-3 authorised-preference recommendation coverage."""
# ruff: noqa: E501

from __future__ import annotations

import pytest

from youtube_intelligence_mcp.application import (
    AuthenticatedOwnerContext,
    PreferenceRecommendationService,
)
from youtube_intelligence_mcp.credentials import (
    AuthorizationState,
    CredentialAuthorization,
    FakeCredentialStore,
    OAuthScope,
)
from youtube_intelligence_mcp.domain import DomainError, ErrorCode
from youtube_intelligence_mcp.domain.errors import ProviderFailureKind
from youtube_intelligence_mcp.providers import (
    FakeYouTubeProvider,
    ProviderFailure,
    ProviderOperation,
    ProviderResponse,
    QuotaPolicy,
)

OWNER = AuthenticatedOwnerContext("owner")
POLICY = QuotaPolicy({ProviderOperation.AUTHORIZED_LIBRARY: 1, ProviderOperation.VIDEO_SEARCH: 1})


def service(
    provider: FakeYouTubeProvider,
    state: AuthorizationState = AuthorizationState.ACTIVE,
    scopes=frozenset({OAuthScope.YOUTUBE_READONLY}),
):
    store = FakeCredentialStore({OWNER.value: CredentialAuthorization(state, scopes)})
    return PreferenceRecommendationService(store, OWNER, provider, POLICY), store


def test_recommendations_are_bounded_safe_and_deterministic() -> None:
    provider = FakeYouTubeProvider(
        [
            ProviderResponse(({"tags": ["systems"]},)),
            ProviderResponse(
                (
                    {"video_id": "aaaaaaaaaaa", "tags": ["systems"]},
                    {"video_id": "bad", "tags": ["systems"]},
                )
            ),
        ]
    )
    result, _ = service(provider)
    assert result.recommend("systems", 10).items == (
        {
            "video_id": "aaaaaaaaaaa",
            "score": 1.0,
            "explanation": ["library_preference_match", "topic_match"],
        },
    )


def test_empty_or_malformed_history_returns_empty_without_candidate_read() -> None:
    provider = FakeYouTubeProvider([ProviderResponse(({"tags": object()}, "bad"))])
    result, _ = service(provider)
    assert result.recommend("systems", 2).items == ()
    assert len(provider.calls) == 1


@pytest.mark.parametrize(
    "state",
    [AuthorizationState.MISSING, AuthorizationState.EXPIRED, AuthorizationState.INSUFFICIENT_SCOPE],
)
def test_invalid_authorization_blocks_library_provider_calls(state: AuthorizationState) -> None:
    provider = FakeYouTubeProvider()
    result, _ = service(provider, state)
    with pytest.raises(DomainError) as raised:
        result.recommend("systems", 1)
    assert raised.value.code in {ErrorCode.AUTHORIZATION_REQUIRED, ErrorCode.PERMISSION_DENIED}
    assert provider.calls == []


def test_insufficient_active_scope_blocks_library_provider_calls() -> None:
    provider = FakeYouTubeProvider()
    result, _ = service(provider, scopes=frozenset())
    with pytest.raises(DomainError):
        result.recommend("systems", 1)
    assert provider.calls == []


def test_normalized_provider_failure_is_safe() -> None:
    provider = FakeYouTubeProvider([ProviderFailure(ProviderFailureKind.PERMISSION_DENIED)])
    result, _ = service(provider)
    with pytest.raises(DomainError) as raised:
        result.recommend("systems", 1)
    assert raised.value.code is ErrorCode.PERMISSION_DENIED
