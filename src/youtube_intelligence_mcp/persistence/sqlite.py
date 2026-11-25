"""Versioned SQLite schema and local repositories with explicit transactions."""

from __future__ import annotations

import json
import sqlite3
from collections.abc import Generator, Iterable, Mapping
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from threading import RLock
from typing import Any

from ..domain.errors import DomainError, ErrorCode
from .models import (
    AuthorizedLibraryEntry,
    CacheEntry,
    ClearScope,
    OperationState,
    PlaylistProposal,
    ProposalStatus,
    QuotaLedgerEntry,
)

SCHEMA_VERSION = 2
_SCHEMA = (
    """CREATE TABLE cache_entries (
        source TEXT NOT NULL,
        canonical_entity_id TEXT NOT NULL,
        representation_version TEXT NOT NULL,
        retrieved_at TEXT NOT NULL,
        expires_at TEXT NOT NULL,
        payload_json TEXT NOT NULL,
        PRIMARY KEY (source, canonical_entity_id, representation_version)
    )""",
    """CREATE TABLE authorized_library_entries (
        owner_context TEXT NOT NULL,
        source TEXT NOT NULL,
        canonical_entity_id TEXT NOT NULL,
        retrieved_at TEXT NOT NULL,
        payload_json TEXT NOT NULL,
        PRIMARY KEY (owner_context, source, canonical_entity_id)
    )""",
    """CREATE TABLE quota_ledger_entries (
        entry_id INTEGER PRIMARY KEY,
        window_key TEXT NOT NULL,
        operation TEXT NOT NULL,
        estimated_units INTEGER NOT NULL CHECK (estimated_units >= 0),
        consumed_units INTEGER CHECK (
            consumed_units IS NULL OR consumed_units >= 0
        ),
        recorded_at TEXT NOT NULL
    )""",
    """CREATE TABLE playlist_proposals (
        proposal_id TEXT PRIMARY KEY,
        owner_context TEXT NOT NULL,
        constraints_json TEXT NOT NULL,
        ordered_video_ids_json TEXT NOT NULL,
        total_duration_seconds INTEGER NOT NULL CHECK (
            total_duration_seconds >= 0
        ),
        content_hash TEXT NOT NULL,
        created_at TEXT NOT NULL,
        expires_at TEXT NOT NULL,
        status TEXT NOT NULL,
        consumed_at TEXT,
        write_outcomes_json TEXT
    )""",
    """CREATE TABLE operation_state (
        operation_id TEXT PRIMARY KEY,
        kind TEXT NOT NULL,
        state TEXT NOT NULL,
        created_at TEXT NOT NULL,
        updated_at TEXT NOT NULL,
        metadata_json TEXT NOT NULL
    )""",
    "CREATE INDEX cache_entries_expiry_idx ON cache_entries (expires_at)",
    "CREATE INDEX playlist_proposals_expiry_idx ON playlist_proposals (expires_at)",
)

_CLEAR_TABLES = {
    ClearScope.CACHE: "cache_entries",
    ClearScope.AUTHORIZED_LIBRARY: "authorized_library_entries",
    ClearScope.QUOTA: "quota_ledger_entries",
    ClearScope.PROPOSALS: "playlist_proposals",
    ClearScope.OPERATIONS: "operation_state",
}


