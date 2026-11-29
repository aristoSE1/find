"""Deterministic S3-04 cache, daily-ledger, and diagnostic coverage."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from youtube_intelligence_mcp.application.public_read_operations import (
    InMemoryDiagnosticSink,
    PublicReadCoordinator,
    PublicReadOperationsConfig,
)
from youtube_intelligence_mcp.domain import DomainError, ErrorCode
from youtube_intelligence_mcp.domain.errors import ProviderFailureKind
from youtube_intelligence_mcp.persistence import SqliteStore
from youtube_intelligence_mcp.providers import ProviderFailure, ProviderOperation, QuotaPolicy

NOW = datetime(2026, 11, 23, 12, 0, tzinfo=UTC)


@pytest.mark.parametrize("attempts, fail", [(1, True), (2, False)])
def test_attempt_accounting_settles_known_failure_and_retry(attempts, fail) -> None:
    coordinator, store, _ = make_coordinator(budget=10)
    recorder = None

    def install(value):
        nonlocal recorder
        recorder = value

    def action():
        for _ in range(attempts):
            recorder(ProviderOperation.VIDEO_METADATA)
        if fail:
            raise ProviderFailure(ProviderFailureKind.ENTITY_NOT_FOUND)
        return {"items": []}, attempts

    kwargs = dict(correlation_id="c", namespace="video", canonical_entity_id="id",
                  operations=(ProviderOperation.VIDEO_METADATA, ProviderOperation.VIDEO_SEARCH),
                  action=action, set_attempt_recorder=install)
    if fail:
        with pytest.raises(ProviderFailure):
            coordinator.execute(**kwargs)
    else:
        coordinator.execute(**kwargs)
    assert store.list_quota_entries("public-read:2026-11-23")[0].consumed_units == attempts * 2
    assert coordinator.quota_status()["state_counts"] == {"failed" if fail else "succeeded": 1}


def make_coordinator(*, budget: int = 5, ttl: timedelta = timedelta(minutes=15)):
    store = SqliteStore(":memory:")
    diagnostics = InMemoryDiagnosticSink()
    coordinator = PublicReadCoordinator(
        store,
        QuotaPolicy({ProviderOperation.VIDEO_METADATA: 2, ProviderOperation.VIDEO_SEARCH: 3}),
        lambda: NOW,
        lambda: 100,
        diagnostics,
        PublicReadOperationsConfig(cache_ttl=ttl, daily_quota_budget=budget),
    )
    return coordinator, store, diagnostics


def test_cache_hit_skips_provider_and_daily_ledger_mutation() -> None:
    coordinator, store, diagnostics = make_coordinator()
    calls = 0

    def action():
        nonlocal calls
        calls += 1
        return {"items": ["safe"]}, 2

    first = coordinator.execute(
        correlation_id="c-1",
        namespace="public-video-similarity-limit-1",
        canonical_entity_id="dQw4w9WgXcQ",
        operations=(ProviderOperation.VIDEO_METADATA, ProviderOperation.VIDEO_SEARCH),
        action=action,
    )
    second = coordinator.execute(
        correlation_id="c-2",
        namespace="public-video-similarity-limit-1",
        canonical_entity_id="dQw4w9WgXcQ",
        operations=(ProviderOperation.VIDEO_METADATA, ProviderOperation.VIDEO_SEARCH),
        action=action,
    )

    assert calls == 1
    assert first.diagnostic.cache_outcome == "miss"
    assert second.diagnostic.cache_outcome == "hit"
    assert second.diagnostic.provider_calls == 0
    assert len(store.list_quota_entries("public-read:2026-11-23")) == 1
    assert diagnostics.latest() == second.diagnostic


def test_alias_bypass_never_reads_or_writes_cache_but_reserves_each_read() -> None:
    coordinator, store, _ = make_coordinator(budget=10)
    calls = []

    def action():
        calls.append(1)
        return {"items": []}, 1

    for _ in range(2):
        result = coordinator.execute(
            correlation_id="c-1", namespace="channel", canonical_entity_id="alias-bypass",
            operations=(ProviderOperation.VIDEO_METADATA, ProviderOperation.VIDEO_SEARCH),
            action=action, cache_enabled=False,
        )
        assert result.diagnostic.cache_outcome == "bypass"
    assert len(calls) == 2
    assert len(store.list_quota_entries("public-read:2026-11-23")) == 2
    assert store.get_cache_entry("channel", "alias-bypass", "public-read-v1", NOW) is None


def test_attempts_survive_restart_and_settle_actual_cost(tmp_path) -> None:
    from youtube_intelligence_mcp.persistence import QuotaLedgerEntry

    path = tmp_path / "quota.sqlite"
    store = SqliteStore(path)
    reservation = store.reserve_quota_entry(
        QuotaLedgerEntry("public-read:2026-11-23", "public", 5, None, NOW), daily_budget=10
    )
    store.record_quota_attempt(reservation, 2)
    store.record_quota_attempt(reservation, 2)
    store.close()
    store = SqliteStore(path)
    assert store.list_quota_entries("public-read:2026-11-23")[0].consumed_units is None
    store.settle_quota_entry(reservation, "failed")
    assert store.list_quota_entries("public-read:2026-11-23")[0].consumed_units == 4
    store.close()


def test_over_budget_rejects_before_action_cache_or_ledger_mutation() -> None:
    coordinator, store, _ = make_coordinator(budget=4)

    with pytest.raises(DomainError) as captured:
        coordinator.execute(
            correlation_id="c-1",
            namespace="public-video-similarity-limit-1",
            canonical_entity_id="dQw4w9WgXcQ",
            operations=(ProviderOperation.VIDEO_METADATA, ProviderOperation.VIDEO_SEARCH),
            action=lambda: pytest.fail("provider action must not run"),
        )

    assert captured.value.code is ErrorCode.QUOTA_EXCEEDED
    assert store.list_quota_entries("public-read:2026-11-23") == ()
    assert store.get_cache_entry(
        "public-video-similarity-limit-1", "dQw4w9WgXcQ", "public-read-v1", NOW
    ) is None


def test_expired_lookup_is_read_only_until_explicit_cleanup() -> None:
    coordinator, store, _ = make_coordinator(ttl=timedelta(seconds=1))
    coordinator.execute(
        correlation_id="c-1",
        namespace="public-video-similarity-limit-1",
        canonical_entity_id="dQw4w9WgXcQ",
        operations=(ProviderOperation.VIDEO_METADATA, ProviderOperation.VIDEO_SEARCH),
        action=lambda: ({"items": []}, 2),
    )

    assert store.get_cache_entry(
        "public-video-similarity-limit-1",
        "dQw4w9WgXcQ",
        "public-read-v1",
        NOW + timedelta(seconds=2),
    ) is None
    assert store.cleanup_expired_cache(NOW + timedelta(seconds=2)) == 1


def test_retention_prunes_only_old_settled_reservations(tmp_path) -> None:
    from youtube_intelligence_mcp.persistence import QuotaLedgerEntry

    path = tmp_path / "retention.sqlite"
    store = SqliteStore(path)
    old = NOW - timedelta(days=31)
    settled = store.reserve_quota_entry(
        QuotaLedgerEntry("old", "public", 1, None, old), daily_budget=10
    )
    store.record_quota_attempt(settled, 1)
    store.settle_quota_entry(settled, "succeeded")
    store.reserve_quota_entry(QuotaLedgerEntry("old", "public", 1, None, old), daily_budget=10)
    store.close()
    store = SqliteStore(path)
    assert store.prune_settled_quota(NOW) == 1
    assert len(store.list_quota_entries("old")) == 1
    store.close()


def test_existing_ledger_survives_companion_table_migration(tmp_path) -> None:
    import sqlite3

    from youtube_intelligence_mcp.persistence import QuotaLedgerEntry

    path = tmp_path / "legacy.sqlite"
    store = SqliteStore(path)
    store.record_quota_entry(QuotaLedgerEntry("legacy", "public", 3, 2, NOW))
    store.close()
    with sqlite3.connect(path) as connection:
        connection.execute("DROP TABLE public_read_reservations")
        connection.execute("DELETE FROM schema_migrations WHERE version=2")
    store = SqliteStore(path)
    assert store.list_quota_entries("legacy")[0].consumed_units == 2
    assert store.quota_summary("legacy")["state_counts"] == {"legacy": 1}
    store.close()


def test_transient_failure_retains_reservation_after_restart(tmp_path) -> None:
    path = tmp_path / "unknown.sqlite"
    store = SqliteStore(path)
    coordinator = PublicReadCoordinator(
        store, QuotaPolicy({ProviderOperation.VIDEO_METADATA: 2}), lambda: NOW,
        lambda: 0, InMemoryDiagnosticSink(), PublicReadOperationsConfig(daily_quota_budget=10),
    )
    recorder = None

    def install(value):
        nonlocal recorder
        recorder = value

    def action():
        recorder(ProviderOperation.VIDEO_METADATA)
        raise ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE)

    with pytest.raises(ProviderFailure):
        coordinator.execute(correlation_id="c", namespace="video", canonical_entity_id="id",
                            operations=(ProviderOperation.VIDEO_METADATA,) * 3,
                            action=action, set_attempt_recorder=install)
    store.close()
    store = SqliteStore(path)
    summary = store.quota_summary("public-read:2026-11-23")
    assert summary["state_counts"] == {"unknown": 1}
    assert summary["pending_reserved_units"] == 6
    store.close()


def test_failed_v1_upgrade_rolls_back_schema_and_data(tmp_path) -> None:
    import sqlite3

    from youtube_intelligence_mcp.persistence import QuotaLedgerEntry

    path = tmp_path / "rollback.sqlite"
    store = SqliteStore(path)
    store.record_quota_entry(QuotaLedgerEntry("legacy", "public", 3, 2, NOW))
    store.close()
    with sqlite3.connect(path) as connection:
        connection.execute("DROP TABLE public_read_reservations")
        connection.execute("DELETE FROM schema_migrations WHERE version=2")
        connection.execute("""CREATE TRIGGER fail_v2 BEFORE INSERT ON schema_migrations
                           WHEN NEW.version=2 BEGIN SELECT RAISE(ABORT, 'forced'); END""")
    with pytest.raises(sqlite3.IntegrityError, match="forced"):
        SqliteStore(path)
    with sqlite3.connect(path) as connection:
        assert connection.execute("SELECT MAX(version) FROM schema_migrations").fetchone()[0] == 1
        assert connection.execute(
            "SELECT consumed_units FROM quota_ledger_entries"
        ).fetchone()[0] == 2
        assert connection.execute(
            "SELECT name FROM sqlite_master WHERE name='public_read_reservations'"
        ).fetchone() is None


def test_failure_keeps_conservative_reservation_and_redacts_payload() -> None:
    coordinator, store, diagnostics = make_coordinator()

    provider_calls = 0

    def failing_action():
        nonlocal provider_calls
        provider_calls += 1
        raise RuntimeError("secret provider payload")

    with pytest.raises(RuntimeError, match="secret provider payload"):
        coordinator.execute(
            correlation_id="c-1",
            namespace="public-video-similarity-limit-1",
            canonical_entity_id="dQw4w9WgXcQ",
            operations=(ProviderOperation.VIDEO_METADATA, ProviderOperation.VIDEO_SEARCH),
            action=failing_action,
            provider_calls=lambda: provider_calls,
        )

    assert len(store.list_quota_entries("public-read:2026-11-23")) == 1
    diagnostic = diagnostics.latest()
    assert diagnostic is not None and diagnostic.terminal_status == "failure"
    assert diagnostic.provider_calls == 1
    assert "secret" not in str(diagnostic.as_dict())

