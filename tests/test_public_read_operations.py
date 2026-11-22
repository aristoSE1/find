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
from youtube_intelligence_mcp.persistence import SqliteStore
from youtube_intelligence_mcp.providers import ProviderOperation, QuotaPolicy

NOW = datetime(2026, 11, 23, 12, 0, tzinfo=UTC)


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
    assert len(store.list_quota_entries("2026-11-23")) == 1
    assert diagnostics.latest() == second.diagnostic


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
    assert store.list_quota_entries("2026-11-23") == ()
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

    assert len(store.list_quota_entries("2026-11-23")) == 1
    diagnostic = diagnostics.latest()
    assert diagnostic is not None and diagnostic.terminal_status == "failure"
    assert diagnostic.provider_calls == 1
    assert "secret" not in str(diagnostic.as_dict())