class SqliteStore:
    """Local storage for cache, library, quota, proposal, and operation state."""

    def __init__(self, database_path: str | Path) -> None:
        self._lock = RLock()
        self._connection = sqlite3.connect(
            database_path, isolation_level=None, check_same_thread=False
        )
        self._connection.row_factory = sqlite3.Row
        self._connection.execute("PRAGMA foreign_keys = ON")
        self._migrate()

    def close(self) -> None:
        with self._lock:
            self._connection.close()

    @property
    def schema_version(self) -> int:
        with self._lock:
            row = self._connection.execute(
                "SELECT MAX(version) AS version FROM schema_migrations"
            ).fetchone()
        return int(row["version"] or 0)

    def table_names(self) -> frozenset[str]:
        """Return local application tables for migration-verification tests."""

        with self._lock:
            rows = self._connection.execute(
                "SELECT name FROM sqlite_master WHERE type='table'"
            ).fetchall()
        return frozenset(row["name"] for row in rows)

    @contextmanager
    def transaction(self) -> Generator[sqlite3.Connection, None, None]:
        """Use an explicit atomic boundary for related state changes."""

        with self._lock:
            owns_transaction = not self._connection.in_transaction
            if owns_transaction:
                self._connection.execute("BEGIN IMMEDIATE")
            try:
                yield self._connection
            except BaseException:
                if owns_transaction:
                    self._connection.rollback()
                raise
            else:
                if owns_transaction:
                    self._connection.commit()

    def put_cache_entry(self, entry: CacheEntry) -> None:
        with self.transaction() as connection:
            connection.execute(
                """INSERT INTO cache_entries VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(source, canonical_entity_id, representation_version)
                DO UPDATE SET
                    retrieved_at=excluded.retrieved_at,
                    expires_at=excluded.expires_at,
                    payload_json=excluded.payload_json
                WHERE excluded.retrieved_at > cache_entries.retrieved_at OR
                    (excluded.retrieved_at = cache_entries.retrieved_at AND
                     excluded.payload_json > cache_entries.payload_json)""",
                (
                    entry.source,
                    entry.canonical_entity_id,
                    entry.representation_version,
                    _dt(entry.retrieved_at),
                    _dt(entry.expires_at),
                    _json(entry.payload),
                ),
            )

    def get_cache_entry(
        self,
        source: str,
        entity_id: str,
        version: str,
        now: datetime,
    ) -> CacheEntry | None:
        with self.transaction() as connection:
            row = connection.execute(
                """SELECT * FROM cache_entries
                WHERE source=? AND canonical_entity_id=?
                    AND representation_version=?""",
                (source, entity_id, version),
            ).fetchone()
            if row is None:
                return None
            if _parse_dt(row["expires_at"]) <= now:
                return None
            return _cache(row)

    def cleanup_expired_cache(self, now: datetime) -> int:
        with self.transaction() as connection:
            result = connection.execute(
                "DELETE FROM cache_entries WHERE expires_at <= ?", (_dt(now),)
            )
            return result.rowcount

    def cache_entry_expired(self, source: str, entity_id: str, version: str, now: datetime) -> bool:
        with self._lock:
            row = self._connection.execute(
                "SELECT expires_at FROM cache_entries WHERE source=? AND canonical_entity_id=? "
                "AND representation_version=?", (source, entity_id, version),
            ).fetchone()
        return row is not None and _parse_dt(row["expires_at"]) <= now

    def prune_settled_quota(self, now: datetime) -> int:
        """Remove only settled reservations older than the supplied UTC cutoff."""
        with self.transaction() as connection:
            result = connection.execute(
                """DELETE FROM quota_ledger_entries WHERE recorded_at < ? AND entry_id IN
                (SELECT entry_id FROM public_read_reservations
                WHERE state IN ('succeeded', 'failed', 'partial'))""",
                (_dt(now - timedelta(days=30)),),
            )
            return result.rowcount

    def put_authorized_library_entry(self, entry: AuthorizedLibraryEntry) -> None:
        with self.transaction() as connection:
            connection.execute(
                """INSERT INTO authorized_library_entries VALUES (?, ?, ?, ?, ?)
                ON CONFLICT(owner_context, source, canonical_entity_id) DO UPDATE SET
                    retrieved_at=excluded.retrieved_at,
                    payload_json=excluded.payload_json""",
                (
                    entry.owner_context,
                    entry.source,
                    entry.canonical_entity_id,
                    _dt(entry.retrieved_at),
                    _json(entry.payload),
                ),
            )

    def list_authorized_library_entries(
        self, owner_context: str
    ) -> tuple[AuthorizedLibraryEntry, ...]:
        with self._lock:
            rows = self._connection.execute(
                """SELECT * FROM authorized_library_entries
                WHERE owner_context=? ORDER BY source, canonical_entity_id""",
                (owner_context,),
            ).fetchall()
        return tuple(_library(row) for row in rows)

    def record_quota_entry(self, entry: QuotaLedgerEntry) -> None:
        with self.transaction() as connection:
            connection.execute(
                """INSERT INTO quota_ledger_entries (
                    window_key, operation, estimated_units, consumed_units, recorded_at
                ) VALUES (?, ?, ?, ?, ?)""",
                (
                    entry.window_key,
                    entry.operation,
                    entry.estimated_units,
                    entry.consumed_units,
                    _dt(entry.recorded_at),
                ),
            )

    def reserve_quota_entry(self, entry: QuotaLedgerEntry, *, daily_budget: int) -> int:
        """Atomically reserve a conservative public-read quota estimate for one UTC day."""

        if isinstance(daily_budget, bool) or not isinstance(daily_budget, int) or daily_budget < 0:
            raise ValueError("daily_budget must be a non-negative integer")
        with self.transaction() as connection:
            row = connection.execute(
                """SELECT COALESCE(SUM(CASE WHEN r.state IN ('pending','unknown')
                    THEN MAX(q.estimated_units, r.attempted_units)
                    ELSE COALESCE(q.consumed_units, q.estimated_units) END), 0) AS used
                FROM quota_ledger_entries q LEFT JOIN public_read_reservations r
                    ON r.entry_id=q.entry_id WHERE q.window_key=?""",
                (entry.window_key,),
            ).fetchone()
            used = int(row["used"])
            charge = (
                entry.consumed_units
                if entry.consumed_units is not None
                else entry.estimated_units
            )
            if used + charge > daily_budget:
                raise DomainError(
                    ErrorCode.QUOTA_EXCEEDED,
                    "The request exceeds the configured local daily quota budget.",
                    "Wait for the next UTC quota window or use a narrower request.",
                    {
                        "estimated_units": entry.estimated_units,
                        "remaining_units": max(daily_budget - used, 0),
                    },
                )
            cursor = connection.execute(
                """INSERT INTO quota_ledger_entries (
                    window_key, operation, estimated_units, consumed_units, recorded_at
                ) VALUES (?, ?, ?, ?, ?)""",
                (
                    entry.window_key,
                    entry.operation,
                    entry.estimated_units,
                    entry.consumed_units,
                    _dt(entry.recorded_at),
                ),
            )
            connection.execute(
                "INSERT INTO public_read_reservations (entry_id) VALUES (?)",
                (cursor.lastrowid,),
            )
            return int(cursor.lastrowid)

    def record_quota_attempt(self, reservation_id: int, units: int) -> None:
        """Durably record an attempt before issuing the corresponding provider call."""
        if isinstance(units, bool) or not isinstance(units, int) or units < 0:
            raise ValueError("attempt units must be a non-negative integer")
        with self.transaction() as connection:
            updated = connection.execute(
                "UPDATE public_read_reservations SET attempted_units=attempted_units+?, "
                "attempt_count=attempt_count+1 WHERE entry_id=? AND state='pending'",
                (units, reservation_id),
            )
            if updated.rowcount != 1:
                raise ValueError("reservation is not pending")

    def settle_quota_entry(self, reservation_id: int, state: str) -> None:
        """Settle a known outcome; unknown outcomes keep the full reservation."""
        if state not in {"succeeded", "failed", "partial", "unknown"}:
            raise ValueError("invalid settlement state")
        with self.transaction() as connection:
            row = connection.execute(
                "SELECT attempted_units FROM public_read_reservations "
                "WHERE entry_id=? AND state='pending'", (reservation_id,),
            ).fetchone()
            if row is None:
                raise ValueError("reservation is not pending")
            connection.execute(
                "UPDATE public_read_reservations SET state=? WHERE entry_id=?",
                (state, reservation_id),
            )
            if state != "unknown":
                connection.execute(
                    "UPDATE quota_ledger_entries SET consumed_units=? WHERE entry_id=?",
                    (row["attempted_units"], reservation_id),
                )

    def quota_summary(self, window_key: str) -> dict[str, Any]:
        with self._lock:
            rows = self._connection.execute(
                """SELECT COALESCE(r.state, 'legacy') AS state, COUNT(*) AS count,
                SUM(CASE WHEN r.state IN ('pending', 'unknown') THEN
                    MAX(q.estimated_units, r.attempted_units) ELSE 0 END) AS reserved,
                SUM(CASE WHEN r.state NOT IN ('pending', 'unknown') OR r.state IS NULL
                    THEN COALESCE(q.consumed_units, q.estimated_units) ELSE 0 END) AS settled
                FROM quota_ledger_entries q LEFT JOIN public_read_reservations r
                ON r.entry_id=q.entry_id WHERE q.window_key=? GROUP BY r.state""",
                (window_key,),
            ).fetchall()
        return {"pending_reserved_units": sum(row["reserved"] for row in rows),
                "settled_attempted_units": sum(row["settled"] for row in rows),
                "state_counts": {row["state"]: row["count"] for row in rows}}

    def list_quota_entries(self, window_key: str) -> tuple[QuotaLedgerEntry, ...]:
        with self._lock:
            rows = self._connection.execute(
                "SELECT * FROM quota_ledger_entries WHERE window_key=? ORDER BY entry_id",
                (window_key,),
            ).fetchall()
        return tuple(_quota(row) for row in rows)

    def create_proposal(self, proposal: PlaylistProposal) -> None:
        with self.transaction() as connection:
            try:
                connection.execute(
                    "INSERT INTO playlist_proposals VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        proposal.proposal_id,
                        proposal.owner_context,
                        _json(proposal.constraints),
                        _json(proposal.ordered_video_ids),
                        proposal.total_duration_seconds,
                        proposal.content_hash,
                        _dt(proposal.created_at),
                        _dt(proposal.expires_at),
                        proposal.status.value,
                        _dt(proposal.consumed_at)
                        if proposal.consumed_at
                        else None,
                        _json(proposal.write_outcomes)
                        if proposal.write_outcomes is not None
                        else None,
                    ),
                )
            except sqlite3.IntegrityError as error:
                raise ValueError(
                    f"Proposal {proposal.proposal_id} already exists"
                ) from error

    def get_proposal(self, proposal_id: str) -> PlaylistProposal | None:
        with self._lock:
            row = self._connection.execute(
                "SELECT * FROM playlist_proposals WHERE proposal_id=?", (proposal_id,)
            ).fetchone()
        return _proposal(row) if row else None

    def begin_proposal_operation(
        self, proposal_id: str, now: datetime
    ) -> PlaylistProposal:
        """Atomically consume a pending proposal for a future write operation."""

        unavailable_status: ProposalStatus | None = None
        with self.transaction() as connection:
            cursor = connection.execute(
                """UPDATE playlist_proposals SET status=?, consumed_at=?
                WHERE proposal_id=? AND status=? AND expires_at > ?""",
                (
                    ProposalStatus.IN_PROGRESS.value,
                    _dt(now),
                    proposal_id,
                    ProposalStatus.PENDING.value,
                    _dt(now),
                ),
            )
            if cursor.rowcount != 1:
                row = connection.execute(
                    "SELECT status FROM playlist_proposals WHERE proposal_id=?",
                    (proposal_id,),
                ).fetchone()
                if row is not None:
                    unavailable_status = ProposalStatus(row["status"])
                    if unavailable_status is ProposalStatus.PENDING:
                        connection.execute(
                            """UPDATE playlist_proposals SET status=?
                            WHERE proposal_id=? AND status=? AND expires_at <= ?""",
                            (
                                ProposalStatus.EXPIRED.value,
                                proposal_id,
                                ProposalStatus.PENDING.value,
                                _dt(now),
                            ),
                        )
                        unavailable_status = ProposalStatus.EXPIRED
            else:
                row = connection.execute(
                    "SELECT * FROM playlist_proposals WHERE proposal_id=?",
                    (proposal_id,),
                ).fetchone()
                return _proposal(row)
        raise _proposal_unavailable_error(unavailable_status)

    def record_proposal_outcomes(
        self,
        proposal_id: str,
        outcomes: Mapping[str, Any],
        *,
        completed: bool,
    ) -> PlaylistProposal:
        status = ProposalStatus.COMPLETED if completed else ProposalStatus.PARTIAL_FAILED
        with self.transaction() as connection:
            cursor = connection.execute(
                """UPDATE playlist_proposals
                SET status=?, write_outcomes_json=?
                WHERE proposal_id=? AND status=?""",
                (
                    status.value,
                    _json(outcomes),
                    proposal_id,
                    ProposalStatus.IN_PROGRESS.value,
                ),
            )
            if cursor.rowcount == 1:
                row = connection.execute(
                    "SELECT * FROM playlist_proposals WHERE proposal_id=?",
                    (proposal_id,),
                ).fetchone()
                return _proposal(row)
            row = connection.execute(
                "SELECT status FROM playlist_proposals WHERE proposal_id=?",
                (proposal_id,),
            ).fetchone()
            unavailable_status = ProposalStatus(row["status"]) if row else None
        raise _proposal_unavailable_error(unavailable_status)

    def checkpoint_proposal_outcomes(
        self,
        proposal_id: str,
        outcomes: Mapping[str, Any],
    ) -> PlaylistProposal:
        """Durably save known remote results without completing the proposal."""

        with self.transaction() as connection:
            cursor = connection.execute(
                """UPDATE playlist_proposals SET write_outcomes_json=?
                WHERE proposal_id=? AND status=?""",
                (
                    _json(outcomes),
                    proposal_id,
                    ProposalStatus.IN_PROGRESS.value,
                ),
            )
            if cursor.rowcount == 1:
                row = connection.execute(
                    "SELECT * FROM playlist_proposals WHERE proposal_id=?", (proposal_id,)
                ).fetchone()
                return _proposal(row)
            row = connection.execute(
                "SELECT status FROM playlist_proposals WHERE proposal_id=?", (proposal_id,)
            ).fetchone()
            unavailable_status = ProposalStatus(row["status"]) if row else None
        raise _proposal_unavailable_error(unavailable_status)

    def record_operation_state(self, operation: OperationState) -> None:
        with self.transaction() as connection:
            connection.execute(
                """INSERT INTO operation_state VALUES (?, ?, ?, ?, ?, ?)
                ON CONFLICT(operation_id) DO UPDATE SET
                    kind=excluded.kind,
                    state=excluded.state,
                    updated_at=excluded.updated_at,
                    metadata_json=excluded.metadata_json""",
                (
                    operation.operation_id,
                    operation.kind,
                    operation.state,
                    _dt(operation.created_at),
                    _dt(operation.updated_at),
                    _json(operation.metadata),
                ),
            )

    def get_operation_state(self, operation_id: str) -> OperationState | None:
        with self._lock:
            row = self._connection.execute(
                "SELECT * FROM operation_state WHERE operation_id=?", (operation_id,)
            ).fetchone()
        return _operation(row) if row else None

    def clear_local_data(self, scopes: Iterable[ClearScope]) -> None:
        selected = set(scopes)
        if ClearScope.ALL in selected:
            selected = set(_CLEAR_TABLES)
        with self.transaction() as connection:
            for scope in selected:
                connection.execute(f"DELETE FROM {_CLEAR_TABLES[scope]}")

    def _migrate(self) -> None:
        with self.transaction() as connection:
            connection.execute(
                """CREATE TABLE IF NOT EXISTS schema_migrations (
                    version INTEGER PRIMARY KEY,
                    applied_at TEXT NOT NULL
                )"""
            )
            version = int(connection.execute(
                "SELECT COALESCE(MAX(version), 0) FROM schema_migrations"
            ).fetchone()[0])
            if version > SCHEMA_VERSION:
                raise ValueError("database schema is newer than this application")
            if version == 0:
                for statement in _SCHEMA:
                    connection.execute(statement)
                connection.execute(
                    "INSERT INTO schema_migrations VALUES (?, ?)", (1, _dt(datetime.now(UTC)))
                )
                version = 1
            if version == 1:
                connection.execute(
                """CREATE TABLE IF NOT EXISTS public_read_reservations (
                    entry_id INTEGER PRIMARY KEY REFERENCES quota_ledger_entries(entry_id)
                        ON DELETE CASCADE,
                    state TEXT NOT NULL DEFAULT 'pending',
                    attempted_units INTEGER NOT NULL DEFAULT 0,
                    attempt_count INTEGER NOT NULL DEFAULT 0
                )"""
                )
                connection.execute(
                    "INSERT INTO schema_migrations VALUES (?, ?)", (2, _dt(datetime.now(UTC)))
                )


