"""Map discovery results into the FR-5 planner and build immutable proposals."""

from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta
from typing import Any

from youtube_intelligence_mcp.persistence import PlaylistProposal

from .playlist_planning import PlaylistCandidate, PlaylistConstraints, PlaylistPlan
from .video_candidate_discovery import VideoCandidateDiscoveryResult


def candidates_from_discovery(
    result: VideoCandidateDiscoveryResult,
) -> tuple[PlaylistCandidate, ...]:
    """Use similarity scores as relevance and projected durations as length evidence.

    Only ranked matches become candidates, so the source video, unavailable records
    and malformed IDs stay excluded. Provider text never reaches the planner.
    Language is projected from declared default audio language when available.
    """

    scores = {match.video_id: match.score for match in result.similarity.matches}
    return tuple(
        PlaylistCandidate(
            metadata.video_id,
            metadata.duration_seconds,
            scores[metadata.video_id],
            metadata.language,
        )
        for metadata in result.candidates
        if metadata.video_id in scores
    )


def stored_constraints(constraints: PlaylistConstraints) -> dict[str, Any]:
    """Return the JSON-safe normalised constraints recorded with a proposal."""

    return {
        "topic": constraints.topic,
        "target_total_seconds": constraints.target_total_seconds,
        "max_video_seconds": constraints.max_video_seconds,
        "language": constraints.language,
        "title": constraints.title,
        "privacy": constraints.privacy,
        "include_video_ids": list(constraints.include_video_ids),
        "exclude_video_ids": list(constraints.exclude_video_ids),
    }


def proposal_from_plan(
    plan: PlaylistPlan,
    *,
    proposal_id: str,
    owner_context: str,
    now: datetime,
    expires_in_seconds: int,
) -> PlaylistProposal:
    """Build an immutable proposal whose hash covers constraints, order, length and owner."""

    if not plan.items:
        raise ValueError("an empty plan cannot become a proposal")
    constraints = stored_constraints(plan.constraints)
    ordered_ids = tuple(item.video_id for item in plan.items)
    canonical = {
        "constraints": constraints,
        "ordered_video_ids": list(ordered_ids),
        "owner_context": owner_context,
        "total_duration_seconds": plan.total_duration_seconds,
    }
    content_hash = hashlib.sha256(
        json.dumps(canonical, sort_keys=True, separators=(",", ":")).encode("utf-8")
    ).hexdigest()
    return PlaylistProposal(
        proposal_id,
        owner_context,
        constraints,
        ordered_ids,
        plan.total_duration_seconds,
        content_hash,
        now,
        now + timedelta(seconds=expires_in_seconds),
    )
