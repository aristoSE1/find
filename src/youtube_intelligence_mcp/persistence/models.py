"""Provider-independent records stored by the local SQLite adapter."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Any


class ProposalStatus(StrEnum):
    PENDING = "pending"
    IN_PROGRESS = "in_progress"
    COMPLETED = "completed"
    PARTIAL_FAILED = "partial_failed"
    EXPIRED = "expired"


class ClearScope(StrEnum):
    CACHE = "cache"
    AUTHORIZED_LIBRARY = "authorized_library"
    QUOTA = "quota"
    PROPOSALS = "proposals"
    OPERATIONS = "operations"
    ALL = "all"


@dataclass(frozen=True)
class CacheEntry:
    source: str
    canonical_entity_id: str
    representation_version: str
    retrieved_at: datetime
    expires_at: datetime
    payload: Mapping[str, Any]


@dataclass(frozen=True)
class AuthorizedLibraryEntry:
    owner_context: str
    source: str
    canonical_entity_id: str
    retrieved_at: datetime
    payload: Mapping[str, Any]


@dataclass(frozen=True)
class QuotaLedgerEntry:
    window_key: str
    operation: str
    estimated_units: int
    consumed_units: int | None
    recorded_at: datetime


@dataclass(frozen=True)
class PlaylistProposal:
    proposal_id: str
    owner_context: str
    constraints: Mapping[str, Any]
    ordered_video_ids: tuple[str, ...]
    total_duration_seconds: int
    content_hash: str
    created_at: datetime
    expires_at: datetime
    status: ProposalStatus = ProposalStatus.PENDING
    consumed_at: datetime | None = None
    write_outcomes: Mapping[str, Any] | None = None


@dataclass(frozen=True)
class OperationState:
    operation_id: str
    kind: str
    state: str
    created_at: datetime
    updated_at: datetime
    metadata: Mapping[str, Any]
