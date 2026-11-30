"""Offline FR-6.4 fixed-host authorized HTTP transport tests."""

import json

import pytest

from youtube_intelligence_mcp.credentials.contracts import (
    AmbiguousWriteFailure,
    AuthorizedFailureKind,
    AuthorizedRequestFailure,
)
from youtube_intelligence_mcp.credentials.youtube_http import FixedHostYouTubeTransport


class Response:
    def __init__(self, status=200, data=b"{}"):
        self.status, self.data = status, data

    def read(self, limit):
        return self.data[:limit]


class Connection:
    def __init__(self, response=None, error=None):
        self.response = response or Response()
        self.error = error
        self.calls = []
        self.closed = False

    def request(self, method, target, *, body, headers):
        self.calls.append((method, target, body, headers))
        if self.error:
            raise self.error

    def getresponse(self):
        return self.response

    def close(self):
        self.closed = True


def make_transport(connection, **kwargs):
    calls = []

    def factory(host, *, timeout):
        calls.append((host, timeout))
        return connection

    return FixedHostYouTubeTransport(factory, **kwargs), calls


def test_get_fixed_host_query_and_header():
    connection = Connection(Response(data=b'{"items":[]}'))
    transport, factory_calls = make_transport(connection)
    status, payload = transport.send(
        "GET", "/youtube/v3/videos", params={"part": "snippet"}, bearer="synthetic-bearer"
    )
    assert status == 200 and payload == {"items": []}
    assert factory_calls == [("www.googleapis.com", 15.0)]
    method, target, body, headers = connection.calls[0]
    assert (method, target, body) == ("GET", "/youtube/v3/videos?part=snippet", None)
    assert headers == {"Authorization": "Bearer synthetic-bearer", "Accept": "application/json"}
    assert connection.closed


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", "https://evil.example/youtube/v3/videos"),
        ("GET", "//evil.example"),
        ("GET", "/youtube/v3/../videos"),
        ("GET", "/youtube/v3/videos?x=1"),
        ("POST", "/youtube/v3/videos"),
        ("DELETE", "/youtube/v3/playlists"),
    ],
)
def test_rejects_unapproved_method_or_path_before_connection(method, path):
    transport, calls = make_transport(Connection())
    with pytest.raises(ValueError):
        transport.send(method, path, bearer="synthetic-bearer")
    assert calls == []


@pytest.mark.parametrize("params", [{"access_token": "synthetic"}, {"q": "synthetic-bearer"}])
def test_authorization_cannot_be_placed_in_query(params):
    transport, calls = make_transport(Connection())
    with pytest.raises(ValueError):
        transport.send("GET", "/youtube/v3/videos", params=params, bearer="synthetic-bearer")
    assert not calls


def test_post_sends_json_and_does_not_retry():
    connection = Connection(Response(201, b'{"id":"synthetic"}'))
    transport, _ = make_transport(connection)
    status, result = transport.send(
        "POST",
        "/youtube/v3/playlists",
        body={"snippet": {"title": "test"}},
        bearer="synthetic-bearer",
    )
    assert (status, result) == (201, {"id": "synthetic"})
    assert len(connection.calls) == 1
    assert json.loads(connection.calls[0][2]) == {"snippet": {"title": "test"}}
    assert connection.calls[0][3]["Content-Type"] == "application/json"


@pytest.mark.parametrize(
    "method,path",
    [
        ("GET", f"/youtube/v3/{name}")
        for name in ("videos", "subscriptions", "playlists", "playlistItems")
    ]
    + [("POST", f"/youtube/v3/{name}") for name in ("playlists", "playlistItems")],
)
def test_exact_allowed_endpoint_set(method, path):
    connection = Connection()
    transport, _ = make_transport(connection)
    assert transport.send(method, path, bearer="synthetic-bearer") == (200, {})
    assert len(connection.calls) == 1


def test_http_error_status_is_returned_without_interpreting_provider_body():
    transport, _ = make_transport(Connection(Response(403, b'{"error": {}}')))
    assert transport.send("GET", "/youtube/v3/videos", bearer="synthetic-bearer") == (
        403,
        {"error": {}},
    )


@pytest.mark.parametrize(
    "response",
    [
        Response(302, b"{}"),
        Response(200, b"not-json"),
        Response(200, b"[]"),
        Response(200, b"{" + b"x" * 50),
    ],
)
@pytest.mark.parametrize(
    "method,path", [("GET", "/youtube/v3/videos"), ("POST", "/youtube/v3/playlistItems")]
)
def test_redirect_invalid_json_and_oversize_fail_safely(response, method, path):
    connection = Connection(response)
    transport, calls = make_transport(connection, max_body_bytes=20)
    expected = AmbiguousWriteFailure if method == "POST" else AuthorizedRequestFailure
    with pytest.raises(expected) as captured:
        transport.send(method, path, bearer="synthetic-bearer")
    assert "synthetic-bearer" not in str(captured.value)
    assert captured.value.__cause__ is None
    assert len(calls) == len(connection.calls) == 1 and connection.closed


@pytest.mark.parametrize(
    "method,path", [("GET", "/youtube/v3/videos"), ("POST", "/youtube/v3/playlistItems")]
)
def test_timeout_sanitized_and_one_dispatch(method, path):
    connection = Connection(error=TimeoutError("synthetic-bearer untrusted payload"))
    transport, _ = make_transport(connection)
    expected = AmbiguousWriteFailure if method == "POST" else AuthorizedRequestFailure
    with pytest.raises(expected) as captured:
        transport.send(method, path, bearer="synthetic-bearer")
    assert captured.value.kind == (
        AuthorizedFailureKind.AMBIGUOUS_WRITE
        if method == "POST"
        else AuthorizedFailureKind.TRANSIENT
    )
    assert "synthetic-bearer" not in str(captured.value)
    assert len(connection.calls) == 1


def test_failure_before_connection_is_not_ambiguous():
    def factory(host, *, timeout):
        raise OSError("synthetic-bearer")

    transport = FixedHostYouTubeTransport(factory)
    with pytest.raises(AuthorizedRequestFailure) as captured:
        transport.send("POST", "/youtube/v3/playlists", bearer="synthetic-bearer")
    assert captured.value.kind is AuthorizedFailureKind.TRANSIENT
    assert "synthetic-bearer" not in str(captured.value)


def test_rejects_header_injection_and_oversized_request_before_dispatch():
    transport, calls = make_transport(Connection(), max_body_bytes=20)
    with pytest.raises(ValueError):
        transport.send("GET", "/youtube/v3/videos", bearer="bad\r\nInjected: yes")
    with pytest.raises(ValueError):
        transport.send(
            "POST", "/youtube/v3/playlists", body={"title": "x" * 100}, bearer="synthetic-bearer"
        )
    assert calls == []
