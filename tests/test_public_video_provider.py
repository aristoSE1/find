"""Offline official public video adapter checks (FR-1, FR-6)."""

import json
import sys
import traceback
from concurrent.futures import ThreadPoolExecutor

import anyio
import pytest
from mcp import Client

from youtube_intelligence_mcp.application import (
    PublicReadOperationsConfig,
    VideoCandidateDiscoveryConfig,
    VideoCandidateDiscoveryService,
    VideoDiscoveryService,
)
from youtube_intelligence_mcp.application.video_filters import VideoSimilarityFilters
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
            {"source_video_id": "dQw4w9WgXcQ", "limit": 5, "query": "Systems"},
        )
    )
    assert source.records[0]["title"] == "Systems"
    assert candidates.records[0]["video_id"] == "aaaaaaaaaaa"
    assert calls[1][1]["q"] == "Systems"


@pytest.mark.parametrize(
    "resource", [ProviderOperation.VIDEO_METADATA, ProviderOperation.VIDEO_SEARCH]
)
def test_projection_uses_declared_audio_language_only(resource) -> None:
    def read(endpoint, params):
        return [
            {
                "id": "dQw4w9WgXcQ",
                "snippet": {"defaultAudioLanguage": "en-US", "defaultLanguage": "fr"},
            }
        ]

    provider = PublicVideoProvider(read)
    request = ProviderRequest(
        resource, ProviderAccess.PUBLIC, {"video_id": "dQw4w9WgXcQ", "query": "q", "limit": 1}
    )
    assert provider.execute_read(request).records[0]["default_audio_language"] == "en-US"
    provider = PublicVideoProvider(
        lambda endpoint, params: [{"id": "dQw4w9WgXcQ", "snippet": {"defaultLanguage": "fr"}}]
    )
    assert provider.execute_read(request).records[0]["default_audio_language"] is None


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


def test_bounded_metadata_batch_projects_duration_and_audio() -> None:
    calls = []

    def read(resource, params):
        calls.append((resource, params))
        return [
            {
                "id": "aaaaaaaaaaa",
                "snippet": {"defaultAudioLanguage": "en"},
                "contentDetails": {"duration": "PT2M"},
                "status": {"privacyStatus": "public"},
            },
            {
                "id": "bbbbbbbbbbb",
                "snippet": {"defaultLanguage": "fr"},
                "contentDetails": {"duration": "bad"},
                "status": {"privacyStatus": "private"},
            },
        ]

    provider = PublicVideoProvider(read)
    response = provider.execute_read(
        ProviderRequest(
            ProviderOperation.VIDEO_METADATA,
            ProviderAccess.PUBLIC,
            {"video_ids": ["aaaaaaaaaaa", "bbbbbbbbbbb"]},
        )
    )
    assert calls == [
        ("videos", {"part": "snippet,contentDetails,status", "id": "aaaaaaaaaaa,bbbbbbbbbbb"})
    ]
    assert response.records[0]["duration_seconds"] == 120
    assert response.records[0]["default_audio_language"] == "en"
    assert response.records[1]["duration_seconds"] is None
    assert response.records[1]["default_audio_language"] is None
    assert response.records[1]["available"] is False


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


@pytest.mark.parametrize("items", [[], [{"id": {"videoId": "aaaaaaaaaaa"}, "snippet": {}}]])
def test_public_search_preserves_only_safe_continuation_presence(monkeypatch, items):
    FakeConnection.calls = []
    FakeConnection.status = 200
    FakeConnection.payload = {"items": items, "nextPageToken": "sensitive-page-token"}
    monkeypatch.setattr(
        "youtube_intelligence_mcp.providers.channel_data.HTTPSConnection", FakeConnection
    )
    provider = PublicVideoProvider(PublicChannelAPI("synthetic-key"))
    response = provider.execute_read(
        ProviderRequest(
            ProviderOperation.VIDEO_SEARCH, ProviderAccess.PUBLIC, {"query": "systems", "limit": 1}
        )
    )
    assert response.partial is True
    assert len(response.records) == len(items)
    assert "sensitive-page-token" not in repr(response)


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


@pytest.mark.parametrize("items", [None, [None], "bad"])
def test_malformed_success_response_is_safe(monkeypatch, items):
    FakeConnection.status = 200
    FakeConnection.payload = {"items": items}
    monkeypatch.setattr(
        "youtube_intelligence_mcp.providers.channel_data.HTTPSConnection", FakeConnection
    )
    with pytest.raises(ProviderFailure) as raised:
        PublicChannelAPI("synthetic-key")("videos", {"part": "snippet"})
    assert raised.value.kind is ProviderFailureKind.TRANSIENT_FAILURE


def test_wrong_source_identity_cannot_supply_search_query():
    provider = PublicVideoProvider(
        lambda resource, params: [{"id": "aaaaaaaaaaa", "snippet": {"title": "old title"}}]
    )
    with pytest.raises(ProviderFailure):
        provider.execute_read(
            ProviderRequest(
                ProviderOperation.VIDEO_METADATA, ProviderAccess.PUBLIC, {"video_id": "dQw4w9WgXcQ"}
            )
        )


def test_concurrent_and_repeated_searches_use_only_their_explicit_query():
    def read(resource, params):
        return [{"id": {"videoId": "aaaaaaaaaaa"}, "snippet": {"title": params["q"]}}]

    provider = PublicVideoProvider(read)

    def search(query):
        request = ProviderRequest(
            ProviderOperation.VIDEO_SEARCH,
            ProviderAccess.PUBLIC,
            {"source_video_id": "dQw4w9WgXcQ", "limit": 1, "query": query},
        )
        return provider.execute_read(request).records[0]["title"]

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(search, ["first", "second", "first"])) == ["first", "second", "first"]
    with pytest.raises(ProviderFailure):
        search("")


