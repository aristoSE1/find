"""Cache, quota-ledger, and safe diagnostics coordination for public reads."""

from __future__ import annotations

from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Protocol

from youtube_intelligence_mcp.domain import DomainError, ErrorCode
from youtube_intelligence_mcp.domain.activity import ActivitySink, emit_activity
from youtube_intelligence_mcp.persistence import CacheEntry, QuotaLedgerEntry
from youtube_intelligence_mcp.providers import (
    ProviderFailure,
    ProviderOperation,
    QuotaBudget,
    QuotaPolicy,
)


@dataclass(frozen=True, slots=True)
class PublicReadOperationsConfig:
    """Non-secret, bounded policy for cached public reads."""

    cache_ttl: timedelta = timedelta(minutes=15)
    daily_quota_budget: int = 100
    representation_version: str = "public-read-v1"
    namespace_ttls: Mapping[str, timedelta | None] = field(default_factory=dict)

    def __post_init__(self) -> None:
        for ttl in (self.cache_ttl, *self.namespace_ttls.values()):
            if ttl is not None and not timedelta(seconds=1) <= ttl <= timedelta(hours=24):
                raise ValueError("cache TTL must be between one second and 24 hours")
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
    completed_units: int | None = None

    def as_dict(self) -> dict[str, Any]:
        return {
            "correlation_id": self.correlation_id,
            "cache_outcome": self.cache_outcome,
            "duration_ms": self.duration_ms,
            "estimated_quota_units": self.estimated_units,
            "completed_quota_units": self.completed_units,
            "provider_calls": self.provider_calls,
            "terminal_status": self.terminal_status,
        }


