"""Bounded per-source YouTube reads with no live account access."""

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
from youtube_intelligence_mcp.credentials.contracts import (
    AuthorizedFailureKind,
    AuthorizedRequestFailure,
)
from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode, ProviderFailureKind
from youtube_intelligence_mcp.providers import (
    PreflightedReadExecutor,
    ProviderAccess,
    ProviderFailure,
    ProviderOperation,
    ProviderRequest,
    QuotaBudget,
    QuotaPolicy,
    RetryExecutor,
    RetryPolicy,
)
from youtube_intelligence_mcp.providers.authorized_youtube import (
    AuthorizedYouTubeProvider,
    ReadProviderRouter,
    library_read_plan,
)
from youtube_intelligence_mcp.providers.contracts import ProviderResponse


class HTTP:
    def __init__(self, response):
        self.response, self.calls = response, []

    def request(self, method, path, *, params=None, body=None):
        self.calls.append((method, path, params, body))
        return self.response


class Clock:
    def sleep(self, seconds):
        pass


def request(operation, **parameters):
    return ProviderRequest(operation, ProviderAccess.AUTHORIZED, {"limit": 25, **parameters})


def test_subscription_is_channel_only_and_bounded_to_one_page():
    http = HTTP(
        {
            "items": [
                {"snippet": {"title": "Channel", "resourceId": {"channelId": "UC" + "a" * 22}}}
            ],
            "nextPageToken": "more",
        }
    )
    response = AuthorizedYouTubeProvider(http, "owner").execute_read(
        request(ProviderOperation.AUTHORIZED_SUBSCRIPTIONS)
    )
    assert response.records == (
        {"source": "subscriptions", "channel_id": "UC" + "a" * 22, "channel_title": "Channel"},
    )
    assert response.partial is True and len(http.calls) == 1
    assert http.calls[0][1] == "/youtube/v3/subscriptions"


def test_playlist_discovery_and_items_have_separate_calls_and_date_bases():
    http = HTTP({"items": [{"id": "playlist-a"}]})
    provider = AuthorizedYouTubeProvider(http, "owner")
    playlists = provider.execute_read(request(ProviderOperation.AUTHORIZED_PLAYLISTS))
    assert playlists.records == ({"playlist_id": "playlist-a"},)
    http.response = {
        "items": [
            {
                "snippet": {
                    "publishedAt": "2026-01-01T00:00:00Z",
                    "resourceId": {"videoId": "abcdefghijk"},
                }
            }
        ]
    }
    videos = provider.execute_read(
        request(ProviderOperation.AUTHORIZED_PLAYLIST_ITEMS, playlist_id="playlist-a")
    )
    assert videos.records[0]["video_id"] == "abcdefghijk"
    assert videos.records[0]["playlist_added_at"] == "2026-01-01T00:00:00Z"
    assert videos.records[0]["published_at"] is None
    assert videos.records[0]["view_count"] is None
    assert [call[1] for call in http.calls] == [
        "/youtube/v3/playlists",
        "/youtube/v3/playlistItems",
    ]


def test_combined_plan_refuses_before_any_request():
    http = HTTP({"items": []})
    provider = AuthorizedYouTubeProvider(http, "owner")
    operations = (
        ProviderOperation.AUTHORIZED_SUBSCRIPTIONS,
        ProviderOperation.AUTHORIZED_PLAYLISTS,
        ProviderOperation.AUTHORIZED_PLAYLIST_ITEMS,
    )
    executor = PreflightedReadExecutor(
        provider,
        QuotaPolicy({op: 1 for op in operations}),
        RetryExecutor(RetryPolicy(2, 0, 0), Clock(), lambda delay: delay),
    )
    with pytest.raises(DomainError) as error:
        executor.preflight(operations, QuotaBudget(5))
    assert error.value.code is ErrorCode.QUOTA_EXCEEDED
    assert http.calls == []
    assert executor.preflight(operations, QuotaBudget(6)).estimated_units == 6


def test_bounded_plan_reserves_each_source_and_playlist_page():
    plan = library_read_plan(2)
    assert plan == (
        ProviderOperation.AUTHORIZED_LIBRARY,
        ProviderOperation.AUTHORIZED_SUBSCRIPTIONS,
        ProviderOperation.AUTHORIZED_PLAYLISTS,
        ProviderOperation.AUTHORIZED_PLAYLIST_ITEMS,
        ProviderOperation.AUTHORIZED_PLAYLIST_ITEMS,
    )
    for bad in (True, -1, 11):
        with pytest.raises(ValueError):
            library_read_plan(bad)


def test_hydration_plan_reserves_worst_case_batches_without_changing_default():
    assert library_read_plan(2) == library_read_plan(2, sample_limit=50, hydrate_library=False)
    plan = library_read_plan(2, sample_limit=50, hydrate_library=True)
    assert plan.count(ProviderOperation.AUTHORIZED_VIDEO_METADATA) == 3
    assert (
        library_read_plan(0, sample_limit=1, hydrate_library=True).count(
            ProviderOperation.AUTHORIZED_VIDEO_METADATA
        )
        == 1
    )
    for kwargs in (
        {"sample_limit": 0},
        {"sample_limit": 51},
        {"sample_limit": True},
        {"hydrate_library": 1},
    ):
        with pytest.raises(ValueError):
            library_read_plan(0, **kwargs)


