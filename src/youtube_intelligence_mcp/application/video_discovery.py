"""Transport-independent entry point for video discovery reads."""

from __future__ import annotations

from dataclasses import dataclass

from youtube_intelligence_mcp.domain import PageRequest, VideoReference
from youtube_intelligence_mcp.providers import (
    PreflightedReadExecutor,
    PreflightedReadResult,
    ProviderAccess,
    ProviderOperation,
    ProviderRequest,
    QuotaBudget,
)


@dataclass(frozen=True, slots=True)
class VideoDiscoveryRequest:
    """Validated discovery input passed from transport to provider orchestration."""

    reference: VideoReference
    limit: int

    @property
    def video_id(self) -> str:
        """Return the canonical provider-facing video identifier."""

        return self.reference.video_id


class VideoDiscoveryService:
    """Validate discovery input before quota and provider boundaries."""

    @staticmethod
    def prepare(video_reference: object, limit: object = 10) -> VideoDiscoveryRequest:
        """Parse the reference and validate the bounded result limit."""

        return VideoDiscoveryRequest(
            reference=VideoReference.parse(video_reference),
            limit=PageRequest.from_values(limit=limit).limit,
        )

    def __init__(self, executor: PreflightedReadExecutor | None = None) -> None:
        self._executor = executor

    def find_similar_videos(
        self,
        video_reference: object,
        *,
        limit: object = 10,
        budget: QuotaBudget,
    ) -> PreflightedReadResult:
        """Read source metadata after validating the canonical video reference."""

        validated = self.prepare(video_reference, limit)
        provider_request = ProviderRequest(
            operation=ProviderOperation.VIDEO_METADATA,
            access=ProviderAccess.PUBLIC,
            parameters={"video_id": validated.video_id, "limit": validated.limit},
        )
        if self._executor is None:
            raise RuntimeError("A preflighted read executor is required for provider execution.")
        return self._executor.execute(provider_request, budget)
