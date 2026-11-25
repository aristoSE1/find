"""Bounded channel discovery, upload sampling and local ranking for FR-2."""

import time
from collections.abc import Callable
from dataclasses import replace
from random import uniform
from typing import Any
from urllib.parse import unquote

from ..domain.channel_references import CHANNEL_ID, channel_reference
from ..domain.contracts import validate_integer
from ..domain.errors import ProviderFailureKind
from ..providers import (
    ProviderFailure,
    ProviderOperation,
    QuotaBudget,
    QuotaPolicy,
    RetryExecutor,
    RetryPolicy,
)
from ..scoring.channel_similarity import ChannelSimilarityDocument, rank_channel_similarity

ChannelRead = Callable[[str, dict[str, str | int]], list[dict[str, Any]]]
_PROFILE_PARTS = "snippet,topicDetails,contentDetails"


def _text(value: object) -> str:
    return value if isinstance(value, str) else ""


def _profile(record: dict[str, Any]) -> ChannelSimilarityDocument:
    snippet = record.get("snippet", {})
    topics = record.get("topicDetails", {}).get("topicCategories", [])
    return ChannelSimilarityDocument(
        record["id"],
        _text(snippet.get("title")),
        _text(snippet.get("description")),
        tuple(unquote(url.rsplit("/", 1)[-1]) for url in topics if isinstance(url, str)),
    )


def _with_uploads(
    read: ChannelRead, record: dict[str, Any], sample: int
) -> ChannelSimilarityDocument:
    profile = _profile(record)
    playlist = record.get("contentDetails", {}).get("relatedPlaylists", {}).get("uploads")
    if not playlist or not sample:
        return profile
    try:
        uploads = read(
            "playlistItems",
            {"part": "contentDetails", "playlistId": playlist, "maxResults": sample},
        )
    except ProviderFailure as error:
        if error.kind in (
            ProviderFailureKind.ENTITY_UNAVAILABLE,
            ProviderFailureKind.ENTITY_NOT_FOUND,
        ):
            return profile
        raise
    ids = [item.get("contentDetails", {}).get("videoId") for item in uploads[:sample]]
    ids = [vid for vid in ids if isinstance(vid, str) and len(vid) == 11]
    if not ids:
        return profile
    videos = read("videos", {"part": "snippet,status", "id": ",".join(ids)})
    categories, metadata = [], []
    for video in videos[:sample]:
        snippet = video.get("snippet", {})
        if (
            video.get("id") not in ids
            or snippet.get("channelId") != profile.channel_id
            or video.get("status", {}).get("privacyStatus") != "public"
        ):
            continue
        categories.append(_text(snippet.get("categoryId")))
        metadata.extend((_text(snippet.get("title")), _text(snippet.get("description"))))
        metadata.extend(_text(tag) for tag in snippet.get("tags", []))
    return replace(profile, categories=" ".join(categories), upload_metadata=" ".join(metadata))


def find_channels(
    read: ChannelRead,
    policy: QuotaPolicy,
    budget: int,
    reference: str,
    limit: int,
    maximum_candidates: int,
    upload_sample: int,
    *,
    retry_executor: RetryExecutor | None = None,
) -> dict[str, Any]:
    selector, value = channel_reference(reference)
    count = validate_integer(
        maximum_candidates, field="maximum_channel_candidates", minimum=1, maximum=50, example="10"
    )
    sample = validate_integer(
        upload_sample, field="channel_upload_sample", minimum=0, maximum=50, example="3"
    )
    op = ProviderOperation
    operations = [op.CHANNEL_METADATA, op.CHANNEL_SEARCH, op.CHANNEL_METADATA]
    if sample:
        operations.extend([op.CHANNEL_UPLOADS, op.VIDEO_METADATA] * (1 + count))
    retries = retry_executor or RetryExecutor(
        RetryPolicy(3, 0.25, 1), clock=time, jitter=lambda delay: uniform(delay / 2, delay)
    )
    estimate = policy.preflight(operations * retries.max_attempts, QuotaBudget(budget))

    def read_with_retry(resource: str, params: dict[str, str | int]) -> list[dict[str, Any]]:
        return retries.execute(lambda: read(resource, params))

    records = read_with_retry("channels", {"part": _PROFILE_PARTS, selector: value})
    if (
        not records
        or not CHANNEL_ID.fullmatch(_text(records[0].get("id")))
        or (selector == "id" and records[0]["id"] != value)
    ):
        raise ProviderFailure(ProviderFailureKind.ENTITY_NOT_FOUND)
    source = _with_uploads(read_with_retry, records[0], sample)
    query = " ".join(source.topics) or source.title or source.upload_metadata
    candidates = {}
    if query.strip():
        hits = read_with_retry(
            "search", {"part": "snippet", "type": "channel", "q": query[:256], "maxResults": count}
        )
        ids = {hit.get("id", {}).get("channelId") for hit in hits[:count]}
        eligible = sorted(
            cid for cid in ids if CHANNEL_ID.fullmatch(_text(cid)) and cid != source.channel_id
        )
        if eligible:
            profiles = read_with_retry(
                "channels", {"part": _PROFILE_PARTS, "id": ",".join(eligible)}
            )
            for record in profiles[:count]:
                cid = record.get("id")
                if cid in eligible and cid not in candidates:
                    candidates[cid] = _with_uploads(read_with_retry, record, sample)
    ranked = rank_channel_similarity(source, candidates.values())
    base_url = "https://www.youtube.com/channel/"
    return {
        "source_url": base_url + source.channel_id,
        "source_channel_id": source.channel_id,
        "estimated_quota_units": estimate.estimated_units,
        "items": [
            {
                "channel_id": r.channel_id,
                "url": base_url + r.channel_id,
                "title": candidates[r.channel_id].title,
                "score": r.score,
                "explanation": list(r.explanation),
            }
            for r in ranked[:limit]
        ],
    }
