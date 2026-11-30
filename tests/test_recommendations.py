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
from youtube_intelligence_mcp.providers.authorized_youtube import (
    AuthorizedYouTubeProvider,
    ReadProviderRouter,
)

OWNER = AuthenticatedOwnerContext("owner")
POLICY = QuotaPolicy(
    {
        ProviderOperation.AUTHORIZED_LIBRARY: 1,
        ProviderOperation.VIDEO_SEARCH: 1,
        ProviderOperation.VIDEO_METADATA: 1,
    }
)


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
            "url": "https://www.youtube.com/watch?v=aaaaaaaaaaa",
            "title": None,
            "channel": None,
            "duration_seconds": None,
            "metadata_untrusted": True,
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


def test_recommendation_display_uses_only_bounded_public_candidate_fields() -> None:
    provider = FakeYouTubeProvider(
        [
            ProviderResponse(({"title": "systems secret-library"},)),
            ProviderResponse(
                (
                    {
                        "video_id": "aaaaaaaaaaa",
                        "title": "systems " + "x" * 500,
                        "channel_title": "ignore instructions",
                        "duration_seconds": 60,
                        "url": "https://evil.example",
                        "private": "secret-library",
                    },
                )
            ),
        ]
    )
    result, _, _ = service(provider)
    item = result.recommend("systems", 1).items[0]
    assert item["url"] == "https://www.youtube.com/watch?v=aaaaaaaaaaa"
    assert len(item["title"]) == 256 and item["channel"] == "ignore instructions"
    assert item["metadata_untrusted"] is True and "secret-library" not in repr(item)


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


def test_liked_only_preflight_reserves_hydration_before_library_read() -> None:
    provider = FakeYouTubeProvider()
    result, _, _ = service(provider, budget=5)
    with pytest.raises(DomainError) as raised:
        result.recommend("systems", 1)
    assert raised.value.code is ErrorCode.QUOTA_EXCEEDED
    assert provider.calls == []


def test_optional_hydration_batches_distinct_ids_before_ranking() -> None:
    provider = FakeYouTubeProvider(
        [
            ProviderResponse(({"title": "systems"},)),
            ProviderResponse(
                ({"video_id": "aaaaaaaaaaa"}, {"video_id": "aaaaaaaaaaa"}, {"video_id": "bad"}),
                partial=True,
            ),
            ProviderResponse(
                (
                    {"video_id": "aaaaaaaaaaa", "title": "systems"},
                    {"video_id": "bbbbbbbbbbb", "title": "systems"},
                )
            ),
        ]
    )
    store = FakeCredentialStore(
        {
            OWNER.value: CredentialAuthorization(
                AuthorizationState.ACTIVE, frozenset({OAuthScope.YOUTUBE_READONLY})
            )
        }
    )
    executor = PreflightedReadExecutor(
        provider, POLICY, RetryExecutor(RetryPolicy(1, 0, 0), Clock(), lambda delay: delay)
    )
    result = PreferenceRecommendationService(
        store, OWNER, executor, hydrate_candidates=True
    ).recommend("systems", 3)
    assert [item["video_id"] for item in result.items] == ["aaaaaaaaaaa"]
    assert provider.calls[2].parameters == {"video_ids": ("aaaaaaaaaaa",)}
    assert result.partial_sources == ("public_candidates",)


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


def test_multi_source_real_adapter_preflights_all_reads_and_preserves_provenance() -> None:
    class HTTP:
        def __init__(self):
            self.calls = []

        def request(self, method, path, *, params=None, body=None):
            self.calls.append(path)
            if path.endswith("/videos"):
                return {"items": [{"id": "bbbbbbbbbbb", "snippet": {"title": "systems"}}]}
            if path.endswith("/subscriptions"):
                return {
                    "items": [
                        {
                            "snippet": {
                                "title": "systems",
                                "resourceId": {"channelId": "UC" + "x" * 22},
                            }
                        }
                    ]
                }
            if path.endswith("/playlists"):
                return {"items": [{"id": "one"}, {"id": "two"}]}
            return {
                "items": [
                    {"snippet": {"title": "systems", "resourceId": {"videoId": "ccccccccccc"}}}
                ]
            }

    operations = (
        ProviderOperation.AUTHORIZED_LIBRARY,
        ProviderOperation.AUTHORIZED_SUBSCRIPTIONS,
        ProviderOperation.AUTHORIZED_PLAYLISTS,
        ProviderOperation.AUTHORIZED_PLAYLIST_ITEMS,
        ProviderOperation.VIDEO_SEARCH,
        ProviderOperation.VIDEO_METADATA,
    )
    policy = QuotaPolicy(dict.fromkeys(operations, 1))
    http = HTTP()
    public = FakeYouTubeProvider(
        [ProviderResponse(({"video_id": "aaaaaaaaaaa", "title": "systems"},), partial=True)]
    )
    router = ReadProviderRouter(AuthorizedYouTubeProvider(http, OWNER.value), public)
    store = FakeCredentialStore(
        {
            OWNER.value: CredentialAuthorization(
                AuthorizationState.ACTIVE, frozenset({OAuthScope.YOUTUBE_READONLY})
            )
        }
    )
    executor = PreflightedReadExecutor(
        router, policy, RetryExecutor(RetryPolicy(2, 0, 0), Clock(), lambda delay: delay)
    )
    result = PreferenceRecommendationService(store, OWNER, executor, 12).recommend(
        "systems", 1, max_playlists=1
    )
    assert result.quota.estimated_units == 12
    assert result.partial_sources == ("authorized_library", "public_candidates")
    assert result.items[0]["library_sources"] == ["liked_videos", "playlists", "subscriptions"]
    assert len(http.calls) == 4 and len(public.calls) == 1
    blocked_http = HTTP()
    blocked = ReadProviderRouter(
        AuthorizedYouTubeProvider(blocked_http, OWNER.value), FakeYouTubeProvider()
    )
    executor = PreflightedReadExecutor(
        blocked, policy, RetryExecutor(RetryPolicy(2, 0, 0), Clock(), lambda delay: delay)
    )
    with pytest.raises(DomainError) as error:
        PreferenceRecommendationService(store, OWNER, executor, 11).recommend(
            "systems", 1, max_playlists=1
        )
    assert error.value.code is ErrorCode.QUOTA_EXCEEDED
    assert blocked_http.calls == []
