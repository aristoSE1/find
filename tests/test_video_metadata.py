"""Offline S3-02 tests for quota-preflighted public video metadata reads."""

from __future__ import annotations

import pytest

from youtube_intelligence_mcp.application import VideoMetadataReadConfig, VideoMetadataService
from youtube_intelligence_mcp.domain import DomainError, ErrorCode, VideoReference
from youtube_intelligence_mcp.domain.errors import ProviderFailureKind
from youtube_intelligence_mcp.providers import (
    FakeYouTubeProvider,
    PreflightedReadExecutor,
    ProviderFailure,
    ProviderOperation,
    ProviderResponse,
    QuotaPolicy,
    RetryExecutor,
    RetryPolicy,
)


class RecordingClock:
    def __init__(self) -> None:
        self.waits: list[float] = []

    def sleep(self, seconds: float) -> None:
        self.waits.append(seconds)


def make_service(
    provider: FakeYouTubeProvider,
    *,
    config: VideoMetadataReadConfig | None = None,
    cost: int = 1,
    clock: RecordingClock | None = None,
    retry_policy: RetryPolicy | None = None,
) -> tuple[VideoMetadataService, RecordingClock]:
    recording_clock = clock or RecordingClock()
    executor = PreflightedReadExecutor(
        provider=provider,
        quota_policy=QuotaPolicy({ProviderOperation.VIDEO_METADATA: cost}),
        retry_executor=RetryExecutor(
            policy=retry_policy or RetryPolicy(3, 1, 4),
            clock=recording_clock,
            jitter=lambda delay: delay,
        ),
    )
    return (
        VideoMetadataService(
            executor,
            config
            or VideoMetadataReadConfig(
                operation_cost=cost, remaining_budget=cost * executor.max_attempts
            ),
        ),
        recording_clock,
    )


def reference() -> VideoReference:
    return VideoReference.parse("dQw4w9WgXcQ")


def test_allowed_read_uses_one_public_request_with_only_canonical_id() -> None:
    provider = FakeYouTubeProvider(
        scripted_outcomes=[
            ProviderResponse(
                records=(
                    {
                        "video_id": "ignored-provider-id",
                        "title": "  Systems  ",
                        "description": "A description",
                        "tags": [" systems ", 12, ""],
                        "channel_id": "channel-1",
                        "channel_title": "Channel",
                        "duration_seconds": 120,
                        "published_at": "2026-01-01T00:00:00Z",
                        "raw_payload": "must not escape",
                    },
                )
            )
        ]
    )
    service, clock = make_service(provider)

    result = service.read(reference())

    assert provider.calls[0].operation is ProviderOperation.VIDEO_METADATA
    assert provider.calls[0].access.value == "public"
    assert provider.calls[0].parameters == {"video_id": "dQw4w9WgXcQ"}
    assert len(provider.calls) == 1
    assert clock.waits == []
    assert result.metadata.video_id == "dQw4w9WgXcQ"
    assert result.metadata.title == "Systems"
    assert result.metadata.tags == ("systems",)
    assert result.metadata.duration_seconds == 120
    assert result.quota.estimated_units == 3
    assert not hasattr(result.metadata, "raw_payload")


def test_over_budget_rejects_before_provider_or_retry_activity() -> None:
    provider = FakeYouTubeProvider()
    service, clock = make_service(
        provider,
        config=VideoMetadataReadConfig(operation_cost=5, remaining_budget=14),
        cost=5,
    )

    with pytest.raises(DomainError) as captured:
        service.read(reference())

    assert captured.value.code is ErrorCode.QUOTA_EXCEEDED
    assert provider.calls == []
    assert clock.waits == []


@pytest.mark.parametrize(
    "invalid_reference",
    [VideoReference("not-a-canonical-id"), "dQw4w9WgXcQ"],
    ids=["forged_video_reference", "wrong_input_type"],
)
def test_invalid_reference_rejected_before_provider_or_retry_activity(
    invalid_reference: object,
) -> None:
    provider = FakeYouTubeProvider()
    service, clock = make_service(provider)

    with pytest.raises(DomainError) as captured:
        service.read(invalid_reference)  # type: ignore[arg-type]

    assert captured.value.code is ErrorCode.VALIDATION_ERROR
    assert provider.calls == []
    assert clock.waits == []


@pytest.mark.parametrize("field", ["operation_cost", "remaining_budget"])
def test_invalid_configuration_returns_stable_error_before_provider_activity(field: str) -> None:
    values = {"operation_cost": 1, "remaining_budget": 1}
    values[field] = -1
    provider = FakeYouTubeProvider()

    with pytest.raises(DomainError) as captured:
        VideoMetadataReadConfig(**values)

    assert captured.value.code is ErrorCode.VALIDATION_ERROR
    assert provider.calls == []


@pytest.mark.parametrize(
    ("failure", "code"),
    [
        (ProviderFailureKind.ENTITY_NOT_FOUND, ErrorCode.NOT_FOUND),
        (ProviderFailureKind.ENTITY_UNAVAILABLE, ErrorCode.UNAVAILABLE),
        (ProviderFailureKind.QUOTA_EXCEEDED, ErrorCode.QUOTA_EXCEEDED),
        (ProviderFailureKind.RATE_LIMITED, ErrorCode.RATE_LIMITED),
    ],
)
def test_provider_failures_map_to_stable_safe_errors(
    failure: ProviderFailureKind,
    code: ErrorCode,
) -> None:
    provider = FakeYouTubeProvider(
        scripted_outcomes=[ProviderFailure(failure, retry_after_seconds=0.5)]
    )
    service, clock = make_service(provider, retry_policy=RetryPolicy(1, 1, 4))

    with pytest.raises(DomainError) as captured:
        service.read(reference())

    assert captured.value.code is code
    assert captured.value.as_dict()["message"]
    assert captured.value.as_dict()["recovery"]
    if code is ErrorCode.RATE_LIMITED:
        assert captured.value.as_dict()["details"]["retry_after_seconds"] == 0.5
    assert clock.waits == []


def test_transient_provider_failure_retries_with_injected_clock() -> None:
    provider = FakeYouTubeProvider(
        scripted_outcomes=[
            ProviderFailure(ProviderFailureKind.TRANSIENT_FAILURE),
            ProviderResponse(records=({"title": "Recovered"},)),
        ]
    )
    service, clock = make_service(provider)

    result = service.read(reference())

    assert result.metadata.title == "Recovered"
    assert len(provider.calls) == 2
    assert clock.waits == [1]


def test_unexpected_provider_failure_maps_to_internal_error_without_payload() -> None:
    class BrokenProvider(FakeYouTubeProvider):
        def execute_read(self, request: object) -> ProviderResponse:
            raise RuntimeError("provider payload should not escape")

    provider = BrokenProvider()
    service, _ = make_service(provider)

    with pytest.raises(DomainError) as captured:
        service.read(reference())

    assert captured.value.code is ErrorCode.INTERNAL_ERROR
    assert "provider payload" not in str(captured.value)