def test_metadata_batch_projects_requested_rows_and_marks_missing():
    http = HTTP(
        {
            "items": [
                {
                    "id": "abcdefghijk",
                    "snippet": {"categoryId": "27", "publishedAt": "2026-01-01T00:00:00Z"},
                    "contentDetails": {"duration": "PT0S"},
                    "status": {"privacyStatus": "public"},
                }
            ]
        }
    )
    provider = AuthorizedYouTubeProvider(http, "owner")
    response = provider.execute_read(
        ProviderRequest(
            ProviderOperation.AUTHORIZED_VIDEO_METADATA,
            ProviderAccess.AUTHORIZED,
            {"video_ids": ["abcdefghijk", "aaaaaaaaaaa"]},
        )
    )
    assert response.partial is True
    assert response.records[0]["duration_seconds"] == 0
    assert response.records[0]["category_id"] == "27"
    assert response.records[0]["published_at"] == "2026-01-01T00:00:00Z"
    assert http.calls == [
        (
            "GET",
            "/youtube/v3/videos",
            {"part": "snippet,contentDetails,status", "id": "abcdefghijk,aaaaaaaaaaa"},
            None,
        )
    ]


@pytest.mark.parametrize(
    "ids",
    [[], ["bad"], ["abcdefghijk", "abcdefghijk"], ["abcdefghijk"] * 51, "abcdefghijk", [None]],
)
def test_metadata_invalid_batches_never_reach_http(ids):
    http = HTTP({"items": []})
    with pytest.raises(ValueError):
        AuthorizedYouTubeProvider(http, "owner").execute_read(
            ProviderRequest(
                ProviderOperation.AUTHORIZED_VIDEO_METADATA,
                ProviderAccess.AUTHORIZED,
                {"video_ids": ids},
            )
        )
    assert http.calls == []


def test_metadata_fifty_unique_ids_one_request_and_foreign_id_rejected():
    ids = [f"{index:011d}" for index in range(50)]
    http = HTTP({"items": [{"id": value} for value in ids]})
    provider = AuthorizedYouTubeProvider(http, "owner")
    request = ProviderRequest(
        ProviderOperation.AUTHORIZED_VIDEO_METADATA, ProviderAccess.AUTHORIZED, {"video_ids": ids}
    )
    assert provider.execute_read(request).partial is False
    assert len(http.calls) == 1
    http.response = {"items": [{"id": "foreign-id1"}]}
    with pytest.raises(ProviderFailure):
        provider.execute_read(request)


def test_metadata_typed_failure_is_mapped_without_raw_details():
    class FailureHTTP(HTTP):
        def request(self, method, path, *, params=None, body=None):
            raise AuthorizedRequestFailure(AuthorizedFailureKind.PERMISSION_DENIED)

    with pytest.raises(ProviderFailure) as error:
        AuthorizedYouTubeProvider(FailureHTTP({}), "owner").execute_read(
            ProviderRequest(
                ProviderOperation.AUTHORIZED_VIDEO_METADATA,
                ProviderAccess.AUTHORIZED,
                {"video_ids": ["abcdefghijk"]},
            )
        )
    assert error.value.kind is ProviderFailureKind.PERMISSION_DENIED


def test_invalid_playlist_identifier_never_reaches_http():
    http = HTTP({"items": []})
    with pytest.raises(ValueError):
        AuthorizedYouTubeProvider(http, "owner").execute_read(
            request(ProviderOperation.AUTHORIZED_PLAYLIST_ITEMS, playlist_id="../other")
        )
    assert http.calls == []


def test_fake_http_recommendation_translates_topic_and_returns_nonempty():
    library_http = HTTP({"items": [{"id": "abcdefghijk", "snippet": {"title": "systems"}}]})
    search_http = HTTP({"items": [{"video_id": "aaaaaaaaaaa", "title": "systems"}]})

    class SearchProvider:
        def execute_read(self, request):
            assert request.operation is ProviderOperation.VIDEO_SEARCH
            assert "topic" not in request.parameters
            response = search_http.request(
                "GET", "/youtube/v3/search", params={"q": request.parameters["query"]}
            )
            return ProviderResponse(tuple(response["items"]))

    owner = AuthenticatedOwnerContext("owner")
    credentials = FakeCredentialStore(
        {
            "owner": CredentialAuthorization(
                AuthorizationState.ACTIVE, frozenset({OAuthScope.YOUTUBE_READONLY})
            )
        }
    )
    provider = ReadProviderRouter(
        AuthorizedYouTubeProvider(library_http, "owner"), SearchProvider()
    )
    executor = PreflightedReadExecutor(
        provider,
        QuotaPolicy(
            {
                ProviderOperation.AUTHORIZED_LIBRARY: 1,
                ProviderOperation.VIDEO_SEARCH: 1,
                ProviderOperation.VIDEO_METADATA: 1,
            }
        ),
        RetryExecutor(RetryPolicy(1, 0, 0), Clock(), lambda delay: delay),
    )
    result = PreferenceRecommendationService(credentials, owner, executor).recommend("systems", 1)
    assert result.items[0]["video_id"] == "aaaaaaaaaaa"
    assert search_http.calls[0][2]["q"] == "systems"
