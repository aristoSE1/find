"""Table-driven coverage for FR-1.1 video reference parsing."""

from __future__ import annotations

import pytest

from youtube_intelligence_mcp.application import VideoDiscoveryService
from youtube_intelligence_mcp.domain import DomainError, ErrorCode, VideoReference
from youtube_intelligence_mcp.providers import (
    FakeYouTubeProvider,
    PreflightedReadExecutor,
    ProviderOperation,
    QuotaBudget,
    QuotaPolicy,
    RetryExecutor,
    RetryPolicy,
)


class NoWaitClock:
    def sleep(self, seconds: float) -> None:
        raise AssertionError(f"unexpected retry wait: {seconds}")


@pytest.mark.parametrize(
    ("value", "expected"),
    [
        ("dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://www.youtube.com/watch?v=dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://youtube.com/watch?v=dQw4w9WgXcQ&t=42", "dQw4w9WgXcQ"),
        ("https://www.youtube.com/shorts/dQw4w9WgXcQ", "dQw4w9WgXcQ"),
        ("https://youtu.be/dQw4w9WgXcQ?t=42", "dQw4w9WgXcQ"),
    ],
)
def test_video_reference_accepts_supported_forms(value: str, expected: str) -> None:
    reference = VideoReference.parse(value)

    assert reference.video_id == expected
    assert reference == VideoReference.from_input(value)


@pytest.mark.parametrize(
    "value",
    [
        "dQw4w9WgXC",
        "dQw4w9WgXcQ ",
        " dQw4w9WgXcQ",
        "https://www.youtube.com/watch",
        "https://www.youtube.com/watch?v=",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ&v=otherid",
        "http://www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://youtube.com.evil.example/watch?v=dQw4w9WgXcQ",
        "https://user:password@www.youtube.com/watch?v=dQw4w9WgXcQ",
        "https://www.youtube.com/shorts/dQw4w9WgXcQ/extra",
        "https://youtu.be/dQw4w9WgXcQ/extra",
        "https://youtu.be/too-short",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ%20",
        "https://www.youtube.com/watch?v=dQw4w9WgXcQ other",
        None,
        123,
    ],
)
def test_video_reference_rejects_unsafe_or_malformed_forms(value: object) -> None:
    with pytest.raises(DomainError) as captured:
        VideoReference.parse(value)

    assert captured.value.code is ErrorCode.VALIDATION_ERROR
    payload = captured.value.as_dict()
    assert payload["details"]["field"] == "video_reference"
    assert payload["recovery"]


def test_video_reference_is_immutable() -> None:
    reference = VideoReference.parse("dQw4w9WgXcQ")

    with pytest.raises(AttributeError):
        reference.video_id = "other-id"  # type: ignore[misc]


def test_invalid_reference_is_rejected_before_fake_provider_call() -> None:
    provider = FakeYouTubeProvider()
    service = VideoDiscoveryService(
        PreflightedReadExecutor(
            provider=provider,
            quota_policy=QuotaPolicy({ProviderOperation.VIDEO_METADATA: 1}),
            retry_executor=RetryExecutor(
                policy=RetryPolicy(1, 1, 1),
                clock=NoWaitClock(),
                jitter=lambda delay: delay,
            ),
        )
    )

    with pytest.raises(DomainError) as captured:
        service.find_similar_videos(
            "https://evil.example/watch?v=dQw4w9WgXcQ",
            budget=QuotaBudget(remaining_units=1),
        )

    assert captured.value.code is ErrorCode.VALIDATION_ERROR
    assert provider.calls == []
