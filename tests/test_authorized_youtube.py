"""Offline FR-3, FR-4 and FR-5 authorized provider contracts."""

from datetime import UTC, datetime, timedelta

import pytest

from youtube_intelligence_mcp.application import (
    AuthenticatedOwnerContext,
    PlaylistConfirmation,
    PlaylistWriteService,
)
from youtube_intelligence_mcp.credentials.contracts import (
    AmbiguousWriteFailure,
    AuthorizedFailureKind,
    AuthorizedRequestFailure,
)
from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode, ProviderFailureKind
from youtube_intelligence_mcp.persistence import PlaylistProposal, ProposalStatus, SqliteStore
from youtube_intelligence_mcp.providers import (
    CreatePlaylistCommand,
    InsertPlaylistItemCommand,
    ProviderAccess,
    ProviderFailure,
    ProviderOperation,
    ProviderRequest,
    QuotaBudget,
    QuotaPolicy,
)
from youtube_intelligence_mcp.providers.authorized_youtube import AuthorizedYouTubeProvider


class FakeHTTP:
    def __init__(self, result):
        self.result = result
        self.calls = []

    def request(self, method, path, *, params=None, body=None):
        self.calls.append((method, path, params, body))
        return self.result


def test_liked_videos_are_bounded_and_missing_statistics_are_explicit():
    http = FakeHTTP(
        {
            "items": [
                {
                    "id": "abcdefghijk",
                    "snippet": {
                        "title": "Synthetic",
                        "channelId": "UC" + "x" * 22,
                        "publishedAt": "2026-01-01T00:00:00Z",
                    },
                    "statistics": {"viewCount": "12", "commentCount": "invalid"},
                    "contentDetails": {"duration": "PT2M3S"},
                }
            ],
            "nextPageToken": "more",
        }
    )
    provider = AuthorizedYouTubeProvider(http, "owner-a")
    result = provider.execute_read(
        ProviderRequest(
            ProviderOperation.AUTHORIZED_LIBRARY, ProviderAccess.AUTHORIZED, {"limit": 25}
        )
    )
    assert len(http.calls) == 1
    assert http.calls[0][1] == "/youtube/v3/videos"
    assert result.partial is True
    assert result.records[0]["source"] == "liked_videos"
    assert result.records[0]["view_count"] == 12
    assert result.records[0]["like_count"] is None
    assert result.records[0]["comment_count"] is None
    assert result.records[0]["playlist_added_at"] is None
    assert result.records[0]["duration_seconds"] == 123


def test_zero_duration_is_preserved_for_engagement():
    http = FakeHTTP({"items": [{"id": "abcdefghijk", "contentDetails": {"duration": "PT0S"}}]})
    result = AuthorizedYouTubeProvider(http, "owner-a").execute_read(
        ProviderRequest(
            ProviderOperation.AUTHORIZED_LIBRARY, ProviderAccess.AUTHORIZED, {"limit": 1}
        )
    )
    assert result.records[0]["duration_seconds"] == 0


def test_writes_use_fixed_paths_owner_and_one_call():
    class EchoHTTP(FakeHTTP):
        def request(self, method, path, *, params=None, body=None):
            self.calls.append((method, path, params, body))
            return {"id": "synthetic-id", **body}

    http = EchoHTTP({})
    provider = AuthorizedYouTubeProvider(http, "owner-a")
    with pytest.raises(ProviderFailure) as denied:
        provider.create_playlist(CreatePlaylistCommand("owner-b", "test", "private"))
    assert denied.value.kind is ProviderFailureKind.PERMISSION_DENIED
    assert not http.calls
    playlist = provider.create_playlist(CreatePlaylistCommand("owner-a", "test", "private"))
    item = provider.insert_playlist_item(
        InsertPlaylistItemCommand("owner-a", playlist.playlist_id, "abcdefghijk")
    )
    assert item.playlist_item_id == "synthetic-id"
    assert [call[1] for call in http.calls] == [
        "/youtube/v3/playlists",
        "/youtube/v3/playlistItems",
    ]
    assert http.calls[0][3]["status"]["privacyStatus"] == "private"


def test_ambiguous_write_response_is_not_retried():
    http = FakeHTTP({})
    provider = AuthorizedYouTubeProvider(http, "owner-a")
    with pytest.raises(AmbiguousWriteFailure):
        provider.insert_playlist_item(
            InsertPlaylistItemCommand("owner-a", "playlist", "abcdefghijk")
        )
    assert len(http.calls) == 1


