"""Deterministic temporary-SQLite coverage for DR-1 through DR-5."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import Thread

import pytest

from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode
from youtube_intelligence_mcp.persistence import (
    AuthorizedLibraryEntry,
    CacheEntry,
    ClearScope,
    OperationState,
    PlaylistProposal,
    ProposalStatus,
    QuotaLedgerEntry,
    SqliteStore,
)

NOW = datetime(2026, 11, 14, 12, 0, tzinfo=UTC)


@pytest.fixture
def store(tmp_path: Path) -> SqliteStore:
    database = SqliteStore(tmp_path / "local.sqlite3")
    yield database
    database.close()


def make_proposal(
    expires_at: datetime = NOW + timedelta(minutes=10),
) -> PlaylistProposal:
    return PlaylistProposal(
        "proposal-1",
        "owner-example",
        {"topic": "science"},
        ("video-a", "video-b"),
        720,
        "a" * 64,
        NOW,
        expires_at,
    )


def test_migration_creates_required_tables_without_credential_storage(
    store: SqliteStore,
) -> None:
    expected_tables = {
        "cache_entries",
        "authorized_library_entries",
        "quota_ledger_entries",
        "playlist_proposals",
        "operation_state",
    }

    assert store.schema_version == 2
    assert expected_tables.issubset(store.table_names())
    assert not {"credentials", "tokens", "oauth"}.intersection(store.table_names())


def test_cache_expiry_and_local_library_quota_records(store: SqliteStore) -> None:
    active = CacheEntry(
        "videos.list",
        "video-a",
        "v1",
        NOW,
        NOW + timedelta(minutes=1),
        {"title": "Example"},
    )
    expired = CacheEntry(
        "videos.list",
        "video-b",
        "v1",
        NOW - timedelta(minutes=2),
        NOW,
        {},
    )
    store.put_cache_entry(active)
    store.put_cache_entry(expired)
    store.put_authorized_library_entry(
        AuthorizedLibraryEntry(
            "owner-example",
            "liked",
            "video-a",
            NOW,
            {"category": "Education"},
        )
    )
    store.record_quota_entry(
        QuotaLedgerEntry("2026-11-14", "video_metadata", 1, 1, NOW)
    )

    assert store.get_cache_entry("videos.list", "video-a", "v1", NOW) == active
    assert store.get_cache_entry("videos.list", "video-b", "v1", NOW) is None
    assert len(store.list_authorized_library_entries("owner-example")) == 1
    assert len(store.list_quota_entries("2026-11-14")) == 1
    # Expired lookup is read-only; cleanup owns physical removal explicitly.
    assert store.cleanup_expired_cache(NOW + timedelta(minutes=2)) == 2


def test_proposal_is_immutable_single_use_and_records_partial_outcome(
    store: SqliteStore,
) -> None:
    proposal = make_proposal()
    store.create_proposal(proposal)
    with pytest.raises(ValueError):
        store.create_proposal(proposal)

    started = store.begin_proposal_operation(proposal.proposal_id, NOW)
    assert started.status is ProposalStatus.IN_PROGRESS
    assert started.content_hash == proposal.content_hash
    with pytest.raises(DomainError) as consumed:
        store.begin_proposal_operation(proposal.proposal_id, NOW)
    assert consumed.value.code is ErrorCode.PROPOSAL_CONSUMED

    completed = store.record_proposal_outcomes(
        proposal.proposal_id,
        {"failed": ["video-b"]},
        completed=False,
    )
    assert completed.status is ProposalStatus.PARTIAL_FAILED
    assert completed.write_outcomes == {"failed": ["video-b"]}


def test_expired_proposal_and_interrupted_transaction_are_recoverable(
    store: SqliteStore,
) -> None:
    store.create_proposal(make_proposal(NOW - timedelta(seconds=1)))
    with pytest.raises(DomainError) as expired_error:
        store.begin_proposal_operation("proposal-1", NOW)
    assert expired_error.value.code is ErrorCode.PROPOSAL_EXPIRED
    expired = store.get_proposal("proposal-1")
    assert expired is not None
    assert expired.status is ProposalStatus.EXPIRED

    operation = OperationState(
        "op-1",
        "playlist",
        "in_progress",
        NOW,
        NOW,
        {"proposal_id": "proposal-1"},
    )
    with pytest.raises(RuntimeError), store.transaction():
        store.record_operation_state(operation)
        raise RuntimeError("interruption")
    assert store.get_operation_state("op-1") is None


def test_missing_proposal_uses_stable_domain_error(store: SqliteStore) -> None:
    with pytest.raises(DomainError) as missing:
        store.begin_proposal_operation("missing-proposal", NOW)

    assert missing.value.code is ErrorCode.PROPOSAL_MISSING


def test_store_supports_mcp_worker_thread_access(store: SqliteStore) -> None:
    """The SDK invokes synchronous tool handlers in a worker thread."""

    errors: list[BaseException] = []

    def create_from_worker() -> None:
        try:
            store.create_proposal(make_proposal())
        except BaseException as error:
            errors.append(error)

    worker = Thread(target=create_from_worker, name="mcp-tool-worker")
    worker.start()
    worker.join()

    assert not worker.is_alive()
    assert errors == []
    assert store.get_proposal("proposal-1") is not None


def test_terminal_outcome_transition_uses_stable_domain_errors(
    store: SqliteStore,
) -> None:
    with pytest.raises(DomainError) as missing:
        store.record_proposal_outcomes("missing-proposal", {}, completed=True)
    assert missing.value.code is ErrorCode.PROPOSAL_MISSING

    proposal = make_proposal()
    store.create_proposal(proposal)
    store.begin_proposal_operation(proposal.proposal_id, NOW)
    store.record_proposal_outcomes(proposal.proposal_id, {}, completed=True)
    with pytest.raises(DomainError) as consumed:
        store.record_proposal_outcomes(proposal.proposal_id, {}, completed=True)
    assert consumed.value.code is ErrorCode.PROPOSAL_CONSUMED


def test_selective_and_full_clearing(store: SqliteStore) -> None:
    store.put_cache_entry(
        CacheEntry(
            "videos.list",
            "video-a",
            "v1",
            NOW,
            NOW + timedelta(minutes=1),
            {},
        )
    )
    store.put_authorized_library_entry(
        AuthorizedLibraryEntry("owner-example", "liked", "video-a", NOW, {})
    )
    store.record_quota_entry(
        QuotaLedgerEntry("window", "video_metadata", 1, None, NOW)
    )
    store.create_proposal(make_proposal())
    store.record_operation_state(
        OperationState("op-2", "analysis", "ready", NOW, NOW, {})
    )

    store.clear_local_data((ClearScope.CACHE, ClearScope.AUTHORIZED_LIBRARY))
    assert store.get_cache_entry("videos.list", "video-a", "v1", NOW) is None
    assert store.list_authorized_library_entries("owner-example") == ()
    assert store.list_quota_entries("window")
    store.clear_local_data((ClearScope.ALL,))
    assert store.list_quota_entries("window") == ()
    assert store.get_proposal("proposal-1") is None
    assert store.get_operation_state("op-2") is None
