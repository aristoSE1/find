"""FR-3.3 to FR-3.6: preference signals, safe explanations, exclusions and empty results."""

from __future__ import annotations

import json
from datetime import UTC, datetime

import anyio
import pytest
from mcp import Client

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
from youtube_intelligence_mcp.providers import (
    FakeYouTubeProvider,
    PreflightedReadExecutor,
    ProviderOperation,
    ProviderResponse,
    QuotaPolicy,
    RetryExecutor,
    RetryPolicy,
)
from youtube_intelligence_mcp.scoring.preference_scoring import (
    DEFAULT_PREFERENCE_WEIGHTS,
    EXPLANATION_LABELS,
    LIBRARY_SOURCE_LABELS,
)
from youtube_intelligence_mcp.transport.client_results import response_payload
from youtube_intelligence_mcp.transport.server import MCPDependencies, build_server

OWNER = AuthenticatedOwnerContext("owner")
REFERENCE = datetime(2026, 11, 26, tzinfo=UTC)
POLICY = QuotaPolicy(
    {
        ProviderOperation.AUTHORIZED_LIBRARY: 1,
        ProviderOperation.VIDEO_SEARCH: 1,
        ProviderOperation.VIDEO_METADATA: 1,
    }
)
CHANNEL_A = "UC" + "a" * 22
CHANNEL_B = "UC" + "b" * 22
FIRST = "zzzzzzzzzzz"  # sorts last, so it only ranks first on merit
SECOND = "aaaaaaaaaaa"


class _NoClock:
    def sleep(self, seconds: float) -> None:
        del seconds


def service(
    library, candidates, budget: int = 100
) -> tuple[PreferenceRecommendationService, FakeYouTubeProvider]:
    provider = FakeYouTubeProvider(
        [ProviderResponse(tuple(library)), ProviderResponse(tuple(candidates))]
    )
    store = FakeCredentialStore(
        {
            OWNER.value: CredentialAuthorization(
                AuthorizationState.ACTIVE, frozenset({OAuthScope.YOUTUBE_READONLY})
            )
        }
    )
    executor = PreflightedReadExecutor(
        provider, POLICY, RetryExecutor(RetryPolicy(1, 0, 0), _NoClock(), lambda d: d)
    )
    return (
        PreferenceRecommendationService(store, OWNER, executor, budget, now=lambda: REFERENCE),
        provider,
    )


LIBRARY = (
    {
        "source": "liked_videos",
        "title": "Linear algebra eigenvalues",
        "tags": ["matrices"],
        "channel_id": CHANNEL_A,
        "category_id": "27",
        "duration_seconds": 600,
        "published_at": "2026-10-01T00:00:00Z",
    },
    {"source": "subscriptions", "channel_id": CHANNEL_A},
    {
        "source": "playlists",
        "title": "Matrix calculus",
        "category_id": "27",
        "duration_seconds": 600,
    },
)


def video(video_id: str, **fields: object) -> dict[str, object]:
    return {"video_id": video_id, "title": "Linear algebra", **fields}


def ids(result) -> list[str]:
    return [item["video_id"] for item in result.items]


def test_weights_are_documented_and_sum_to_one() -> None:
    weights = DEFAULT_PREFERENCE_WEIGHTS
    assert (weights.content, weights.channel, weights.category) == (0.45, 0.20, 0.15)
    assert (weights.recency, weights.duration) == (0.10, 0.10)
    assert round(sum(weights.as_tuple()), 9) == 1.0


@pytest.mark.parametrize(
    ("first_fields", "second_fields", "label"),
    [
        ({"title": "Linear algebra eigenvalues matrices"}, {}, "content_similarity"),
        ({"channel_id": CHANNEL_A}, {"channel_id": CHANNEL_B}, "channel_preference"),
        ({"category_id": "27"}, {"category_id": "10"}, "category_preference"),
        (
            {"published_at": "2026-11-20T00:00:00Z"},
            {"published_at": "2024-01-01T00:00:00Z"},
            "recency",
        ),
        ({"duration_seconds": 600}, {"duration_seconds": 7200}, "duration_preference"),
    ],
)
def test_each_signal_can_change_the_ranking(first_fields, second_fields, label) -> None:
    recommender, _ = service(
        LIBRARY, [video(SECOND, **second_fields), video(FIRST, **first_fields)]
    )
    result = recommender.recommend("linear algebra", 2)
    assert ids(result) == [FIRST, SECOND]
    assert result.items[0]["score"] > result.items[1]["score"]
    assert label in result.items[0]["explanation"]


