"""Topic-only MCP planning through real public adapters and synthetic HTTPS."""

import json
from datetime import UTC, datetime

import anyio
from mcp import Client

from youtube_intelligence_mcp.application import PublicReadOperationsConfig
from youtube_intelligence_mcp.credentials import (
    AuthorizationState,
    CredentialAuthorization,
    FakeCredentialStore,
    OAuthScope,
)
from youtube_intelligence_mcp.domain.owner import AuthenticatedOwnerContext
from youtube_intelligence_mcp.providers import (
    CreatedPlaylist,
    CreatedPlaylistItem,
    FakePlaylistWriteProvider,
    ProviderOperation,
    QuotaPolicy,
)
from youtube_intelligence_mcp.providers.channel_data import PublicChannelAPI
from youtube_intelligence_mcp.providers.video_data import PublicVideoProvider
from youtube_intelligence_mcp.transport.client_results import response_payload
from youtube_intelligence_mcp.transport.server import (
    AuthorizedReadContext,
    MCPDependencies,
    build_server,
)


class HTTPS:
    calls = []

    def __init__(self, host, timeout):
        assert host == "www.googleapis.com"

    def request(self, method, path, headers):
        self.calls.append(path)
        self.path = path

    def getresponse(self):
        path = self.path

        class Response:
            status = 200

            def read(self):
                if "/search?" in path:
                    payload = {
                        "items": [
                            {"id": {"videoId": "aaaaaaaaaaa"}, "snippet": {"title": "systems"}}
                        ],
                        "nextPageToken": "private-marker",
                    }
                else:
                    payload = {
                        "items": [
                            {
                                "id": "aaaaaaaaaaa",
                                "snippet": {"title": "systems", "defaultAudioLanguage": "en-US"},
                                "contentDetails": {"duration": "PT5M"},
                                "status": {"privacyStatus": "public"},
                            }
                        ]
                    }
                return json.dumps(payload).encode()

        return Response()

    def close(self):
        pass


def test_topic_plan_real_public_adapters_quota_partial_and_confirmation(monkeypatch):
    monkeypatch.setattr("youtube_intelligence_mcp.providers.channel_data.HTTPSConnection", HTTPS)

    async def scenario():
        with anyio.fail_after(15):
            for daily, budget in [(14, 100), (100, 14)]:
                HTTPS.calls = []
                deps = setup(daily, budget)
                async with Client(build_server(deps), raise_exceptions=False) as client:
                    result = await client.call_tool("plan_playlist", arguments())
                    assert response_payload(result)["error"]["code"] == "quota_exceeded"
                assert HTTPS.calls == []
            HTTPS.calls = []
            deps = setup(15, 15)
            async with Client(build_server(deps), raise_exceptions=False) as client:
                result = await client.call_tool("plan_playlist", arguments())
                data = response_payload(result)["data"]
                assert data["estimated_read_quota_units"] == 15
                assert data["items"][0]["duration_seconds"] == 300
                assert data["constraint_status"]["language"] == "satisfied"
                assert data["partial"] is True and "private-marker" not in str(data)
                assert (
                    len(HTTPS.calls) == 2
                    and "/search?" in HTTPS.calls[0]
                    and "/videos?" in HTTPS.calls[1]
                )
                writer = deps.authorized_context_factory().write_provider
                assert writer.create_calls == []
                rejected = await client.call_tool(
                    "create_playlist",
                    {
                        "proposal_id": data["proposal_id"],
                        "content_hash": data["content_hash"],
                        "confirmed": False,
                    },
                )
                assert rejected.is_error and writer.create_calls == []
                created = await client.call_tool(
                    "create_playlist",
                    {
                        "proposal_id": data["proposal_id"],
                        "content_hash": data["content_hash"],
                        "confirmed": True,
                    },
                )
                assert not created.is_error and len(writer.create_calls) == 1

    anyio.run(scenario, backend="trio")


def arguments():
    return {
        "topic": "systems",
        "target_total_minutes": 5,
        "max_video_minutes": 5,
        "language": "en",
    }


def setup(daily, budget):
    owner = AuthenticatedOwnerContext("owner")
    credentials = FakeCredentialStore(
        {
            "owner": CredentialAuthorization(
                AuthorizationState.ACTIVE,
                frozenset({OAuthScope.YOUTUBE_READONLY, OAuthScope.YOUTUBE}),
            )
        }
    )
    writer = FakePlaylistWriteProvider(
        create_outcomes=[CreatedPlaylist("p", "https://example.test/p")],
        insert_outcomes=[CreatedPlaylistItem("i")],
    )
    public = PublicVideoProvider(PublicChannelAPI("synthetic-key"))
    context = AuthorizedReadContext(credentials, owner, public, writer)
    costs = {op: 1 for op in ProviderOperation}
    costs[ProviderOperation.VIDEO_SEARCH] = 2
    costs[ProviderOperation.VIDEO_METADATA] = 3
    return MCPDependencies(
        video_provider=public,
        hydrate_video_candidates=True,
        authorized_context_factory=lambda: context,
        allow_offline_fixtures=False,
        quota_policy=QuotaPolicy(costs),
        read_budget_units=budget,
        public_read_config=PublicReadOperationsConfig(daily_quota_budget=daily),
        now=lambda: datetime(2026, 11, 30, tzinfo=UTC),
    )
