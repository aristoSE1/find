"""Hydrate bounded video observations without changing their source or dates."""

import re
from collections.abc import Mapping, Sequence
from typing import Any

from youtube_intelligence_mcp.providers import (
    PreflightedReadExecutor,
    ProviderAccess,
    ProviderOperation,
    ProviderRequest,
)
from youtube_intelligence_mcp.providers.authorized_youtube import library_read_plan

_ID = re.compile(r"[A-Za-z0-9_-]{11}\Z")
_FIELDS = (
    "title",
    "description",
    "tags",
    "channel_id",
    "channel_title",
    "category_id",
    "published_at",
    "duration_seconds",
)


def planned_library_operations(
    max_playlists: int | None, sample_limit: int, hydrate_library: bool
) -> tuple[ProviderOperation, ...]:
    """Conservative logical reads; executor adds retry allowance at preflight."""
    if max_playlists is not None:
        return library_read_plan(
            max_playlists, sample_limit=sample_limit, hydrate_library=hydrate_library
        )
    if (
        not isinstance(hydrate_library, bool)
        or isinstance(sample_limit, bool)
        or not isinstance(sample_limit, int)
        or not 1 <= sample_limit <= 50
    ):
        raise ValueError("invalid library plan")
    return (ProviderOperation.AUTHORIZED_LIBRARY,) + (
        (ProviderOperation.AUTHORIZED_VIDEO_METADATA,) if hydrate_library else ()
    )


def hydrate_library_records(
    executor: PreflightedReadExecutor, records: Sequence[object]
) -> tuple[tuple[object, ...], bool]:
    """Batch unique video IDs; preserve per-observation source and playlist addition date."""
    ids = list(
        dict.fromkeys(
            record["video_id"]
            for record in records
            if isinstance(record, Mapping)
            and record.get("source") in {"liked_videos", "playlists"}
            and isinstance(record.get("video_id"), str)
            and _ID.fullmatch(record["video_id"])
        )
    )
    metadata: dict[str, Mapping[str, Any]] = {}
    partial = False
    for start in range(0, len(ids), 50):
        batch = ids[start : start + 50]
        response = executor.execute_after_preflight(
            ProviderRequest(
                ProviderOperation.AUTHORIZED_VIDEO_METADATA,
                ProviderAccess.AUTHORIZED,
                {"video_ids": batch},
            )
        )
        partial = partial or response.partial
        for record in response.records:
            if isinstance(record, Mapping) and record.get("video_id") in batch:
                metadata[record["video_id"]] = record
        partial = partial or any(video_id not in metadata for video_id in batch)
    output: list[object] = []
    for record in records:
        if not isinstance(record, Mapping) or record.get("source") not in {
            "liked_videos",
            "playlists",
        }:
            output.append(record)
            continue
        video_id = record.get("video_id")
        data = metadata.get(video_id) if isinstance(video_id, str) else None
        if data is None:
            partial = True
        merged = dict(record)
        merged.update({field: data.get(field) if data is not None else None for field in _FIELDS})
        output.append(merged)
    return tuple(output), partial
