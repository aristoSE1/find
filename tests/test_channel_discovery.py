import pytest

from youtube_intelligence_mcp.application.channel_discovery import find_channels
from youtube_intelligence_mcp.domain.channel_references import channel_reference
from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode, ProviderFailureKind
from youtube_intelligence_mcp.providers import ProviderFailure
from youtube_intelligence_mcp.providers.channel_data import fixture_channel_api
from youtube_intelligence_mcp.transport.server import MCPDependencies

SOURCE = "UC" + "a" * 22


@pytest.mark.parametrize(
    "reference",
    [
        SOURCE,
        "@SystemsLab",
        "https://youtube.com/@SystemsLab/",
        f"https://www.youtube.com/channel/{SOURCE}?feature=share",
    ],
)
def test_resolution_ranking_and_result_limit(reference):
    calls = []

    def read(resource, params):
        calls.append((resource, params))
        return fixture_channel_api(resource, params)

    data = find_channels(read, MCPDependencies().quota_policy, 27, reference, 1, 2, 1)
    assert data["source_channel_id"] == SOURCE
    assert data["estimated_quota_units"] == 27
    assert len(calls) == 9
    assert len(data["items"]) == 1
    item = data["items"][0]
    assert item["url"] == "https://www.youtube.com/channel/UC" + "b" * 22
    assert item["title"] == "Systems Workshop"
    assert item["score"] > 0
    assert "upload_metadata_similarity" in item["explanation"]
    assert all(p["maxResults"] == 1 for r, p in calls if r == "playlistItems")


@pytest.mark.parametrize(
    "bad",
    [
        "https://youtube.com.evil/@SystemsLab",
        "https://youtube.com/watch?v=x",
        "https://youtube.com/channel/@SystemsLab",
        "@bad/handle",
        "UCshort",
    ],
)
def test_malformed_channel(bad):
    with pytest.raises(DomainError):
        channel_reference(bad)


def test_insufficient_budget_makes_zero_calls():
    with pytest.raises(DomainError) as exc:
        find_channels(
            lambda *_: pytest.fail("Unexpected read"),
            MCPDependencies().quota_policy,
            26,
            SOURCE,
            1,
            2,
            1,
        )
    assert exc.value.code == ErrorCode.QUOTA_EXCEEDED


def test_hidden_uploads_do_not_exclude_channel_or_stop_other_candidates():
    def read(resource, params):
        if resource == "playlistItems" and params["playlistId"] == "UU" + "b" * 22:
            raise ProviderFailure(ProviderFailureKind.ENTITY_UNAVAILABLE)
        return fixture_channel_api(resource, params)

    data = find_channels(read, MCPDependencies().quota_policy, 27, SOURCE, 2, 2, 1)
    assert len(data["items"]) == 2
    assert data["items"][0]["explanation"] == ["title_similarity"]


def test_public_api_request_and_rate_limit_mapping(monkeypatch):
    import json
    from unittest.mock import Mock

    from youtube_intelligence_mcp.providers import channel_data

    connection = Mock()
    connect = Mock(return_value=connection)
    monkeypatch.setattr(channel_data, "HTTPSConnection", connect)
    response = connection.getresponse.return_value
    response.status = 200
    response.read.return_value = json.dumps({"items": [{"id": SOURCE}]}).encode()
    api = channel_data.PublicChannelAPI("fixture")
    assert api("channels", {"forHandle": "@SystemsLab"}) == [{"id": SOURCE}]
    connect.assert_called_once_with("www.googleapis.com", timeout=8)
    connection.request.assert_called_once_with(
        "GET", "/youtube/v3/channels?forHandle=%40SystemsLab", headers={"X-Goog-Api-Key": "fixture"}
    )
    response.status = 403
    response.read.return_value = b'{"error":{"errors":[{"reason":"quotaExceeded"}]}}'
    with pytest.raises(ProviderFailure) as exc:
        api("search", {"q": "systems"})
    assert exc.value.kind is ProviderFailureKind.QUOTA_EXCEEDED
    assert connection.close.call_count == 2


@pytest.mark.parametrize(
    ("failure", "attempts", "waits"),
    [
        (ProviderFailureKind.RATE_LIMITED, 3, [0.5, 0.5]),
        (ProviderFailureKind.PERMISSION_DENIED, 1, []),
    ],
)
def test_channel_search_retries_only_transient_failures_within_reserved_budget(
    failure, attempts, waits
):
    from youtube_intelligence_mcp.providers import RetryExecutor, RetryPolicy

    class Clock:
        def __init__(self):
            self.waits = []

        def sleep(self, seconds):
            self.waits.append(seconds)

    calls = []
    clock = Clock()

    def read(resource, params):
        calls.append(resource)
        if resource == "search":
            raise ProviderFailure(failure, retry_after_seconds=0.5)
        return fixture_channel_api(resource, params)

    retry = RetryExecutor(RetryPolicy(3, 0.25, 1), clock, lambda delay: delay)
    with pytest.raises(ProviderFailure) as captured:
        find_channels(
            read, MCPDependencies().quota_policy, 9, SOURCE, 1, 2, 0, retry_executor=retry
        )

    assert captured.value.kind is failure
    assert calls == ["channels"] + ["search"] * attempts
    assert clock.waits == waits