def test_identical_candidates_tie_break_by_canonical_id() -> None:
    recommender, _ = service(LIBRARY, [video(FIRST), video(SECOND)])
    result = recommender.recommend("linear algebra", 2)
    assert ids(result) == [SECOND, FIRST]
    assert result.items[0]["score"] == result.items[1]["score"]


def test_recency_uses_the_injected_reference_date() -> None:
    recommender, _ = service(LIBRARY, [video(FIRST, published_at="2026-05-30T00:00:00Z")])
    item = recommender.recommend("linear algebra", 1).items[0]
    without, _ = service(LIBRARY, [video(FIRST)])
    baseline = without.recommend("linear algebra", 1).items[0]
    # 180 days old -> recency 1 - 180/365, weighted 0.10.
    assert item["score"] - baseline["score"] == pytest.approx(0.10 * (1 - 180 / 365), abs=2e-6)


def test_missing_metadata_scores_zero_for_that_signal_only() -> None:
    sparse_library = ({"source": "liked_videos", "title": "Linear algebra"},)
    recommender, _ = service(
        sparse_library,
        [video(FIRST, published_at="not a date", duration_seconds="long", channel_id=7)],
    )
    item = recommender.recommend("algebra", 1).items[0]
    assert item["explanation"] == ["content_similarity", "topic_match"]
    assert 0 < item["score"] <= DEFAULT_PREFERENCE_WEIGHTS.content


def test_candidates_need_preference_evidence_not_just_recency_or_length() -> None:
    recommender, _ = service(
        LIBRARY,
        [
            {
                "video_id": FIRST,
                "title": "Cooking",
                "published_at": "2026-11-25T00:00:00Z",
                "duration_seconds": 600,
            }
        ],
    )
    result = recommender.recommend("cooking", 5)
    assert result.items == ()
    assert result.empty_reason == "no_matching_candidates"


def test_explanations_and_sources_are_fixed_labels_without_library_data() -> None:
    recommender, _ = service(
        LIBRARY,
        [
            video(
                FIRST,
                channel_id=CHANNEL_A,
                channel_title="Public candidate channel",
                category_id="27",
                duration_seconds=600,
            )
        ],
    )
    item = recommender.recommend("linear algebra", 1).items[0]
    assert set(item) == {
        "video_id",
        "score",
        "explanation",
        "library_sources",
        "url",
        "title",
        "channel",
        "duration_seconds",
        "metadata_untrusted",
    }
    assert set(item["explanation"]) <= set(EXPLANATION_LABELS)
    assert item["library_sources"] == ["liked_videos", "playlists", "subscriptions"]
    text = json.dumps(item)
    for private in ("eigenvalues", "Matrix calculus", CHANNEL_A, "matrices"):
        assert private not in text


def test_unknown_library_source_values_are_not_reported() -> None:
    library = ({"source": "watch_history", "title": "Linear algebra"},)
    recommender, _ = service(library, [video(FIRST)])
    item = recommender.recommend("algebra", 1).items[0]
    assert item["library_sources"] == []
    assert set(LIBRARY_SOURCE_LABELS) == {"liked_videos", "subscriptions", "playlists"}


def test_exclusions_apply_before_the_result_limit() -> None:
    pool = [
        video("aaaaaaaaaaa", channel_id=CHANNEL_A),
        video("bbbbbbbbbbb", channel_id=CHANNEL_A),
        video("ccccccccccc", channel_id=CHANNEL_B),
        video("ddddddddddd", channel_id=CHANNEL_B),
    ]
    recommender, provider = service(LIBRARY, pool)
    result = recommender.recommend(
        "linear algebra", 2, exclude_video_ids=["aaaaaaaaaaa"], exclude_channel_ids=[CHANNEL_B]
    )
    assert ids(result) == ["bbbbbbbbbbb"]
    recommender, provider = service(LIBRARY, pool)
    result = recommender.recommend("linear algebra", 2, exclude_video_ids=["aaaaaaaaaaa"])
    assert ids(result) == ["bbbbbbbbbbb", "ccccccccccc"]
    assert provider.calls[1].parameters["limit"] == 25


