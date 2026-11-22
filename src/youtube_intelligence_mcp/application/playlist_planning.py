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
from youtube_intelligence_mcp.domain.video_references import VIDEO_ID_LENGTH
from youtube_intelligence_mcp.providers.contracts import ProviderOperation
from youtube_intelligence_mcp.providers.quota import QuotaPolicy

MAX_PLAYLIST_ITEMS = 50
MAX_EXCLUDED_ITEMS = 200
MAX_TITLE_LENGTH = 150
MAX_TOPIC_LENGTH = 200
MAX_TARGET_MINUTES = 1440
MAX_VIDEO_MINUTES = 720
TARGET_FILL_TOLERANCE = 0.1
SUPPORTED_PRIVACY = frozenset({"private", "public", "unlisted"})

_VIDEO_ID = re.compile(rf"[A-Za-z0-9_-]{{{VIDEO_ID_LENGTH}}}")
# RFC 5646 (BCP 47) langtag with optional private use; grandfathered tags are not accepted.
_LANGUAGE = re.compile(
    r"(?:[a-z]{2,3}(?:-[a-z]{3}){0,3}|[a-z]{4}|[a-z]{5,8})"
    r"(?:-[a-z]{4})?"
    r"(?:-(?:[a-z]{2}|[0-9]{3}))?"
    r"(?:-(?:[a-z0-9]{5,8}|[0-9][a-z0-9]{3}))*"
    r"(?:-[0-9a-wy-z](?:-[a-z0-9]{2,8})+)*"
    r"(?:-x(?:-[a-z0-9]{1,8})+)?",
    re.IGNORECASE | re.ASCII,
)
_MAX_LANGUAGE_LENGTH = 64


def _constraint_error(field: str, message: str, recovery: str, example: str) -> DomainError:
    return DomainError(
        ErrorCode.VALIDATION_ERROR,
        message,
        recovery,
        {"field": field, "accepted_format": recovery, "example": example},
    )


def is_language_tag(value: object) -> bool:
    """Return whether a value is a well-formed BCP 47 language tag."""

    return (
        isinstance(value, str)
        and len(value) <= _MAX_LANGUAGE_LENGTH
        and _LANGUAGE.fullmatch(value) is not None
    )


def _language(value: object) -> str | None:
    if value is None:
        return None
    if not is_language_tag(value):
        raise _constraint_error(
            "language",
            "language has an invalid value.",
            "Provide language as a BCP 47 tag such as en or en-GB.",
            "en",
        )
    return value.casefold()  # type: ignore[union-attr]


def _video_ids(values: object, *, field: str, maximum: int) -> tuple[str, ...]:
    if not isinstance(values, (list, tuple)) or len(values) > maximum:
        raise _constraint_error(
            field,
            f"{field} has an invalid value.",
            f"Provide at most {maximum} canonical video IDs.",
            '["dQw4w9WgXcQ"]',
        )
    ids = tuple(
        validate_identifier(
            value,
            field=field,
            pattern=_VIDEO_ID,
            accepted_format="canonical 11-character YouTube video IDs",
            example="dQw4w9WgXcQ",
        )
        for value in values
    )
    if len(set(ids)) != len(ids):
        raise _constraint_error(
            field,
            f"{field} contains a repeated video ID.",
            "List each video ID once.",
            '["dQw4w9WgXcQ", "M7lc1UVf-VE"]',
        )
    return ids


def _seconds(value: object, *, field: str, maximum_minutes: int) -> int:
    if (
        isinstance(value, bool)
        or not isinstance(value, int)
        or not 60 <= value <= maximum_minutes * 60
        or value % 60
    ):
        raise _constraint_error(
            field,
            f"{field} has an invalid value.",
            f"Provide {field} as whole minutes from 1 to {maximum_minutes}.",
            "20",
        )
    return value


def _primary_language(tag: str) -> str:
    return tag.casefold().split("-", 1)[0]


