"""Offline integration tests for provider, quota, retry, and clock contracts."""

from __future__ import annotations

from collections.abc import Callable

import pytest

from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode, ProviderFailureKind
from youtube_intelligence_mcp.providers import (
    FakeYouTubeProvider,
    PreflightedReadExecutor,
    ProviderAccess,
    ProviderFailure,
    ProviderOperation,
    ProviderRequest,
    ProviderResponse,
    QuotaBudget,
    QuotaPolicy,
    RetryExecutor,
    RetryPolicy,
)


class FakeClock:
    """Records requested waits instead of sleeping."""

    def __init__(self) -> None:
        self.waits: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)


def make_executor(
    provider: FakeYouTubeProvider,
    *,
    costs: dict[ProviderOperation, int] | None = None,
    retry_policy: RetryPolicy | None = None,
    clock: FakeClock | None = None,
    jitter: Callable[[float], float] | None = None,
) -> tuple[PreflightedReadExecutor, FakeClock]:
    fake_clock = clock or FakeClock()
    executor = PreflightedReadExecutor(
        provider=provider,
        quota_policy=QuotaPolicy(costs or {ProviderOperation.VIDEO_METADATA: 1}),
        retry_executor=RetryExecutor(
            policy=retry_policy or RetryPolicy(3, 1, 8),
            clock=fake_clock,
            jitter=jitter or (lambda delay: delay),
        ),
    )
    return executor, fake_clock


def public_metadata_request() -> ProviderRequest:
    return ProviderRequest(
        operation=ProviderOperation.VIDEO_METADATA,
        access=ProviderAccess.PUBLIC,
        parameters={"video_id": "dQw4w9WgXcQ"},
    )


def test_over_budget_request_is_rejected_before_any_provider_call() -> None:
    provider = FakeYouTubeProvider()
    executor, _ = make_executor(provider, costs={ProviderOperation.VIDEO_METADATA: 5})

    with pytest.raises(DomainError) as captured:
        executor.execute(public_metadata_request(), QuotaBudget(remaining_units=14))

    assert captured.value.code is ErrorCode.QUOTA_EXCEEDED
    assert provider.calls == []


def test_retry_budget_is_rejected_before_any_provider_call() -> None:
    provider = FakeYouTubeProvider()
    executor, clock = make_executor(provider, retry_policy=RetryPolicy(3, 1, 8))

    with pytest.raises(DomainError) as captured:
        executor.execute(public_metadata_request(), QuotaBudget(remaining_units=1))

    assert captured.value.code is ErrorCode.QUOTA_EXCEEDED
    assert provider.calls == []
    assert clock.waits == []


def test_public_read_runs_without_an_authorization_dependency() -> None:
    provider = FakeYouTubeProvider(
        scripted_outcomes=[ProviderResponse(records=({"id": "public-video"},))]
    )
    executor, _ = make_executor(provider)

    result = executor.execute(public_metadata_request(), QuotaBudget(remaining_units=3))

    assert result.quota.estimated_units == 3
    assert result.response.records == ({"id": "public-video"},)
    assert provider.calls == [public_metadata_request()]


def test_configured_costs_control_the_quota_estimate() -> None:
    policy = QuotaPolicy(
        {
            ProviderOperation.VIDEO_SEARCH: 7,
            ProviderOperation.VIDEO_METADATA: 2,
        }
    )

    estimate = policy.preflight(
        (ProviderOperation.VIDEO_SEARCH, ProviderOperation.VIDEO_METADATA),
        QuotaBudget(remaining_units=9),
    )

    assert estimate.estimated_units == 9
    assert estimate.remaining_units == 9


@pytest.mark.parametrize("remaining_units", [-1, 1.5, True])
def test_quota_budget_rejects_invalid_remaining_units(remaining_units: object) -> None:
    with pytest.raises(ValueError):
        QuotaBudget(remaining_units=remaining_units)  # type: ignore[arg-type]


def test_quota_policy_rejects_a_non_integer_cost() -> None:
    with pytest.raises(ValueError):
        QuotaPolicy({ProviderOperation.VIDEO_METADATA: 1.5})  # type: ignore[dict-item]


def test_transient_failure_retries_with_injected_clock_and_jitter() -> None:
    provider = FakeYouTubeProvider(
        scripted_outcomes=[
            ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE),
            ProviderFailure(ProviderFailureKind.RATE_LIMITED, retry_after_seconds=4),
            ProviderResponse(records=()),
        ]
    )
    executor, clock = make_executor(provider)

    executor.execute(public_metadata_request(), QuotaBudget(remaining_units=3))

    assert len(provider.calls) == 3
    assert clock.waits == [1, 4]


def test_retry_uses_the_injected_jitter_function() -> None:
    provider = FakeYouTubeProvider(
        scripted_outcomes=[
            ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE),
            ProviderResponse(records=()),
        ]
    )
    executor, clock = make_executor(provider, jitter=lambda delay: delay + 0.5)

    executor.execute(public_metadata_request(), QuotaBudget(remaining_units=3))

    assert clock.waits == [1.5]


def test_permanent_provider_failure_is_not_retried() -> None:
    provider = FakeYouTubeProvider(
        scripted_outcomes=[ProviderFailure(ProviderFailureKind.PERMISSION_DENIED)]
    )
    executor, clock = make_executor(provider)

    with pytest.raises(ProviderFailure):
        executor.execute(public_metadata_request(), QuotaBudget(remaining_units=3))

    assert len(provider.calls) == 1
    assert clock.waits == []


def test_retry_stops_at_the_configured_attempt_limit() -> None:
    provider = FakeYouTubeProvider(
        scripted_outcomes=[
            ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE),
            ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE),
            ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE),
        ]
    )
    executor, clock = make_executor(provider, retry_policy=RetryPolicy(3, 2, 3))

    with pytest.raises(ProviderFailure):
        executor.execute(public_metadata_request(), QuotaBudget(remaining_units=3))

    assert len(provider.calls) == 3
    assert clock.waits == [2, 3]