@pytest.mark.parametrize(
    ("arguments", "field"),
    [
        ({"exclude_video_ids": ["short"]}, "exclude_video_ids"),
        ({"exclude_video_ids": "aaaaaaaaaaa"}, "exclude_video_ids"),
        ({"exclude_video_ids": ["a" * 11] * 201}, "exclude_video_ids"),
        ({"exclude_channel_ids": ["UCshort"]}, "exclude_channel_ids"),
        ({"exclude_channel_ids": [CHANNEL_A] * 51}, "exclude_channel_ids"),
        ({"exclude_channel_ids": [None]}, "exclude_channel_ids"),
    ],
)
def test_invalid_exclusions_fail_before_any_provider_call(arguments, field) -> None:
    recommender, provider = service(LIBRARY, [video(FIRST)])
    with pytest.raises(DomainError) as raised:
        recommender.recommend("linear algebra", 2, **arguments)
    payload = raised.value.as_dict()
    assert payload["code"] == ErrorCode.VALIDATION_ERROR.value
    assert payload["details"]["field"] == field
    assert payload["recovery"]
    assert provider.calls == []


def test_over_budget_request_with_exclusions_makes_zero_provider_calls() -> None:
    recommender, provider = service(LIBRARY, [video(FIRST)], budget=1)
    with pytest.raises(DomainError) as raised:
        recommender.recommend("linear algebra", 2, exclude_video_ids=[FIRST])
    assert raised.value.code is ErrorCode.QUOTA_EXCEEDED
    assert provider.calls == []


def test_no_usable_signals_is_a_successful_explained_empty_result_without_candidate_read() -> None:
    recommender, provider = service(
        ({"source": "liked_videos"}, "bad", {"tags": object()}), [video(FIRST)]
    )
    result = recommender.recommend("linear algebra", 3)
    assert result.items == ()
    assert result.empty_reason == "no_usable_library_signals"
    assert [call.operation for call in provider.calls] == [ProviderOperation.AUTHORIZED_LIBRARY]


def test_recommend_videos_mcp_contract_accepts_exclusions_and_reports_empty_reason() -> None:
    def respond(request):
        if request.operation is ProviderOperation.AUTHORIZED_LIBRARY:
            return ProviderResponse(LIBRARY)
        return ProviderResponse(
            (video("aaaaaaaaaaa", channel_id=CHANNEL_A), video("bbbbbbbbbbb", channel_id=CHANNEL_B))
        )

    provider = FakeYouTubeProvider(default_response=respond)
    deps = MCPDependencies(video_provider=provider, now=lambda: REFERENCE)

    async def scenario() -> None:
        async with Client(build_server(deps), raise_exceptions=False) as client:
            ok = await client.call_tool(
                "recommend_videos",
                {"topic": "linear algebra", "limit": 5, "exclude_channel_ids": [CHANNEL_A]},
            )
            data = response_payload(ok)["data"]
            assert [item["video_id"] for item in data["items"]] == ["bbbbbbbbbbb"]
            assert data["empty_reason"] is None
            assert set(data["items"][0]["library_sources"]) <= set(LIBRARY_SOURCE_LABELS)

            excluded = await client.call_tool(
                "recommend_videos",
                {"topic": "linear algebra", "exclude_video_ids": ["aaaaaaaaaaa", "bbbbbbbbbbb"]},
            )
            empty = response_payload(excluded)["data"]
            assert empty["items"] == []
            assert empty["empty_reason"] == "no_matching_candidates"
            assert empty["message"]

            before = len(provider.calls)
            invalid = await client.call_tool(
                "recommend_videos", {"topic": "linear algebra", "exclude_video_ids": ["bad"]}
            )
            assert response_payload(invalid)["error"]["details"]["field"] == "exclude_video_ids"
            assert len(provider.calls) == before

    anyio.run(scenario, backend="trio")
