"""Offline, deterministic playlist constraint planning (FR-5.1 to FR-5.3)."""

from __future__ import annotations

import math
import re
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from youtube_intelligence_mcp.domain.contracts import (
    validate_enum,
    validate_identifier,
    validate_integer,
    validate_text,
)
from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode
from youtube_intelligence_mcp.providers.contracts import ProviderOperation
from youtube_intelligence_mcp.providers.quota import QuotaPolicy

MAX_PLAYLIST_ITEMS = 50
TARGET_FILL_TOLERANCE = 0.1
SUPPORTED_PRIVACY = frozenset({"private", "public", "unlisted"})
_VIDEO_ID = re.compile(r"[A-Za-z0-9_-]{1,64}")
_LANGUAGE = re.compile(r"[A-Za-z]{2,3}(?:-[A-Za-z0-9]{2,8})*")


def _constraint_error(field: str, message: str, recovery: str, example: str) -> DomainError:
    return DomainError(
        ErrorCode.VALIDATION_ERROR,
        message,
        recovery,
        {"field": field, "accepted_format": recovery, "example": example},
    )


def _video_ids(values: object, *, field: str, maximum: int) -> tuple[str, ...]:
    if not isinstance(values, (list, tuple)) or len(values) > maximum:
        raise _constraint_error(
            field,
            f"{field} has an invalid value.",
            f"Provide at most {maximum} canonical video IDs.",
            '["video-alpha"]',
        )
    ids = tuple(
        validate_identifier(
            value,
            field=field,
            pattern=_VIDEO_ID,
            accepted_format="canonical YouTube video identifiers",
            example="video-alpha",
        )
        for value in values
    )
    if len(set(ids)) != len(ids):
        raise _constraint_error(
            field,
            f"{field} contains a repeated video ID.",
            "List each video ID once.",
            '["video-alpha", "video-beta"]',
        )
    return ids


def _primary_language(tag: str) -> str:
    return tag.casefold().split("-", 1)[0]


@dataclass(frozen=True, slots=True)
class PlaylistConstraints:
    """Validated, normalised user constraints for one playlist proposal."""

    topic: str
    target_total_seconds: int
    max_video_seconds: int
    language: str | None
    title: str
    privacy: str
    include_video_ids: tuple[str, ...]
    exclude_video_ids: tuple[str, ...]

    @classmethod
    def from_values(
        cls,
        *,
        topic: object,
        target_total_minutes: object,
        max_video_minutes: object,
        language: object | None = None,
        title: object | None = None,
        privacy: object = "private",
        include_video_ids: object = (),
        exclude_video_ids: object = (),
    ) -> PlaylistConstraints:
        """Reject invalid or contradictory constraints before any provider activity."""

        normalized_topic = validate_text(
            topic, field="topic", max_length=200, example="linear algebra"
        )
        target = validate_integer(
            target_total_minutes,
            field="target_total_minutes",
            minimum=1,
            maximum=1440,
            example="120",
        )
        maximum = validate_integer(
            max_video_minutes, field="max_video_minutes", minimum=1, maximum=720, example="20"
        )
        if maximum > target:
            raise _constraint_error(
                "max_video_minutes",
                "max_video_minutes cannot exceed target_total_minutes.",
                "Choose a maximum video length no longer than the target total.",
                "target_total_minutes=120 and max_video_minutes=20",
            )
        normalized_language = None
        if language is not None:
            normalized_language = validate_identifier(
                language,
                field="language",
                pattern=_LANGUAGE,
                accepted_format="a BCP 47 language tag",
                example="en",
            ).casefold()
        normalized_title = (
            normalized_topic
            if title is None
            else validate_text(title, field="title", max_length=150, example="Linear algebra")
        )
        normalized_privacy = validate_enum(
            privacy, field="privacy", allowed_values=SUPPORTED_PRIVACY, example="private"
        )
        includes = _video_ids(
            include_video_ids, field="include_video_ids", maximum=MAX_PLAYLIST_ITEMS
        )
        excludes = _video_ids(exclude_video_ids, field="exclude_video_ids", maximum=200)
        if set(includes) & set(excludes):
            raise _constraint_error(
                "exclude_video_ids",
                "A video cannot be both included and excluded.",
                "Remove the video from include_video_ids or exclude_video_ids.",
                'include_video_ids=["video-alpha"] and exclude_video_ids=["video-beta"]',
            )
        return cls(
            normalized_topic,
            target * 60,
            maximum * 60,
            normalized_language,
            normalized_title,
            normalized_privacy,
            includes,
            excludes,
        )


@dataclass(frozen=True, slots=True)
class PlaylistCandidate:
    """Planner-owned candidate projection; relevance comes from an upstream ranker."""

    video_id: str
    duration_seconds: int | None
    relevance: float
    language: str | None = None


