"""Production MCP authorized workflows through synthetic HTTP boundaries."""

from datetime import UTC, datetime, timedelta

import anyio
from mcp import Client

from youtube_intelligence_mcp.credentials import (
    AuthorizationState,
    CredentialAuthorization,
    FakeCredentialStore,
    OAuthScope,
)
from youtube_intelligence_mcp.domain.owner import AuthenticatedOwnerContext
from youtube_intelligence_mcp.persistence import PlaylistProposal
from youtube_intelligence_mcp.providers import (
    CreatedPlaylist,
    CreatedPlaylistItem,
    FakePlaylistWriteProvider,
)
from youtube_intelligence_mcp.providers.authorized_youtube import (
    AuthorizedYouTubeProvider,
    ReadProviderRouter,
)
from youtube_intelligence_mcp.providers.video_data import PublicVideoProvider
from youtube_intelligence_mcp.transport.client_results import response_payload
from youtube_intelligence_mcp.transport.server import (
    AuthorizedReadContext,
    MCPDependencies,
    build_server,
)


class FakeHTTP:
    def __init__(self):
        self.calls = []

    def request(self, method, path, *, params=None, body=None):
        self.calls.append((method, path))
        if path.endswith("/videos"):
            return {
                "items": [
                    {
                        "id": "aaaaaaaaaaa",
                        "snippet": {
                            "title": "systems",
                            "channelId": "UC" + "a" * 22,
                            "publishedAt": "2026-01-01T00:00:00Z",
                        },
                    }
                ],
                "nextPageToken": "never-expose-this",
            }
        if path.endswith("/subscriptions"):
            return {
                "items": [
                    {"snippet": {"title": "systems", "resourceId": {"channelId": "UC" + "b" * 22}}}
                ]
            }
        if path.endswith("/playlists"):
            return {"items": [{"id": "playlist"}]}
        if path.endswith("/playlistItems"):
            return {
                "items": [
                    {
                        "snippet": {
                            "title": "systems",
                            "videoOwnerChannelId": "UC" + "a" * 22,
                            "publishedAt": "2026-02-01T00:00:00Z",
                            "resourceId": {"videoId": "bbbbbbbbbbb"},
                        }
                    }
                ]
            }
        raise AssertionError("unexpected HTTP request")


class PublicRead:
    def __init__(self):
        self.calls = []

    def __call__(self, endpoint, params):
        self.calls.append((endpoint, params))

        class PartialItems(list):
            partial = True

        return PartialItems(
            [
                {
                    "id": {"videoId": "ccccccccccc"} if endpoint == "search" else "ccccccccccc",
                    "snippet": {"title": "systems"},
                    "status": {"privacyStatus": "public"},
                }
            ]
        )


def dependencies(state=AuthorizationState.ACTIVE, budget=100):
    owner = AuthenticatedOwnerContext("owner")
    store = FakeCredentialStore(
        {"owner": CredentialAuthorization(state, frozenset({OAuthScope.YOUTUBE_READONLY}))}
    )
    http, public = FakeHTTP(), PublicRead()
    provider = ReadProviderRouter(
        AuthorizedYouTubeProvider(http, owner.value), PublicVideoProvider(public)
    )
    context = AuthorizedReadContext(store, owner, provider)
    return (
        MCPDependencies(
            authorized_context_factory=lambda: context,
            allow_offline_fixtures=False,
            read_budget_units=budget,
            hydrate_video_candidates=True,
        ),
        http,
        public,
    )


