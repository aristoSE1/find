"""Cache, quota-ledger, and safe diagnostics coordination for public reads."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from youtube_intelligence_mcp.domain import DomainError, ErrorCode
from youtube_intelligence_mcp.persistence import CacheEntry, QuotaLedgerEntry
from youtube_intelligence_mcp.providers import ProviderOperation, QuotaPolicy


@dataclass(frozen=True, slots=True)
class PublicReadOperationsConfig:
    """Non-secret, bounded policy for cached public reads."""

    cache_ttl: timedelta = timedelta(minutes=15)
    daily_quota_budget: int = 100
    representation_version: str = "public-read-v1"

    def __post_init__(self) -> None:
        if self.cache_ttl <= timedelta(0):
            raise ValueError("cache_ttl must be positive")
        if (
            isinstance(self.daily_quota_budget, bool)
            or not isinstance(self.daily_quota_budget, int)
            or self.daily_quota_budget < 0
        ):
            raise ValueError("daily_quota_budget must be a non-negative integer")
        if not self.representation_version or len(self.representation_version) > 64:
            raise ValueError("representation_version must be a bounded non-empty string")


@dataclass(frozen=True, slots=True)
class PublicReadDiagnostic:
    """Allowlisted event fields; never carries parameters or provider payloads."""

    correlation_id: str
    namespace: str
    cache_outcome: str
    provider_calls: int
    estimated_units: int
    terminal_status: str
    duration_ms: int

    def as_dict(self) -> dict[str, Any]:
        return {
            "cache_outcome": self.cache_outcome,
            "duration_ms": self.duration_ms,
            "estimated_quota_units": self.estimated_units,
            "provider_calls": self.provider_calls,
            "terminal_status": self.terminal_status,
        }


class PublicReadPersistence(Protocol):
    """Small local-state boundary owned by the public-read coordinator."""

    def get_cache_entry(
        self, source: str, entity_id: str, version: str, now: datetime
    ) -> CacheEntry | None: ...

    def put_cache_entry(self, entry: CacheEntry) -> None: ...

    def reserve_quota_entry(
        self, entry: QuotaLedgerEntry, *, daily_budget: int
    ) -> int: ...

    def list_quota_entries(self, window_key: str) -> tuple[QuotaLedgerEntry, ...]: ...


class DiagnosticSink(Protocol):
    """Injectable local destination for allowlisted public-read events."""

    def record(self, diagnostic: PublicReadDiagnostic) -> None: ...

    def latest(self) -> PublicReadDiagnostic | None: ...


@dataclass
class InMemoryDiagnosticSink:
    """Deterministic default diagnostic sink used by local stdio composition."""

    events: list[PublicReadDiagnostic] = field(default_factory=list)

    def record(self, diagnostic: PublicReadDiagnostic) -> None:
        self.events.append(diagnostic)

    def latest(self) -> PublicReadDiagnostic | None:
        return self.events[-1] if self.events else None


@dataclass(frozen=True, slots=True)
class PublicReadOutcome:
    """Cached/fresh normalized projection and its safe diagnostic view."""

    payload: Mapping[str, Any]
    diagnostic: PublicReadDiagnostic


class PublicReadCoordinator:
    """Reserve quota before fresh public reads and cache normalized projections."""

    def __init__(
        self,
        persistence: PublicReadPersistence,
        quota_policy: QuotaPolicy,
        now: Callable[[], datetime],
        monotonic_ms: Callable[[], int],
        diagnostics: DiagnosticSink,
        config: PublicReadOperationsConfig | None = None,
    ) -> None:
        self._persistence = persistence
        self._quota_policy = quota_policy
        self._now = now
        self._monotonic_ms = monotonic_ms
        self._diagnostics = diagnostics
        self._config = config or PublicReadOperationsConfig()

    def execute(
        self,
        *,
        correlation_id: str,
        namespace: str,
        canonical_entity_id: str,
        operations: Sequence[ProviderOperation],
        action: Callable[[], tuple[Mapping[str, Any], int]],
        provider_calls: Callable[[], int] | None = None,
    ) -> PublicReadOutcome:
        """Return a cached projection or conservatively reserve then execute a fresh read."""

        started = self._monotonic_ms()
        now = _utc(self._now())
        version = self._config.representation_version
        cached = self._persistence.get_cache_entry(namespace, canonical_entity_id, version, now)
        if cached is not None:
            diagnostic = self._diagnostic(
                correlation_id, namespace, "hit", 0, 0, "success", started
            )
            self._diagnostics.record(diagnostic)
            return PublicReadOutcome(cached.payload, diagnostic)

        estimated_units = self._quota_policy.estimate(operations)
        # Reservation is settlement: retries, partial failures, and unknown outcomes
        # retain the full estimate so a local daily budget never refunds uncertain cost.
        self._persistence.reserve_quota_entry(
            QuotaLedgerEntry(
                window_key=_daily_window(now),
                operation=namespace,
                estimated_units=estimated_units,
                consumed_units=estimated_units,
                recorded_at=now,
            ),
            daily_budget=self._config.daily_quota_budget,
        )
        try:
            payload, provider_calls = action()
        except Exception:
            self._diagnostics.record(
                self._diagnostic(
                    correlation_id,
                    namespace,
                    "miss",
                    provider_calls() if provider_calls is not None else 0,
                    estimated_units,
                    "failure",
                    started,
                )
            )
            raise

        self._persistence.put_cache_entry(
            CacheEntry(
                source=namespace,
                canonical_entity_id=canonical_entity_id,
                representation_version=version,
                retrieved_at=now,
                expires_at=now + self._config.cache_ttl,
                payload=dict(payload),
            )
        )
        diagnostic = self._diagnostic(
            correlation_id,
            namespace,
            "miss",
            provider_calls,
            estimated_units,
            "success",
            started,
        )
        self._diagnostics.record(diagnostic)
        return PublicReadOutcome(payload, diagnostic)

    def quota_status(self) -> dict[str, Any]:
        """Return a safe aggregate local view without parameters or payloads."""

        now = _utc(self._now())
        entries = self._persistence.list_quota_entries(_daily_window(now))
        reserved = sum(entry.consumed_units or entry.estimated_units for entry in entries)
        latest = self._diagnostics.latest()
        return {
            "daily_budget_units": self._config.daily_quota_budget,
            "daily_reserved_units": reserved,
            "daily_remaining_units": max(self._config.daily_quota_budget - reserved, 0),
            "ledger_entries": len(entries),
            "latest_diagnostic": latest.as_dict() if latest else None,
        }

    def _diagnostic(
        self,
        correlation_id: str,
        namespace: str,
        cache_outcome: str,
        provider_calls: int,
        estimated_units: int,
        terminal_status: str,
        started: int,
    ) -> PublicReadDiagnostic:
        return PublicReadDiagnostic(
            correlation_id=correlation_id,
            namespace=namespace,
            cache_outcome=cache_outcome,
            provider_calls=provider_calls,
            estimated_units=estimated_units,
            terminal_status=terminal_status,
            duration_ms=max(self._monotonic_ms() - started, 0),
        )


def _daily_window(value: datetime) -> str:
    return _utc(value).date().isoformat()


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise DomainError(
            ErrorCode.VALIDATION_ERROR,
            "The public-read clock must return a UTC-aware datetime.",
            "Configure an aware UTC clock.",
        )
    return value.astimezone(UTC)