def test_guarded_service_never_writes_without_confirmation_or_quota():
    now = datetime(2026, 1, 1, tzinfo=UTC)
    store = SqliteStore(":memory:")
    store.create_proposal(
        PlaylistProposal(
            "p",
            "owner-a",
            {"title": "Synthetic", "privacy": "private"},
            ("abcdefghijk",),
            120,
            "a" * 64,
            now,
            now + timedelta(minutes=5),
        )
    )
    http = FakeHTTP({"id": "synthetic"})
    service = PlaylistWriteService(
        store,
        AuthorizedYouTubeProvider(http, "owner-a"),
        QuotaPolicy(
            {ProviderOperation.PLAYLIST_CREATE: 50, ProviderOperation.PLAYLIST_ITEM_INSERT: 50}
        ),
        lambda: now,
        AuthenticatedOwnerContext("owner-a"),
    )
    with pytest.raises(DomainError) as mismatch:
        service.create(PlaylistConfirmation("p", "a" * 64, False), QuotaBudget(100))
    assert mismatch.value.code is ErrorCode.CONFIRMATION_MISMATCH
    with pytest.raises(DomainError) as insufficient:
        service.create(PlaylistConfirmation("p", "a" * 64, True), QuotaBudget(99))
    assert insufficient.value.code is ErrorCode.QUOTA_EXCEEDED
    assert http.calls == []
    assert store.get_proposal("p").status is ProposalStatus.PENDING
    store.close()


def test_dispatched_ambiguous_insert_is_not_retried():
    class AmbiguousHTTP(FakeHTTP):
        def request(self, method, path, *, params=None, body=None):
            self.calls.append((method, path, params, body))
            raise AmbiguousWriteFailure()

    http = AmbiguousHTTP({})
    provider = AuthorizedYouTubeProvider(http, "owner-a")
    with pytest.raises(AmbiguousWriteFailure):
        provider.insert_playlist_item(
            InsertPlaylistItemCommand("owner-a", "playlist", "abcdefghijk")
        )
    assert len(http.calls) == 1


@pytest.mark.parametrize("mismatched_response", [False, True])
def test_guarded_service_records_ambiguous_insert_as_unknown_without_replay(mismatched_response):
    class AmbiguousHTTP(FakeHTTP):
        def request(self, method, path, *, params=None, body=None):
            self.calls.append((method, path, params, body))
            if path.endswith("playlistItems"):
                if mismatched_response:
                    return {"id": "item", "snippet": {"playlistId": "wrong"}}
                raise AmbiguousWriteFailure()
            return {"id": "synthetic-playlist", **body}

    now = datetime(2026, 1, 1, tzinfo=UTC)
    store = SqliteStore(":memory:")
    store.create_proposal(
        PlaylistProposal(
            "p",
            "owner-a",
            {"title": "Synthetic", "privacy": "private"},
            ("abcdefghijk",),
            120,
            "a" * 64,
            now,
            now + timedelta(minutes=5),
        )
    )
    http = AmbiguousHTTP({})
    service = PlaylistWriteService(
        store,
        AuthorizedYouTubeProvider(http, "owner-a"),
        QuotaPolicy(
            {ProviderOperation.PLAYLIST_CREATE: 50, ProviderOperation.PLAYLIST_ITEM_INSERT: 50}
        ),
        lambda: now,
        AuthenticatedOwnerContext("owner-a"),
    )
    with pytest.raises(DomainError) as failure:
        service.create(PlaylistConfirmation("p", "a" * 64, True), QuotaBudget(100))
    assert failure.value.code is ErrorCode.PARTIAL_WRITE
    stored = store.get_proposal("p")
    assert stored.status is ProposalStatus.PARTIAL_FAILED
    assert stored.write_outcomes["items"][0]["status"] == "unknown"
    assert [call[1] for call in http.calls] == [
        "/youtube/v3/playlists",
        "/youtube/v3/playlistItems",
    ]
    with pytest.raises(DomainError):
        service.create(PlaylistConfirmation("p", "a" * 64, True), QuotaBudget(100))
    assert len(http.calls) == 2
    store.close()