@dataclass(frozen=True, slots=True)
class PlaylistConstraints:
    """Validated, normalised user constraints for one playlist proposal.

    Every construction path, including ``dataclasses.replace``, is revalidated.
    """

    topic: str
    target_total_seconds: int
    max_video_seconds: int
    language: str | None
    title: str
    privacy: str
    include_video_ids: tuple[str, ...]
    exclude_video_ids: tuple[str, ...]

    def __post_init__(self) -> None:
        validate_text(self.topic, field="topic", max_length=MAX_TOPIC_LENGTH, example="maths")
        target = _seconds(
            self.target_total_seconds,
            field="target_total_minutes",
            maximum_minutes=MAX_TARGET_MINUTES,
        )
        maximum = _seconds(
            self.max_video_seconds, field="max_video_minutes", maximum_minutes=MAX_VIDEO_MINUTES
        )
        if maximum > target:
            raise _constraint_error(
                "max_video_minutes",
                "max_video_minutes cannot exceed target_total_minutes.",
                "Choose a maximum video length no longer than the target total.",
                "target_total_minutes=120 and max_video_minutes=20",
            )
        if self.language is not None and _language(self.language) != self.language:
            raise _constraint_error(
                "language",
                "language must be a lower-case BCP 47 tag.",
                "Provide language as a BCP 47 tag such as en or en-GB.",
                "en",
            )
        validate_text(
            self.title, field="title", max_length=MAX_TITLE_LENGTH, example="Linear algebra"
        )
        validate_enum(
            self.privacy, field="privacy", allowed_values=SUPPORTED_PRIVACY, example="private"
        )
        for field, maximum_items in (
            ("include_video_ids", MAX_PLAYLIST_ITEMS),
            ("exclude_video_ids", MAX_EXCLUDED_ITEMS),
        ):
            values = getattr(self, field)
            if not isinstance(values, tuple):
                raise _constraint_error(
                    field, f"{field} has an invalid value.", "Provide a list of IDs.", "[]"
                )
            _video_ids(values, field=field, maximum=maximum_items)
        if set(self.include_video_ids) & set(self.exclude_video_ids):
            raise _constraint_error(
                "exclude_video_ids",
                "A video cannot be both included and excluded.",
                "Remove the video from include_video_ids or exclude_video_ids.",
                'include_video_ids=["dQw4w9WgXcQ"] and exclude_video_ids=["M7lc1UVf-VE"]',
            )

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
        """Normalise user input; invalid or contradictory values fail before planning."""

        normalized_topic = validate_text(
            topic, field="topic", max_length=MAX_TOPIC_LENGTH, example="linear algebra"
        )
        target = validate_integer(
            target_total_minutes,
            field="target_total_minutes",
            minimum=1,
            maximum=MAX_TARGET_MINUTES,
            example="120",
        )
        maximum = validate_integer(
            max_video_minutes,
            field="max_video_minutes",
            minimum=1,
            maximum=MAX_VIDEO_MINUTES,
            example="20",
        )
        if title is None:
            # A derived title must still fit YouTube's limit; trim rather than reject.
            normalized_title = normalized_topic[:MAX_TITLE_LENGTH].rstrip()
        else:
            normalized_title = validate_text(
                title, field="title", max_length=MAX_TITLE_LENGTH, example="Linear algebra"
            )
        return cls(
            topic=normalized_topic,
            target_total_seconds=target * 60,
            max_video_seconds=maximum * 60,
            language=_language(language),
            title=normalized_title,
            privacy=validate_enum(
                privacy, field="privacy", allowed_values=SUPPORTED_PRIVACY, example="private"
            ),
            include_video_ids=_video_ids(
                include_video_ids, field="include_video_ids", maximum=MAX_PLAYLIST_ITEMS
            ),
            exclude_video_ids=_video_ids(
                exclude_video_ids, field="exclude_video_ids", maximum=MAX_EXCLUDED_ITEMS
            ),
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


def _checked(item: object) -> PlaylistCandidate:
    """Reject malformed candidate objects and drop malformed language evidence."""

    if not isinstance(item, PlaylistCandidate):
        raise ValueError("candidates must be PlaylistCandidate values")
    if not isinstance(item.video_id, str) or not _VIDEO_ID.fullmatch(item.video_id):
        raise ValueError("candidate video_id must be a canonical 11-character ID")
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
    if item.language is not None and not isinstance(item.language, str):
        raise ValueError("candidate language must be text or None")
    if item.language is not None and not is_language_tag(item.language):
        # Provider metadata is untrusted: a malformed tag is missing evidence, not a match.
        return PlaylistCandidate(item.video_id, duration, item.relevance, None)
    return item


def _merged(candidates: Iterable[object]) -> dict[str, PlaylistCandidate]:
    """Merge duplicate IDs order-independently.

    Duration and language describe the video, so records that disagree make that fact
    unknown. Relevance comes from a ranker, so the highest score is kept.
    """

    grouped: dict[str, list[PlaylistCandidate]] = {}
    for item in candidates:
        checked = _checked(item)
        grouped.setdefault(checked.video_id, []).append(checked)
    merged: dict[str, PlaylistCandidate] = {}
    for video_id, records in grouped.items():
        durations = {record.duration_seconds for record in records}
        languages = {
            None if record.language is None else record.language.casefold() for record in records
        }
        merged[video_id] = PlaylistCandidate(
            video_id,
            durations.pop() if len(durations) == 1 else None,
            max(record.relevance for record in records),
            languages.pop() if len(languages) == 1 else None,
        )
    return merged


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
        '["dQw4w9WgXcQ"]',
    )


def plan_playlist(
    constraints: PlaylistConstraints,
    candidates: Iterable[PlaylistCandidate],
    *,
    quota_policy: QuotaPolicy,
) -> PlaylistPlan:
    """Select an ordered, constraint-satisfying playlist from supplied candidates."""

    if not isinstance(constraints, PlaylistConstraints):
        raise ValueError("constraints must be PlaylistConstraints")
    pool = _merged(candidates)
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
        if len(selected) >= MAX_PLAYLIST_ITEMS:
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
