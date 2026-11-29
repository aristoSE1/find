"""FR-1.5 declared audio language filter coverage."""

import anyio
from mcp import Client

from youtube_intelligence_mcp.application.video_filters import VideoSimilarityFilters
from youtube_intelligence_mcp.application.video_metadata import project_video_metadata
from youtube_intelligence_mcp.providers import FakeYouTubeProvider
from youtube_intelligence_mcp.transport.client_results import response_payload
from youtube_intelligence_mcp.transport.server import MCPDependencies, build_server


def test_audio_language_projection_and_filter() -> None:
    filters = VideoSimilarityFilters.from_values(language=" EN-gb ")
    assert filters.matches(
        project_video_metadata("aaaaaaaaaaa", {"default_audio_language": "en-US"})
    )
    assert not filters.matches(project_video_metadata("bbbbbbbbbbb", {"default_language": "en"}))
    assert not filters.matches(
        project_video_metadata("ccccccccccc", {"default_audio_language": "bad!"})
    )


def test_invalid_language_rejected_before_provider_activity() -> None:
    provider = FakeYouTubeProvider()

    async def scenario() -> None:
        async with Client(
            build_server(MCPDependencies(video_provider=provider)), raise_exceptions=False
        ) as client:
            result = await client.call_tool(
                "find_similar_videos", {"video_reference": "aaaaaaaaaaa", "language": "invalid!"}
            )
            assert response_payload(result)["error"]["code"] == "validation_error"

    anyio.run(scenario, backend="trio")
    assert provider.calls == []