@pytest.mark.parametrize(
    "bad_snippet",
    [
        {},
        {"playlistId": "wrong", "resourceId": {"kind": "youtube#video", "videoId": "abcdefghijk"}},
        {
            "playlistId": "playlist",
            "resourceId": {"kind": "youtube#video", "videoId": "xxxxxxxxxxx"},
        },
    ],
)
def test_insert_response_must_match_request(bad_snippet):
    http = FakeHTTP({"id": "item", "snippet": bad_snippet})
    with pytest.raises(AmbiguousWriteFailure):
        AuthorizedYouTubeProvider(http, "owner-a").insert_playlist_item(
            InsertPlaylistItemCommand("owner-a", "playlist", "abcdefghijk")
        )
    assert len(http.calls) == 1


def test_create_response_must_match_requested_fields():
    http = FakeHTTP(
        {"id": "playlist", "snippet": {"title": "wrong"}, "status": {"privacyStatus": "private"}}
    )
    with pytest.raises(AmbiguousWriteFailure):
        AuthorizedYouTubeProvider(http, "owner-a").create_playlist(
            CreatePlaylistCommand("owner-a", "expected", "private")
        )
    assert len(http.calls) == 1


@pytest.mark.parametrize(
    ("kind", "expected"),
    [
        (AuthorizedFailureKind.AUTH_REQUIRED, ProviderFailureKind.TOKEN_EXPIRED),
        (AuthorizedFailureKind.PERMISSION_DENIED, ProviderFailureKind.PERMISSION_DENIED),
        (AuthorizedFailureKind.QUOTA_EXCEEDED, ProviderFailureKind.QUOTA_EXCEEDED),
        (AuthorizedFailureKind.RATE_LIMITED, ProviderFailureKind.RATE_LIMITED),
        (
            AuthorizedFailureKind.YOUTUBE_SIGNUP_REQUIRED,
            ProviderFailureKind.YOUTUBE_SIGNUP_REQUIRED,
        ),
        (AuthorizedFailureKind.TRANSIENT, ProviderFailureKind.TRANSIENT_FAILURE),
    ],
)
def test_typed_authorized_failures_are_safely_mapped(kind, expected):
    class FailingHTTP(FakeHTTP):
        def request(self, method, path, *, params=None, body=None):
            raise AuthorizedRequestFailure(kind)

    with pytest.raises(ProviderFailure) as failure:
        AuthorizedYouTubeProvider(FailingHTTP({}), "owner-a").execute_read(
            ProviderRequest(
                ProviderOperation.AUTHORIZED_LIBRARY, ProviderAccess.AUTHORIZED, {"limit": 1}
            )
        )
    assert failure.value.kind is expected


@pytest.mark.parametrize(
    ("kind", "expected_status", "expected_code"),
    [
        (AuthorizedFailureKind.QUOTA_EXCEEDED, "failed", ErrorCode.PARTIAL_WRITE),
        (AuthorizedFailureKind.RATE_LIMITED, "unknown", ErrorCode.PARTIAL_WRITE),
        (
            AuthorizedFailureKind.YOUTUBE_SIGNUP_REQUIRED,
            "failed",
            ErrorCode.YOUTUBE_SIGNUP_REQUIRED,
        ),
    ],
)
def test_write_failure_categories_do_not_retry_or_replay(kind, expected_status, expected_code):
    class FailedHTTP(FakeHTTP):
        def request(self, method, path, *, params=None, body=None):
            self.calls.append((method, path, params, body))
            raise AuthorizedRequestFailure(kind)

    now = datetime(2026, 1, 1, tzinfo=UTC)
    store = SqliteStore(":memory:")
    store.create_proposal(
        PlaylistProposal(
            "p",
            "owner-a",
            {"title": "Synthetic", "privacy": "private"},
            ("abcdefghijk",),
            120,
            "a" * 64,
            now,
            now + timedelta(minutes=5),
        )
    )
    http = FailedHTTP({})
    service = PlaylistWriteService(
        store,
        AuthorizedYouTubeProvider(http, "owner-a"),
        QuotaPolicy(
            {ProviderOperation.PLAYLIST_CREATE: 50, ProviderOperation.PLAYLIST_ITEM_INSERT: 50}
        ),
        lambda: now,
        AuthenticatedOwnerContext("owner-a"),
    )
    confirmation = PlaylistConfirmation("p", "a" * 64, True)
    with pytest.raises(DomainError) as failure:
        service.create(confirmation, QuotaBudget(100))
    assert failure.value.code is expected_code
    assert store.get_proposal("p").write_outcomes["playlist"]["status"] == expected_status
    with pytest.raises(DomainError):
        service.create(confirmation, QuotaBudget(100))
    assert len(http.calls) == 1
    store.close()
