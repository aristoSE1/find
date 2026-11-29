"""FR-1.5 declared audio language filter coverage."""

import anyio
from mcp import Client

from youtube_intelligence_mcp.application.video_filters import VideoSimilarityFilters
from youtube_intelligence_mcp.application.video_metadata import project_video_metadata
from youtube_intelligence_mcp.providers import (
    FakeYouTubeProvider,
    ProviderOperation,
    ProviderResponse,
)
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


def test_mcp_filters_declared_audio_and_keeps_unfiltered_candidates() -> None:
    records = (
        {"video_id": "bbbbbbbbbbb", "title": "Systems", "default_audio_language": "en-US"},
        {"video_id": "ccccccccccc", "title": "Systems", "default_audio_language": "fr"},
        {"video_id": "ddddddddddd", "title": "Systems", "default_language": "en"},
        {"video_id": "eeeeeeeeeee", "title": "Systems", "default_audio_language": "bad!"},
    )

    def response(request):
        if request.operation is ProviderOperation.VIDEO_METADATA:
            return ProviderResponse(({"title": "Systems"},))
        return ProviderResponse(records)

    provider = FakeYouTubeProvider(default_response=response)

    async def scenario() -> None:
        with anyio.fail_after(10):
            async with Client(
                build_server(MCPDependencies(video_provider=provider)), raise_exceptions=False
            ) as client:
                arguments = {"video_reference": "aaaaaaaaaaa", "limit": 10}
                filtered = await client.call_tool(
                    "find_similar_videos", {**arguments, "language": "EN-gb"}
                )
                assert not filtered.is_error
                assert [x["video_id"] for x in response_payload(filtered)["data"]["items"]] == [
                    "bbbbbbbbbbb"
                ]
                unfiltered = await client.call_tool("find_similar_videos", arguments)
                assert not unfiltered.is_error
                assert {x["video_id"] for x in response_payload(unfiltered)["data"]["items"]} == {
                    "bbbbbbbbbbb",
                    "ccccccccccc",
                    "ddddddddddd",
                    "eeeeeeeeeee",
                }

    anyio.run(scenario, backend="trio")
