"""Concurrent confirmations cannot create duplicate writes or phantom quota charges."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from threading import Barrier, Lock

from youtube_intelligence_mcp.application import PlaylistWriteService, PublicReadOperationsConfig
from youtube_intelligence_mcp.credentials import (
    AuthorizationState,
    CredentialAuthorization,
    FakeCredentialStore,
    OAuthScope,
)
from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode
from youtube_intelligence_mcp.domain.owner import AuthenticatedOwnerContext
from youtube_intelligence_mcp.persistence import PlaylistProposal
from youtube_intelligence_mcp.providers import (
    CreatedPlaylist,
    CreatedPlaylistItem,
    FakePlaylistWriteProvider,
    FakeYouTubeProvider,
)
from youtube_intelligence_mcp.transport.server import (
    AuthorizedReadContext,
    MCPDependencies,
    MCPServerComposition,
)


def test_concurrent_preparations_settle_zero_dispatch_loser_without_pending_charge(monkeypatch):
    owner = AuthenticatedOwnerContext("synthetic-owner")
    credentials = FakeCredentialStore(
        {
            owner.value: CredentialAuthorization(
                AuthorizationState.ACTIVE, frozenset({OAuthScope.YOUTUBE})
            )
        }
    )
    writer = FakePlaylistWriteProvider(
        create_outcomes=[CreatedPlaylist("synthetic", "https://example.test/p")],
        insert_outcomes=[CreatedPlaylistItem("item")],
    )
    context = AuthorizedReadContext(credentials, owner, FakeYouTubeProvider(), writer)
    now = datetime(2026, 11, 30, tzinfo=UTC)
    deps = MCPDependencies(
        authorized_context_factory=lambda: context,
        allow_offline_fixtures=False,
        now=lambda: now,
        public_read_config=PublicReadOperationsConfig(daily_quota_budget=200),
    )
    deps.store.create_proposal(
        PlaylistProposal(
            "p",
            owner.value,
            {"title": "synthetic", "privacy": "private"},
            ("aaaaaaaaaaa",),
            60,
            "a" * 64,
            now,
            now + timedelta(minutes=5),
        )
    )
    composition = MCPServerComposition(deps)
    original, barrier, lock = PlaylistWriteService.prepare, Barrier(2), Lock()
    prepared_count = 0

    def synchronized_prepare(self, confirmation, budget):
        nonlocal prepared_count
        value = original(self, confirmation, budget)
        with lock:
            position = prepared_count
            prepared_count += 1
        if position < 2:
            barrier.wait(timeout=5)
        return value

    monkeypatch.setattr(PlaylistWriteService, "prepare", synchronized_prepare)

    def confirm():
        try:
            return composition._create_playlist("p", "a" * 64, True)
        except DomainError as error:
            return error.code

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            futures = [pool.submit(confirm) for _ in range(2)]
            results = [future.result(timeout=10) for future in futures]
        assert sum(isinstance(result, dict) for result in results) == 1
        assert ErrorCode.PROPOSAL_CONSUMED in results
        assert len(writer.create_calls) == 1 and len(writer.insert_calls) == 1
        entries = deps.store.list_quota_entries("public-read:2026-11-30")
        assert sorted(entry.consumed_units for entry in entries) == [0, 100]
        summary = deps.store.quota_summary("public-read:2026-11-30")
        assert summary["pending_reserved_units"] == 0
        assert summary["settled_attempted_units"] == 100
        assert summary["state_counts"] == {"succeeded": 1, "failed": 1}
    finally:
        deps.store.close()