def _json(value: object) -> str:
    return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _dt(value: datetime) -> str:
    return value.isoformat()


def _parse_dt(value: str) -> datetime:
    return datetime.fromisoformat(value)


def _cache(row: sqlite3.Row) -> CacheEntry:
    return CacheEntry(
        row["source"],
        row["canonical_entity_id"],
        row["representation_version"],
        _parse_dt(row["retrieved_at"]),
        _parse_dt(row["expires_at"]),
        json.loads(row["payload_json"]),
    )


def _library(row: sqlite3.Row) -> AuthorizedLibraryEntry:
    return AuthorizedLibraryEntry(
        row["owner_context"],
        row["source"],
        row["canonical_entity_id"],
        _parse_dt(row["retrieved_at"]),
        json.loads(row["payload_json"]),
    )


def _quota(row: sqlite3.Row) -> QuotaLedgerEntry:
    return QuotaLedgerEntry(
        row["window_key"],
        row["operation"],
        row["estimated_units"],
        row["consumed_units"],
        _parse_dt(row["recorded_at"]),
    )


def _proposal(row: sqlite3.Row) -> PlaylistProposal:
    outcomes = row["write_outcomes_json"]
    return PlaylistProposal(
        row["proposal_id"],
        row["owner_context"],
        json.loads(row["constraints_json"]),
        tuple(json.loads(row["ordered_video_ids_json"])),
        row["total_duration_seconds"],
        row["content_hash"],
        _parse_dt(row["created_at"]),
        _parse_dt(row["expires_at"]),
        ProposalStatus(row["status"]),
        _parse_dt(row["consumed_at"]) if row["consumed_at"] else None,
        json.loads(outcomes) if outcomes else None,
    )


def _operation(row: sqlite3.Row) -> OperationState:
    return OperationState(
        row["operation_id"],
        row["kind"],
        row["state"],
        _parse_dt(row["created_at"]),
        _parse_dt(row["updated_at"]),
        json.loads(row["metadata_json"]),
    )


def _proposal_unavailable_error(status: ProposalStatus | None) -> DomainError:
    if status is None:
        return DomainError(
            ErrorCode.PROPOSAL_MISSING,
            "The playlist proposal was not found.",
            "Create a new playlist proposal and confirm it before retrying.",
        )
    if status is ProposalStatus.EXPIRED:
        return DomainError(
            ErrorCode.PROPOSAL_EXPIRED,
            "The playlist proposal has expired.",
            "Create a new playlist proposal and confirm it before retrying.",
        )
    return DomainError(
        ErrorCode.PROPOSAL_CONSUMED,
        "The playlist proposal has already been consumed.",
        "Create a new playlist proposal and confirm it before retrying.",
    )
