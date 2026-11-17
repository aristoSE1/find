"""Transport-independent entry point for video discovery reads."""

from __future__ import annotations

from youtube_intelligence_mcp.domain import PageRequest, VideoReference
from youtube_intelligence_mcp.providers import (
    PreflightedReadExecutor,
    PreflightedReadResult,
    ProviderAccess,
    ProviderOperation,
    ProviderRequest,
    QuotaBudget,
)


class VideoDiscoveryService:
    """Validate a discovery request before entering quota and provider boundaries."""

    def __init__(self, executor: PreflightedReadExecutor) -> None:
        self._executor = executor

    def find_similar_videos(
        self,
        video_reference: object,
        *,
        limit: object = 10,
        budget: QuotaBudget,
    ) -> PreflightedReadResult:
        """Read source metadata after validating the canonical video reference."""

        reference = VideoReference.parse(video_reference)
        page = PageRequest.from_values(limit=limit)
        request = ProviderRequest(
            operation=ProviderOperation.VIDEO_METADATA,
            access=ProviderAccess.PUBLIC,
            parameters={"video_id": reference.video_id, "limit": page.limit},
        )
        return self._executor.execute(request, budget)