def test_authorized_mcp_preflight_and_grouped_results():
    async def scenario():
        with anyio.fail_after(15):
            for state, budget, code in [
                (AuthorizationState.MISSING, 100, "authorization_required"),
                (AuthorizationState.ACTIVE, 1, "quota_exceeded"),
            ]:
                deps, http, public = dependencies(state, budget)
                async with Client(build_server(deps), raise_exceptions=False) as client:
                    response = await client.call_tool(
                        "analyze_engagement", {"mode": "authorized_library", "max_playlists": 1}
                    )
                    assert response_payload(response)["error"]["code"] == code
                assert not http.calls and not public.calls
            deps, http, public = dependencies()
            async with Client(build_server(deps), raise_exceptions=False) as client:
                response = await client.call_tool(
                    "analyze_engagement",
                    {
                        "mode": "authorized_library",
                        "max_playlists": 1,
                        "time_basis": "published_at",
                    },
                )
                data = response_payload(response)["data"]
                assert data["item_count"] == 2 and data["subscription_channel_count"] == 1
                assert data["channels"][0]["proportion"] == 1.0
                assert (
                    data["trends"]["dated_records"] == 1
                    and data["trends"]["missing_date_records"] == 1
                )
                assert data["partial"] is True and "never-expose-this" not in str(data)
                rec = await client.call_tool(
                    "recommend_videos", {"topic": "systems", "max_playlists": 1}
                )
                ranked = response_payload(rec)["data"]
                assert ranked["items"] and ranked["partial"] and ranked["library_partial"]
                assert ranked["partial_sources"] == ["authorized_library", "public_candidates"]
                assert [call[0] for call in public.calls] == ["search", "videos"]
                before = (len(http.calls), len(public.calls))
                invalid = await client.call_tool(
                    "analyze_engagement",
                    {"mode": "authorized_library", "samples": {}, "max_playlists": 1},
                )
                assert response_payload(invalid)["error"]["code"] == "validation_error"
                assert (len(http.calls), len(public.calls)) == before

    anyio.run(scenario, backend="trio")


def test_authorized_mcp_rejects_mismatched_owner_and_replay():
    async def scenario():
        with anyio.fail_after(15):
            deps, http, _ = dependencies()
            now = datetime.now(UTC)
            deps.now = lambda: now
            deps.store.create_proposal(
                PlaylistProposal(
                    "p",
                    "different-owner",
                    {"title": "synthetic", "privacy": "private"},
                    ("aaaaaaaaaaa",),
                    60,
                    "a" * 64,
                    now,
                    now + timedelta(minutes=5),
                )
            )
            deps.store.create_proposal(
                PlaylistProposal(
                    "valid",
                    "owner",
                    {"title": "synthetic", "privacy": "private"},
                    ("aaaaaaaaaaa",),
                    60,
                    "b" * 64,
                    now,
                    now + timedelta(minutes=5),
                )
            )
            writer = FakePlaylistWriteProvider(
                create_outcomes=[CreatedPlaylist("playlist", "https://example.test/playlist")],
                insert_outcomes=[CreatedPlaylistItem("item")],
            )
            original = deps.authorized_context_factory()
            original.credentials.authorizations["owner"] = CredentialAuthorization(
                AuthorizationState.ACTIVE, frozenset({OAuthScope.YOUTUBE})
            )
            deps.authorized_context_factory = lambda: AuthorizedReadContext(
                original.credentials, original.owner, original.provider, writer
            )
            async with Client(build_server(deps), raise_exceptions=False) as client:
                result = await client.call_tool(
                    "create_playlist",
                    {"proposal_id": "p", "content_hash": "a" * 64, "confirmed": True},
                )
                assert response_payload(result)["error"]["code"] == "confirmation_mismatch"
                assert writer.create_calls == []
                confirmation = {"proposal_id": "valid", "content_hash": "b" * 64, "confirmed": True}
                assert not (await client.call_tool("create_playlist", confirmation)).is_error
                replay = await client.call_tool("create_playlist", confirmation)
                assert response_payload(replay)["error"]["code"] == "proposal_consumed"
            assert len(writer.create_calls) == 1 and http.calls == []

    anyio.run(scenario, backend="trio")


def test_live_mode_without_context_refuses_authorized_reads_and_writes():
    async def scenario():
        with anyio.fail_after(15):
            deps = MCPDependencies(allow_offline_fixtures=False)
            now = datetime.now(UTC)
            deps.now = lambda: now
            deps.store.create_proposal(
                PlaylistProposal(
                    "p",
                    "owner",
                    {"title": "synthetic", "privacy": "private"},
                    ("aaaaaaaaaaa",),
                    60,
                    "a" * 64,
                    now,
                    now + timedelta(minutes=5),
                )
            )
            async with Client(build_server(deps), raise_exceptions=False) as client:
                for tool, args in (
                    ("recommend_videos", {"topic": "systems"}),
                    ("analyze_engagement", {"mode": "authorized_library"}),
                    (
                        "create_playlist",
                        {"proposal_id": "p", "content_hash": "a" * 64, "confirmed": True},
                    ),
                ):
                    result = await client.call_tool(tool, args)
                    assert response_payload(result)["error"]["code"] == "authorization_required"

    anyio.run(scenario, backend="trio")
