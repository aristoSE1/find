"""Offline official public video adapter checks (FR-1, FR-6)."""

import json
import sys
import traceback

import pytest

from youtube_intelligence_mcp.application import (
    VideoCandidateDiscoveryConfig,
    VideoCandidateDiscoveryService,
    VideoDiscoveryService,
)
from youtube_intelligence_mcp.domain import DomainError, ErrorCode
from youtube_intelligence_mcp.domain.errors import ProviderFailureKind
from youtube_intelligence_mcp.providers import (
    PreflightedReadExecutor,
    ProviderAccess,
    ProviderFailure,
    ProviderOperation,
    ProviderRequest,
    QuotaPolicy,
    RetryExecutor,
    RetryPolicy,
)
from youtube_intelligence_mcp.providers.channel_data import PublicChannelAPI
from youtube_intelligence_mcp.providers.video_data import PublicVideoProvider


def test_metadata_and_search_normalize_official_responses() -> None:
    calls = []

    def read(resource, params):
        calls.append((resource, params))
        if resource == "videos":
            return [{"id": "dQw4w9WgXcQ", "snippet": {"title": "Systems"}}]
        return [{"id": {"videoId": "aaaaaaaaaaa"}, "snippet": {"title": "Systems 2"}}]

    provider = PublicVideoProvider(read)
    source = provider.execute_read(
        ProviderRequest(
            ProviderOperation.VIDEO_METADATA, ProviderAccess.PUBLIC, {"video_id": "dQw4w9WgXcQ"}
        )
    )
    candidates = provider.execute_read(
        ProviderRequest(
            ProviderOperation.VIDEO_SEARCH,
            ProviderAccess.PUBLIC,
            {"source_video_id": "dQw4w9WgXcQ", "limit": 5},
        )
    )
    assert source.records[0]["title"] == "Systems"
    assert candidates.records[0]["video_id"] == "aaaaaaaaaaa"
    assert calls[1][1]["q"] == "Systems"


class FakeConnection:
    calls = []
    status = 200
    payload = {}

    def __init__(self, host, timeout):
        self.host = host

    def request(self, method, path, headers):
        self.calls.append((self.host, method, path, headers))

    def getresponse(self):
        return self

    def read(self):
        return json.dumps(self.payload).encode()

    def close(self):
        pass


def test_official_http_request_and_response(monkeypatch):
    FakeConnection.calls = []
    FakeConnection.status = 200
    FakeConnection.payload = {"items": [{"id": "dQw4w9WgXcQ", "snippet": {"title": "A"}}]}
    monkeypatch.setattr(
        "youtube_intelligence_mcp.providers.channel_data.HTTPSConnection", FakeConnection
    )
    provider = PublicVideoProvider(PublicChannelAPI("synthetic-key"))
    result = provider.execute_read(
        ProviderRequest(
            ProviderOperation.VIDEO_METADATA, ProviderAccess.PUBLIC, {"video_id": "dQw4w9WgXcQ"}
        )
    )
    host, method, path, headers = FakeConnection.calls[0]
    assert (host, method) == ("www.googleapis.com", "GET")
    assert path.startswith("/youtube/v3/videos?") and "id=dQw4w9WgXcQ" in path
    assert "synthetic-key" not in path
    assert headers["X-Goog-Api-Key"] == "synthetic-key"
    assert result.records[0]["title"] == "A"


def test_quota_rejection_never_opens_http_connection(monkeypatch):
    FakeConnection.calls = []
    monkeypatch.setattr(
        "youtube_intelligence_mcp.providers.channel_data.HTTPSConnection", FakeConnection
    )

    class Clock:
        def sleep(self, seconds):
            pytest.fail("quota rejection must not retry")

    executor = PreflightedReadExecutor(
        PublicVideoProvider(PublicChannelAPI("synthetic-key")),
        QuotaPolicy({ProviderOperation.VIDEO_METADATA: 1, ProviderOperation.VIDEO_SEARCH: 100}),
        RetryExecutor(RetryPolicy(1, 0, 0), Clock(), lambda delay: delay),
    )
    service = VideoCandidateDiscoveryService(executor, VideoCandidateDiscoveryConfig(100))
    with pytest.raises(DomainError) as raised:
        service.find(VideoDiscoveryService.prepare("dQw4w9WgXcQ"))
    assert raised.value.code is ErrorCode.QUOTA_EXCEEDED
    assert FakeConnection.calls == []


def test_http_error_does_not_expose_key_or_response(monkeypatch):
    FakeConnection.status = 403
    FakeConnection.payload = {
        "error": {
            "message": "synthetic-key sensitive-response",
            "errors": [{"reason": "quotaExceeded"}],
        }
    }
    monkeypatch.setattr(
        "youtube_intelligence_mcp.providers.channel_data.HTTPSConnection", FakeConnection
    )
    api = PublicChannelAPI("synthetic-key")
    with pytest.raises(ProviderFailure) as raised:
        api("videos", {"part": "snippet"})
    assert raised.value.kind is ProviderFailureKind.QUOTA_EXCEEDED
    rendered = "".join(traceback.format_exception(raised.value))
    assert "synthetic-key" not in rendered and "sensitive-response" not in rendered


def test_transport_exception_details_are_suppressed(monkeypatch):
    class BrokenConnection(FakeConnection):
        def request(self, method, path, headers):
            raise OSError(headers["X-Goog-Api-Key"])

    monkeypatch.setattr(
        "youtube_intelligence_mcp.providers.channel_data.HTTPSConnection", BrokenConnection
    )
    api = PublicChannelAPI("synthetic-key")
    with pytest.raises(ProviderFailure) as raised:
        api("videos", {"part": "snippet"})
    assert raised.value.kind is ProviderFailureKind.TRANSIENT_FAILURE
    assert "synthetic-key" not in "".join(traceback.format_exception(raised.value))


def test_live_stdio_selects_real_provider_and_official_quota_costs(monkeypatch):
    from youtube_intelligence_mcp.transport import stdio

    captured = []

    class Server:
        def run_stdio_async(self):
            pass

    def build(deps):
        captured.append(deps)
        return Server()

    monkeypatch.setenv("YOUTUBE_API_KEY", "synthetic-key")
    monkeypatch.setattr(sys, "argv", ["server", "--live-channels", "--read-budget", "101"])
    monkeypatch.setattr(stdio, "build_server", build)
    monkeypatch.setattr(stdio.anyio, "run", lambda *args, **kwargs: None)
    stdio.main()
    deps = captured[0]
    assert isinstance(deps.video_provider, PublicVideoProvider)
    assert isinstance(deps.channel_read, PublicChannelAPI)
    assert deps.quota_policy.cost_for(ProviderOperation.VIDEO_SEARCH) == 100
    assert deps.read_budget_units == 101