def test_timeout_details_are_suppressed(monkeypatch):
    class TimedOut(FakeConnection):
        def request(self, method, path, headers):
            raise TimeoutError(headers["X-Goog-Api-Key"])

    monkeypatch.setattr("youtube_intelligence_mcp.providers.channel_data.HTTPSConnection", TimedOut)
    api = PublicChannelAPI("synthetic-key")
    with pytest.raises(ProviderFailure) as raised:
        api("videos", {"part": "snippet"})
    assert raised.value.kind is ProviderFailureKind.TRANSIENT_FAILURE
    assert "synthetic-key" not in "".join(traceback.format_exception(raised.value))


def test_live_stdio_selects_real_provider_and_official_quota_costs(monkeypatch, tmp_path):
    from youtube_intelligence_mcp.transport import stdio

    captured = []

    class Server:
        def run_stdio_async(self):
            pass

    def build(deps):
        captured.append(deps)
        return Server()

    monkeypatch.setenv("YOUTUBE_API_KEY", "synthetic-key")
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "server",
            "--live-channels",
            "--read-budget",
            "101",
            "--database-path",
            str(tmp_path / "state.sqlite3"),
        ],
    )
    monkeypatch.setattr(stdio, "build_server", build)
    monkeypatch.setattr(stdio.anyio, "run", lambda *args, **kwargs: None)
    stdio.main()
    deps = captured[0]
    assert isinstance(deps.video_provider, PublicVideoProvider)
    assert isinstance(deps.channel_read, PublicChannelAPI)
    assert deps.quota_policy.cost_for(ProviderOperation.VIDEO_SEARCH) == 100
    assert deps.read_budget_units == 101


def test_live_composition_reserves_all_attempts_before_http(monkeypatch):
    from youtube_intelligence_mcp.transport.server import MCPDependencies, MCPServerComposition

    FakeConnection.calls = []
    monkeypatch.setattr(
        "youtube_intelligence_mcp.providers.channel_data.HTTPSConnection", FakeConnection
    )
    deps = MCPDependencies(
        video_provider=PublicVideoProvider(PublicChannelAPI("synthetic-key")),
        read_budget_units=101,
        quota_policy=QuotaPolicy(
            {ProviderOperation.VIDEO_METADATA: 1, ProviderOperation.VIDEO_SEARCH: 100}
        ),
    )
    with pytest.raises(DomainError) as raised:
        MCPServerComposition(deps)._find_similar_videos(
            "dQw4w9WgXcQ", 1, VideoSimilarityFilters(), "test-correlation"
        )
    assert raised.value.code is ErrorCode.QUOTA_EXCEEDED
    assert FakeConnection.calls == []


def test_live_composition_retries_with_full_reservation():
    from youtube_intelligence_mcp.transport.server import MCPDependencies, MCPServerComposition

    calls = []

    def read(resource, params):
        calls.append(resource)
        if len(calls) < 3:
            raise ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE)
        if resource == "videos":
            return [{"id": "dQw4w9WgXcQ", "snippet": {"title": "Systems"}}]
        return []

    deps = MCPDependencies(
        video_provider=PublicVideoProvider(read),
        read_budget_units=303,
        public_read_config=PublicReadOperationsConfig(daily_quota_budget=303),
        quota_policy=QuotaPolicy(
            {ProviderOperation.VIDEO_METADATA: 1, ProviderOperation.VIDEO_SEARCH: 100}
        ),
    )
    result = MCPServerComposition(deps)._find_similar_videos(
        "dQw4w9WgXcQ", 1, VideoSimilarityFilters(), "test-correlation"
    )
    assert calls == ["videos", "videos", "videos", "search"]
    assert result["estimated_quota_units"] == 303


def test_mcp_client_to_ranked_result_through_fake_http(monkeypatch):
    from youtube_intelligence_mcp.transport.client_results import response_payload
    from youtube_intelligence_mcp.transport.server import MCPDependencies, build_server

    class VideoConnection(FakeConnection):
        def request(self, method, path, headers):
            super().request(method, path, headers)
            self.path = path

        def read(self):
            if self.path.startswith("/youtube/v3/videos?"):
                items = [{"id": "dQw4w9WgXcQ", "snippet": {"title": "Systems"}}]
            else:
                items = [{"id": {"videoId": "aaaaaaaaaaa"}, "snippet": {"title": "Systems"}}]
            return json.dumps({"items": items}).encode()

    VideoConnection.status = 200
    VideoConnection.calls = []
    monkeypatch.setattr(
        "youtube_intelligence_mcp.providers.channel_data.HTTPSConnection", VideoConnection
    )
    deps = MCPDependencies(
        video_provider=PublicVideoProvider(PublicChannelAPI("synthetic-key")),
        read_budget_units=303,
        public_read_config=PublicReadOperationsConfig(daily_quota_budget=303),
        quota_policy=QuotaPolicy(
            {ProviderOperation.VIDEO_METADATA: 1, ProviderOperation.VIDEO_SEARCH: 100}
        ),
    )

    async def scenario():
        async with Client(build_server(deps), raise_exceptions=False) as client:
            result = await client.call_tool(
                "find_similar_videos", {"video_reference": "dQw4w9WgXcQ", "limit": 1}
            )
            assert not result.is_error
            data = response_payload(result)["data"]
            assert data["items"][0]["video_id"] == "aaaaaaaaaaa"
            assert data["estimated_quota_units"] == 303

    anyio.run(scenario, backend="trio")
    assert len(VideoConnection.calls) == 2
