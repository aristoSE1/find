"""Offline FR-3 authorised-preference recommendation coverage."""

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
    PreflightedReadExecutor,
    ProviderFailure,
    ProviderOperation,
    ProviderResponse,
    QuotaPolicy,
    RetryExecutor,
    RetryPolicy,
)

OWNER = AuthenticatedOwnerContext("owner")
POLICY = QuotaPolicy({ProviderOperation.AUTHORIZED_LIBRARY: 1, ProviderOperation.VIDEO_SEARCH: 1})


class Clock:
    def __init__(self) -> None:
        self.waits: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)


def service(
    provider: FakeYouTubeProvider,
    state: AuthorizationState = AuthorizationState.ACTIVE,
    scopes=frozenset({OAuthScope.YOUTUBE_READONLY}),
    budget: int = 100,
):
    store = FakeCredentialStore({OWNER.value: CredentialAuthorization(state, scopes)})
    clock = Clock()
    executor = PreflightedReadExecutor(
        provider,
        POLICY,
        RetryExecutor(RetryPolicy(2, 0, 1), clock, lambda delay: delay),
    )
    return PreferenceRecommendationService(store, OWNER, executor, budget), store, clock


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
    result, _, _ = service(provider)
    assert result.recommend("systems", 10).items == (
        {
            "video_id": "aaaaaaaaaaa",
            "score": 0.45,
            "explanation": ["content_similarity", "topic_match"],
            "library_sources": [],
        },
    )


def test_empty_or_malformed_history_returns_empty_without_candidate_read() -> None:
    provider = FakeYouTubeProvider([ProviderResponse(({"tags": object()}, "bad"))])
    result, _, _ = service(provider)
    assert result.recommend("systems", 2).items == ()
    assert len(provider.calls) == 1


@pytest.mark.parametrize(
    "state",
    [AuthorizationState.MISSING, AuthorizationState.EXPIRED, AuthorizationState.INSUFFICIENT_SCOPE],
)
def test_invalid_authorization_blocks_library_provider_calls(state: AuthorizationState) -> None:
    provider = FakeYouTubeProvider()
    result, _, _ = service(provider, state)
    with pytest.raises(DomainError) as raised:
        result.recommend("systems", 1)
    expected = (
        ErrorCode.PERMISSION_DENIED
        if state is AuthorizationState.INSUFFICIENT_SCOPE
        else ErrorCode.AUTHORIZATION_REQUIRED
    )
    assert raised.value.code is expected
    assert provider.calls == []


def test_insufficient_active_scope_blocks_library_provider_calls() -> None:
    provider = FakeYouTubeProvider()
    result, _, _ = service(provider, scopes=frozenset())
    with pytest.raises(DomainError):
        result.recommend("systems", 1)
    assert provider.calls == []


def test_normalized_provider_failure_is_safe() -> None:
    provider = FakeYouTubeProvider([ProviderFailure(ProviderFailureKind.PERMISSION_DENIED)])
    result, _, _ = service(provider)
    with pytest.raises(DomainError) as raised:
        result.recommend("systems", 1)
    assert raised.value.code is ErrorCode.PERMISSION_DENIED


def test_partial_library_is_exposed_even_when_no_usable_signals() -> None:
    provider = FakeYouTubeProvider([ProviderResponse(records=(), partial=True)])
    result, _, _ = service(provider)
    recommendation = result.recommend("systems", 1)
    assert recommendation.empty_reason == "no_usable_library_signals"
    assert recommendation.library_partial is True
    assert recommendation.partial and recommendation.partial_sources == ("authorized_library",)
    assert len(provider.calls) == 1


def test_partial_library_is_preserved_for_populated_recommendations() -> None:
    provider = FakeYouTubeProvider(
        [
            ProviderResponse(
                records=({"source": "liked_videos", "title": "systems"},), partial=True
            ),
            ProviderResponse(records=({"video_id": "aaaaaaaaaaa", "title": "systems"},)),
        ]
    )
    result, _, _ = service(provider)
    recommendation = result.recommend("systems", 1)
    assert recommendation.library_partial is True
    assert recommendation.items[0]["library_sources"] == ["liked_videos"]


@pytest.mark.parametrize(
    "library_partial,candidate_partial", [(False, False), (False, True), (True, True)]
)
def test_partial_sources_report_only_truncated_stages(library_partial, candidate_partial) -> None:
    provider = FakeYouTubeProvider(
        [
            ProviderResponse(records=({"title": "systems"},), partial=library_partial),
            ProviderResponse(records=(), partial=candidate_partial),
        ]
    )
    result, _, _ = service(provider)
    recommendation = result.recommend("systems", 1)
    expected = tuple(
        label
        for label, flag in (
            ("authorized_library", library_partial),
            ("public_candidates", candidate_partial),
        )
        if flag
    )
    assert recommendation.empty_reason == "no_matching_candidates"
    assert recommendation.partial_sources == expected
    assert recommendation.partial is bool(expected)
    assert recommendation.library_partial is library_partial


def test_preflight_rejects_before_authorized_or_public_provider_reads() -> None:
    provider = FakeYouTubeProvider()
    result, _, _ = service(provider, budget=1)

    with pytest.raises(DomainError) as raised:
        result.recommend("systems", 1)

    assert raised.value.code is ErrorCode.QUOTA_EXCEEDED
    assert provider.calls == []


def test_candidates_are_deduplicated_sorted_and_limited_by_canonical_id() -> None:
    provider = FakeYouTubeProvider(
        [
            ProviderResponse(({"tags": ["systems", "algorithms"]},)),
            ProviderResponse(
                (
                    {"video_id": "bbbbbbbbbbb", "tags": ["systems"]},
                    {"video_id": "aaaaaaaaaaa", "tags": ["systems"]},
                    {"video_id": "aaaaaaaaaaa", "tags": ["systems", "algorithms"]},
                    {"video_id": "ccccccccccc", "tags": ["systems", "algorithms"]},
                )
            ),
        ]
    )
    result, _, _ = service(provider)

    items = result.recommend("systems", 2).items

    assert [item["video_id"] for item in items] == ["aaaaaaaaaaa", "ccccccccccc"]
    assert [item["score"] for item in items] == [0.45, 0.45]


def test_rate_limit_retries_then_preserves_retry_after_in_safe_error() -> None:
    provider = FakeYouTubeProvider(
        [
            ProviderFailure(ProviderFailureKind.RATE_LIMITED, retry_after_seconds=0.5),
            ProviderFailure(ProviderFailureKind.RATE_LIMITED, retry_after_seconds=0.5),
        ]
    )
    result, _, clock = service(provider)

    with pytest.raises(DomainError) as raised:
        result.recommend("systems", 1)

    assert raised.value.code is ErrorCode.RATE_LIMITED
    assert raised.value.as_dict()["details"] == {"retry_after_seconds": 0.5}
    assert clock.waits == [0.5]