class PublicReadPersistence(Protocol):
    """Small local-state boundary owned by the public-read coordinator."""

    def get_cache_entry(
        self, source: str, entity_id: str, version: str, now: datetime
    ) -> CacheEntry | None: ...

    def put_cache_entry(self, entry: CacheEntry) -> None: ...

    def cache_entry_expired(
        self, source: str, entity_id: str, version: str, now: datetime
    ) -> bool: ...

    def reserve_quota_entry(self, entry: QuotaLedgerEntry, *, daily_budget: int) -> int: ...

    def list_quota_entries(self, window_key: str) -> tuple[QuotaLedgerEntry, ...]: ...

    def record_quota_attempt(self, reservation_id: int, units: int) -> None: ...

    def settle_quota_entry(self, reservation_id: int, state: str) -> None: ...

    def quota_summary(self, window_key: str) -> dict[str, Any]: ...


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
        activity: ActivitySink | None = None,
    ) -> None:
        self._persistence = persistence
        self._quota_policy = quota_policy
        self._now = now
        self._monotonic_ms = monotonic_ms
        self._diagnostics = diagnostics
        self._config = config or PublicReadOperationsConfig()
        self._activity = activity

    def execute(
        self,
        *,
        correlation_id: str,
        namespace: str,
        canonical_entity_id: str,
        operations: Sequence[ProviderOperation],
        action: Callable[[], tuple[Mapping[str, Any], int]],
        provider_calls: Callable[[], int] | None = None,
        cache_enabled: bool = True,
        set_attempt_recorder: Callable[[Callable[[ProviderOperation], None]], None] | None = None,
        workflow_budget: int | None = None,
    ) -> PublicReadOutcome:
        """Return a cached projection or conservatively reserve then execute a fresh read."""

        started = self._monotonic_ms()
        now = _utc(self._now())
        ttl = self._config.namespace_ttls.get(namespace, self._config.cache_ttl)
        cache_enabled = cache_enabled and ttl is not None
        version = self._config.representation_version
        cached = (
            self._persistence.get_cache_entry(namespace, canonical_entity_id, version, now)
            if cache_enabled
            else None
        )
        if cached is not None:
            emit_activity(self._activity, correlation_id, "cache", cache="hit")
            diagnostic = self._diagnostic(
                correlation_id, namespace, "hit", 0, 0, "success", started
            )
            self._diagnostics.record(diagnostic)
            return PublicReadOutcome(cached.payload, diagnostic)

        cache_outcome = (
            "bypass"
            if not cache_enabled
            else (
                "expired"
                if self._persistence.cache_entry_expired(
                    namespace, canonical_entity_id, version, now
                )
                else "miss"
            )
        )

        emit_activity(self._activity, correlation_id, "cache", cache=cache_outcome)
        estimated_units = self._quota_policy.estimate(operations)
        try:
            if workflow_budget is not None:
                self._quota_policy.preflight(operations, QuotaBudget(workflow_budget))
            reservation = self._persistence.reserve_quota_entry(
                QuotaLedgerEntry(
                    window_key=_daily_window(now),
                    operation=namespace,
                    estimated_units=estimated_units,
                    consumed_units=None,
                    recorded_at=now,
                ),
                daily_budget=self._config.daily_quota_budget,
            )
        except DomainError as error:
            if error.code is ErrorCode.QUOTA_EXCEEDED:
                emit_activity(
                    self._activity,
                    correlation_id,
                    "quota",
                    status="refused",
                    estimated_units=estimated_units,
                )
                self._diagnostics.record(
                    self._diagnostic(
                        correlation_id,
                        namespace,
                        cache_outcome,
                        0,
                        estimated_units,
                        "quota_refused",
                        started,
                    )
                )
            raise
        emit_activity(
            self._activity,
            correlation_id,
            "quota",
            status="accepted",
            estimated_units=estimated_units,
        )
        completed_units: int | None = None

        def record_attempt(operation: ProviderOperation) -> None:
            nonlocal completed_units
            units = self._quota_policy.cost_for(operation)
            self._persistence.record_quota_attempt(reservation, units)
            completed_units = (completed_units or 0) + units
            emit_activity(
                self._activity,
                correlation_id,
                "provider",
                provider_operation=operation.value,
                attempted_units=units,
            )

        if set_attempt_recorder is not None:
            set_attempt_recorder(record_attempt)
        try:
            payload, provider_calls = action()
        except Exception as error:
            zero_dispatch_guard = (
                set_attempt_recorder is not None
                and completed_units is None
                and provider_calls is not None
                and provider_calls() == 0
                and isinstance(error, DomainError)
                and error.code
                in {
                    ErrorCode.PROPOSAL_MISSING,
                    ErrorCode.PROPOSAL_EXPIRED,
                    ErrorCode.PROPOSAL_CONSUMED,
                    ErrorCode.CONFIRMATION_MISMATCH,
                    ErrorCode.QUOTA_EXCEEDED,
                }
            )
            cause: BaseException | None = error
            while cause is not None and not isinstance(cause, ProviderFailure):
                cause = cause.__cause__
            self._persistence.settle_quota_entry(
                reservation,
                "failed"
                if zero_dispatch_guard
                or (isinstance(cause, ProviderFailure) and not cause.is_transient)
                else "unknown",
            )
            self._diagnostics.record(
                self._diagnostic(
                    correlation_id,
                    namespace,
                    cache_outcome,
                    provider_calls() if provider_calls is not None else 0,
                    estimated_units,
                    "failure",
                    started,
                    completed_units,
                )
            )
            raise

        self._persistence.settle_quota_entry(
            reservation, "succeeded" if set_attempt_recorder is not None else "unknown"
        )

        if cache_enabled:
            self._persistence.put_cache_entry(
                CacheEntry(
                    source=namespace,
                    canonical_entity_id=canonical_entity_id,
                    representation_version=version,
                    retrieved_at=now,
                    expires_at=now + ttl,
                    payload=dict(payload),
                )
            )
        diagnostic = self._diagnostic(
            correlation_id,
            namespace,
            cache_outcome,
            provider_calls,
            estimated_units,
            "success",
            started,
            completed_units,
        )
        self._diagnostics.record(diagnostic)
        return PublicReadOutcome(payload, diagnostic)

    def quota_status(self) -> dict[str, Any]:
        """Return a safe aggregate local view without parameters or payloads."""

        now = _utc(self._now())
        window = _daily_window(now)
        summary = self._persistence.quota_summary(window)
        used = summary["pending_reserved_units"] + summary["settled_attempted_units"]
        return {
            "window_key": window,
            "daily_budget_units": self._config.daily_quota_budget,
            **summary,
            "daily_remaining_units": max(self._config.daily_quota_budget - used, 0),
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
        completed_units: int | None = None,
    ) -> PublicReadDiagnostic:
        return PublicReadDiagnostic(
            correlation_id=correlation_id,
            namespace=namespace,
            cache_outcome=cache_outcome,
            provider_calls=provider_calls,
            estimated_units=estimated_units,
            terminal_status=terminal_status,
            duration_ms=max(self._monotonic_ms() - started, 0),
            completed_units=completed_units,
        )


def _daily_window(value: datetime) -> str:
    return "public-read:" + _utc(value).date().isoformat()


def _utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        raise DomainError(
            ErrorCode.VALIDATION_ERROR,
            "The public-read clock must return a UTC-aware datetime.",
            "Configure an aware UTC clock.",
        )
    return value.astimezone(UTC)
