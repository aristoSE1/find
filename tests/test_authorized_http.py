"""Offline tests for the proposed authorized request boundary."""

import pytest

from youtube_intelligence_mcp.credentials.authorized_http import BoundYouTubeRequest
from youtube_intelligence_mcp.credentials.contracts import (
    AmbiguousWriteFailure,
    AuthorizedFailureKind,
    AuthorizedRequestFailure,
)


class FakeTransport:
    def __init__(self):
        self.calls = []
        self.fail = False

    def send(self, method, path, *, params, body, bearer):
        self.calls.append((method, path))
        if self.fail:
            raise OSError(bearer)
        return 200, {"items": []}


@pytest.mark.parametrize(
    "path",
    [
        "https://evil.test/youtube/v3/videos",
        "//evil.test/x",
        "/youtube/v3/../videos",
        "/youtube/v3/videos?key=x",
    ],
)
def test_rejects_unapproved_paths_before_token_or_http(path):
    transport = FakeTransport()
    client = BoundYouTubeRequest(lambda: pytest.fail("token requested"), transport)
    with pytest.raises(AuthorizedRequestFailure):
        client.request("GET", path)
    assert transport.calls == []


def test_owner_invalidation_is_checked_again_before_every_request():
    active = [True]
    transport = FakeTransport()

    def token():
        if not active[0]:
            raise ValueError("stale owner")
        return "synthetic-token"

    client = BoundYouTubeRequest(token, transport)
    client.request("GET", "/youtube/v3/videos")
    active[0] = False
    with pytest.raises(AuthorizedRequestFailure):
        client.request("GET", "/youtube/v3/videos")
    assert len(transport.calls) == 1


@pytest.mark.parametrize(
    "status,kind",
    [
        (401, AuthorizedFailureKind.AUTH_REQUIRED),
        (400, AuthorizedFailureKind.PERMISSION_DENIED),
        (403, AuthorizedFailureKind.PERMISSION_DENIED),
        (503, AuthorizedFailureKind.TRANSIENT),
    ],
)
def test_read_errors_have_safe_classification(status, kind):
    class ErrorTransport(FakeTransport):
        def send(self, method, path, *, params, body, bearer):
            return status, {"error": "synthetic-token provider-secret"}

    client = BoundYouTubeRequest(lambda: "synthetic-token", ErrorTransport())
    with pytest.raises(AuthorizedRequestFailure) as raised:
        client.request("GET", "/youtube/v3/videos")
    assert raised.value.kind is kind
    assert str(raised.value) == kind.value


def test_post_transport_failure_is_ambiguous_and_redacted():
    transport = FakeTransport()
    transport.fail = True
    client = BoundYouTubeRequest(lambda: "synthetic-token", transport)
    with pytest.raises(AmbiguousWriteFailure) as raised:
        client.request("POST", "/youtube/v3/playlists")
    assert "synthetic-token" not in str(raised.value)
    assert len(transport.calls) == 1
    assert raised.value.kind is AuthorizedFailureKind.AMBIGUOUS_WRITE


@pytest.mark.parametrize(
    "reason,kind",
    [
        ("quotaExceeded", AuthorizedFailureKind.QUOTA_EXCEEDED),
        ("rateLimitExceeded", AuthorizedFailureKind.RATE_LIMITED),
        ("youtubeSignupRequired", AuthorizedFailureKind.YOUTUBE_SIGNUP_REQUIRED),
    ],
)
def test_safe_google_reason_classification(reason, kind):
    class ErrorTransport(FakeTransport):
        def send(self, method, path, *, params, body, bearer):
            return 403, {"error": {"message": "secret", "errors": [{"reason": reason}]}}

    client = BoundYouTubeRequest(lambda: "synthetic-token", ErrorTransport())
    with pytest.raises(AuthorizedRequestFailure) as raised:
        client.request("GET", "/youtube/v3/videos")
    assert raised.value.kind is kind
    assert str(raised.value) == kind.value


def test_preclassified_transport_error_preserves_kind():
    class ErrorTransport(FakeTransport):
        def send(self, method, path, *, params, body, bearer):
            raise AuthorizedRequestFailure(AuthorizedFailureKind.RATE_LIMITED)

    client = BoundYouTubeRequest(lambda: "synthetic-token", ErrorTransport())
    with pytest.raises(AuthorizedRequestFailure) as raised:
        client.request("GET", "/youtube/v3/videos")
    assert raised.value.kind is AuthorizedFailureKind.RATE_LIMITED


@pytest.mark.parametrize(
    "method,path,params,reason,expected",
    [
        ("GET", "/youtube/v3/playlists", {"mine": "true"}, "channelNotFound",
         AuthorizedFailureKind.YOUTUBE_SIGNUP_REQUIRED),
        ("GET", "/youtube/v3/playlists", {"mine": "true"}, "playlistNotFound",
         AuthorizedFailureKind.PERMISSION_DENIED),
        ("GET", "/youtube/v3/playlists", {"channelId": "synthetic"}, "channelNotFound",
         AuthorizedFailureKind.PERMISSION_DENIED),
        ("GET", "/youtube/v3/playlists", {"mine": "true", "channelId": "synthetic"},
         "channelNotFound", AuthorizedFailureKind.PERMISSION_DENIED),
        ("GET", "/youtube/v3/videos", {"mine": "true"}, "channelNotFound",
         AuthorizedFailureKind.PERMISSION_DENIED),
        ("POST", "/youtube/v3/playlists", None, "channelNotFound",
         AuthorizedFailureKind.PERMISSION_DENIED),
    ],
)
def test_own_playlist_missing_channel_has_specific_safe_recovery(
    method, path, params, reason, expected
):
    class MissingChannelTransport(FakeTransport):
        def send(self, method, path, *, params, body, bearer):
            self.calls.append((method, path))
            return 404, {"error": {"message": "synthetic-private-provider-detail",
                                    "errors": [{"reason": reason}]}}

    transport = MissingChannelTransport()
    client = BoundYouTubeRequest(lambda: "synthetic-token", transport)
    with pytest.raises(AuthorizedRequestFailure) as raised:
        client.request(method, path, params=params)
    assert raised.value.kind is expected
    assert str(raised.value) == expected.value
    assert transport.calls == [(method, path)]