@dataclass(frozen=True, slots=True)
class PlaylistPlan:
    """Deterministic ordered selection and its constraint evidence."""

    constraints: PlaylistConstraints
    items: tuple[PlaylistCandidate, ...]
    total_duration_seconds: int
    constraint_status: Mapping[str, str]
    skipped: Mapping[str, int]
    warnings: tuple[str, ...]
    estimated_quota_units: int


def _validated(candidates: Iterable[object]) -> dict[str, PlaylistCandidate]:
    best: dict[str, PlaylistCandidate] = {}
    for item in candidates:
        if not isinstance(item, PlaylistCandidate) or not _VIDEO_ID.fullmatch(item.video_id):
            raise ValueError("candidates must be PlaylistCandidate values with canonical IDs")
        duration = item.duration_seconds
        if duration is not None and (
            isinstance(duration, bool) or not isinstance(duration, int) or duration < 0
        ):
            raise ValueError("candidate duration_seconds must be a non-negative integer or None")
        if (
            isinstance(item.relevance, bool)
            or not isinstance(item.relevance, (int, float))
            or not math.isfinite(item.relevance)
        ):
            raise ValueError("candidate relevance must be a finite number")
        current = best.get(item.video_id)
        if current is None or _rank_key(item) < _rank_key(current):
            best[item.video_id] = item
    return best


def _rank_key(item: PlaylistCandidate) -> tuple[float, float, str]:
    duration = item.duration_seconds if item.duration_seconds is not None else math.inf
    return (-item.relevance, duration, item.video_id)


def _rejection(item: PlaylistCandidate, constraints: PlaylistConstraints) -> str | None:
    # YouTube reports live and upcoming broadcasts as P0D, so zero is not a usable length.
    if not item.duration_seconds:
        return "unknown_duration"
    if item.duration_seconds > constraints.max_video_seconds:
        return "over_max_video_duration"
    if (
        constraints.language is not None
        and item.language is not None
        and _primary_language(item.language) != _primary_language(constraints.language)
    ):
        return "language_mismatch"
    return None


def _include_error(video_id: str, reason: str) -> DomainError:
    return _constraint_error(
        "include_video_ids",
        f"Included video {video_id} cannot be used: {reason}.",
        "Remove the video from include_video_ids or relax the conflicting constraint.",
        '["video-alpha"]',
    )


def plan_playlist(
    constraints: PlaylistConstraints,
    candidates: Iterable[PlaylistCandidate],
    *,
    quota_policy: QuotaPolicy,
) -> PlaylistPlan:
    """Select an ordered, constraint-satisfying playlist from supplied candidates."""

    pool = _validated(candidates)
    selected: list[PlaylistCandidate] = []
    total = 0
    for video_id in constraints.include_video_ids:
        item = pool.pop(video_id, None)
        if item is None:
            raise _include_error(video_id, "it is not among the candidates")
        reason = _rejection(item, constraints)
        if reason is not None:
            raise _include_error(video_id, reason.replace("_", " "))
        selected.append(item)
        total += item.duration_seconds or 0
    if total > constraints.target_total_seconds:
        raise _include_error(constraints.include_video_ids[-1], "includes exceed the target total")

    skipped: dict[str, int] = {}
    eligible: list[PlaylistCandidate] = []
    excluded = set(constraints.exclude_video_ids)
    for item in pool.values():
        reason = "excluded" if item.video_id in excluded else _rejection(item, constraints)
        if reason is None:
            eligible.append(item)
        else:
            skipped[reason] = skipped.get(reason, 0) + 1

    warnings: list[str] = []
    for item in sorted(eligible, key=_rank_key):
        if len(selected) == MAX_PLAYLIST_ITEMS:
            warnings.append("item_limit_reached")
            break
        duration = item.duration_seconds or 0
        if total + duration <= constraints.target_total_seconds:
            selected.append(item)
            total += duration

    filled = total >= constraints.target_total_seconds * (1 - TARGET_FILL_TOLERANCE)
    language_status = "not_requested"
    if constraints.language is not None:
        unverified = any(item.language is None for item in selected)
        language_status = "unverified" if unverified else "satisfied"
        if unverified:
            warnings.append("language_unverified_for_some_items")
    if not selected:
        warnings.append("no_feasible_candidates")
    elif not filled:
        warnings.append("total_duration_below_target")

    return PlaylistPlan(
        constraints=constraints,
        items=tuple(selected),
        total_duration_seconds=total,
        constraint_status={
            "total_duration": "satisfied" if filled else "unmet",
            "max_video_duration": "satisfied",
            "language": language_status,
        },
        skipped=skipped,
        warnings=tuple(warnings),
        estimated_quota_units=quota_policy.estimate(
            (ProviderOperation.PLAYLIST_CREATE,)
            + (ProviderOperation.PLAYLIST_ITEM_INSERT,) * len(selected)
        ),
    )
