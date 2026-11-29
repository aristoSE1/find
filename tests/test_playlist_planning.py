import dataclasses
import itertools
import random
import time

import pytest

from youtube_intelligence_mcp.application.playlist_planning import (
    PlaylistCandidate,
    PlaylistConstraints,
    plan_playlist,
)
from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode
from youtube_intelligence_mcp.providers.contracts import ProviderOperation
from youtube_intelligence_mcp.providers.quota import QuotaPolicy

POLICY = QuotaPolicy(
    {ProviderOperation.PLAYLIST_CREATE: 7, ProviderOperation.PLAYLIST_ITEM_INSERT: 3}
)


def vid(name: str) -> str:
    """Return a canonical 11-character video ID derived from a short name."""

    return (name + "-" * 11)[:11]


def constraints(**overrides: object) -> PlaylistConstraints:
    values: dict[str, object] = {
        "topic": "linear algebra",
        "target_total_minutes": 30,
        "max_video_minutes": 12,
    }
    values.update(overrides)
    return PlaylistConstraints.from_values(**values)


def candidate(name: str, minutes: float | None, relevance: float = 0.5, **extra: object):
    seconds = None if minutes is None else int(minutes * 60)
    return PlaylistCandidate(vid(name), seconds, relevance, **extra)


def ids(plan) -> list[str]:
    return [item.video_id for item in plan.items]


def domain_field(action) -> str:
    with pytest.raises(DomainError) as error:
        action()
    assert error.value.code is ErrorCode.VALIDATION_ERROR
    return error.value.as_dict()["details"]["field"]


def failed_field(**overrides: object) -> str:
    return domain_field(lambda: constraints(**overrides))


# Constraints (FR-5.1, FR-5.2)


def test_constraints_normalise_and_default_to_private() -> None:
    result = constraints(topic="  linear algebra ", language="  EN-gb  ")
    assert result.topic == "linear algebra"
    assert result.language == "en-gb"
    assert result.privacy == "private"
    assert result.title == "linear algebra"
    assert result.target_total_seconds == 1800
    assert result.max_video_seconds == 720


def test_invalid_constraints_name_the_failing_field() -> None:
    assert failed_field(topic=" ") == "topic"
    assert failed_field(target_total_minutes=0) == "target_total_minutes"
    assert failed_field(max_video_minutes=True) == "max_video_minutes"
    assert failed_field(language="english!") == "language"
    assert failed_field(privacy="friends") == "privacy"
    assert failed_field(include_video_ids=["bad id"]) == "include_video_ids"


def test_contradictory_constraints_are_rejected_before_planning() -> None:
    assert failed_field(target_total_minutes=10, max_video_minutes=20) == "max_video_minutes"
    overlap = [vid("a")]
    assert failed_field(include_video_ids=overlap, exclude_video_ids=overlap) == (
        "exclude_video_ids"
    )
    assert failed_field(include_video_ids=[vid("a"), vid("a")]) == "include_video_ids"


@pytest.mark.parametrize(("length", "valid"), [(10, False), (11, True), (12, False)])
def test_only_canonical_11_character_video_ids_are_accepted(length: int, valid: bool) -> None:
    video_id = "v" * length
    for field in ("include_video_ids", "exclude_video_ids"):
        if valid:
            assert getattr(constraints(**{field: [video_id]}), field) == (video_id,)
        else:
            assert failed_field(**{field: [video_id]}) == field
    pool = [PlaylistCandidate(video_id, 60, 0.5)]
    if valid:
        assert ids(plan_playlist(constraints(), pool, quota_policy=POLICY)) == [video_id]
    else:
        with pytest.raises(ValueError):
            plan_playlist(constraints(), pool, quota_policy=POLICY)


def test_include_limit_is_exactly_50() -> None:
    fifty = [vid(f"i{n:02d}") for n in range(50)]
    assert (
        len(constraints(target_total_minutes=600, include_video_ids=fifty).include_video_ids) == 50
    )
    assert (
        failed_field(target_total_minutes=600, include_video_ids=[*fifty, vid("extra")])
        == "include_video_ids"
    )


def test_replaced_constraints_are_revalidated() -> None:
    base = constraints(target_total_minutes=600, max_video_minutes=5)
    fifty_one = tuple(vid(f"i{n:02d}") for n in range(51))
    assert (
        domain_field(lambda: dataclasses.replace(base, include_video_ids=fifty_one))
        == "include_video_ids"
    )
    shared = (vid("a"),)
    assert (
        domain_field(
            lambda: dataclasses.replace(base, include_video_ids=shared, exclude_video_ids=shared)
        )
        == "exclude_video_ids"
    )
    assert (
        domain_field(lambda: dataclasses.replace(base, max_video_seconds=36_060))
        == "max_video_minutes"
    )
    assert domain_field(lambda: dataclasses.replace(base, title="t" * 151)) == "title"
    assert domain_field(lambda: dataclasses.replace(base, language="en-12")) == "language"


def test_direct_constraints_honor_padded_exclusion() -> None:
    blocked = candidate("blocked", 5)
    allowed = candidate("allowed", 5)
    request = PlaylistConstraints(
        topic="linear algebra",
        target_total_seconds=1800,
        max_video_seconds=720,
        language=None,
        title="Linear algebra",
        privacy="private",
        include_video_ids=(),
        exclude_video_ids=(f" {blocked.video_id} ",),
    )
    assert request.exclude_video_ids == (blocked.video_id,)
    plan = plan_playlist(request, [blocked, allowed], quota_policy=POLICY)
    assert ids(plan) == [allowed.video_id]
    assert plan.skipped == {"excluded": 1}


@pytest.mark.parametrize("padded_field", ["include_video_ids", "exclude_video_ids"])
def test_replaced_constraints_reject_padded_overlap(padded_field: str) -> None:
    shared = vid("shared")
    values = {"include_video_ids": (shared,), "exclude_video_ids": (shared,)}
    values[padded_field] = (f" {shared} ",)
    with pytest.raises(DomainError) as error:
        dataclasses.replace(constraints(), **values)
    payload = error.value.as_dict()
    assert payload["code"] == "validation_error"
    assert payload["details"]["field"] == "exclude_video_ids"
    assert "Remove" in payload["recovery"]


def test_replaced_constraints_honor_padded_exclusion() -> None:
    blocked = candidate("blocked", 5)
    request = dataclasses.replace(constraints(), exclude_video_ids=(f" {blocked.video_id} ",))
    plan = plan_playlist(request, [blocked], quota_policy=POLICY)
    assert not plan.items
    assert plan.skipped == {"excluded": 1}


@pytest.mark.parametrize(
    ("tag", "valid"),
    [
        ("en", True),
        ("en-US", True),
        ("zh-Hant-TW", True),
        ("es-419", True),
        ("en-US-u-ca-gregory", True),
        ("de-CH-1996", True),
        ("en-x-private", True),
        ("x-private", False),
        ("i-klingon", False),
        ("en-12", False),
        ("en-!!!", False),
        ("e", False),
        ("en--US", False),
    ],
)
def test_requested_language_follows_bcp47_grammar(tag: str, valid: bool) -> None:
    if valid:
        assert constraints(language=tag).language == tag.casefold()
    else:
        assert failed_field(language=tag) == "language"


@pytest.mark.parametrize(("length", "valid"), [(150, True), (151, False)])
def test_explicit_title_limit(length: int, valid: bool) -> None:
    if valid:
        assert len(constraints(title="t" * length).title) == length
    else:
        assert failed_field(title="t" * length) == "title"


@pytest.mark.parametrize("length", [150, 151, 200])
def test_default_title_is_derived_within_the_limit(length: int) -> None:
    title = constraints(topic="t" * length).title
    assert title == "t" * min(length, 150)


# Selection (FR-5.3)


def test_selection_fills_target_by_relevance_then_id() -> None:
    plan = plan_playlist(
        constraints(),
        [
            candidate("c", 10, 0.9),
            candidate("b", 10, 0.7),
            candidate("a", 10, 0.7),
            candidate("d", 10, 0.1),
        ],
        quota_policy=POLICY,
    )
    assert ids(plan) == [vid("c"), vid("a"), vid("b")]
    assert plan.total_duration_seconds == 1800
    assert plan.constraint_status["total_duration"] == "satisfied"


def test_order_and_result_do_not_depend_on_candidate_order() -> None:
    pool = [
        candidate(f"v{index:03d}", 3 + index % 9, (index * 37 % 11) / 10) for index in range(60)
    ]
    shuffled = pool[:]
    random.Random(7).shuffle(shuffled)
    assert plan_playlist(constraints(), pool, quota_policy=POLICY) == plan_playlist(
        constraints(), shuffled, quota_policy=POLICY
    )


def test_conflicting_duplicate_evidence_is_order_independent() -> None:
    english = candidate("dup", 1, 1.0, language="en")
    french = candidate("dup", 1, 1.0, language="fr")
    other = candidate("other", 2, 0.5, language="en")
    for request in (
        constraints(language="en"),
        constraints(language="en", include_video_ids=[vid("dup")]),
    ):
        plans = [
            plan_playlist(request, list(order), quota_policy=POLICY)
            for order in itertools.permutations([english, french, other])
        ]
        plan = plans[0]
        assert all(other_plan == plan for other_plan in plans)
        assert plan.items[0].video_id == vid("dup")
        assert plan.items[0].language is None
        assert plan.constraint_status["language"] == "unverified"


def test_conflicting_duplicate_durations_become_unknown() -> None:
    pool = [candidate("dup", 1, 1.0), candidate("dup", 2, 0.4), candidate("ok", 5, 0.1)]
    for order in itertools.permutations(pool):
        plan = plan_playlist(constraints(), list(order), quota_policy=POLICY)
        assert ids(plan) == [vid("ok")]
        assert plan.skipped == {"unknown_duration": 1}


def test_agreeing_duplicates_keep_their_highest_relevance() -> None:
    plan = plan_playlist(
        constraints(), [candidate("ok", 5, 0.2), candidate("ok", 5, 0.9)], quota_policy=POLICY
    )
    assert [(item.video_id, item.relevance) for item in plan.items] == [(vid("ok"), 0.9)]


def test_long_unknown_and_excluded_candidates_are_skipped_with_warnings() -> None:
    plan = plan_playlist(
        constraints(exclude_video_ids=[vid("gone")]),
        [
            candidate("long", 13, 1.0),
            candidate("unknown", None, 1.0),
            candidate("gone", 5, 1.0),
            candidate("ok", 5, 0.2),
        ],
        quota_policy=POLICY,
    )
    assert ids(plan) == [vid("ok")]
    assert plan.skipped == {"over_max_video_duration": 1, "unknown_duration": 1, "excluded": 1}
    assert plan.constraint_status["max_video_duration"] == "satisfied"
    assert plan.constraint_status["total_duration"] == "unmet"
    assert "total_duration_below_target" in plan.warnings


def test_zero_length_live_or_upcoming_videos_count_as_unknown_duration() -> None:
    plan = plan_playlist(
        constraints(), [candidate("live", 0, 1.0), candidate("ok", 5, 0.1)], quota_policy=POLICY
    )
    assert ids(plan) == [vid("ok")]
    assert plan.skipped == {"unknown_duration": 1}


def test_includes_come_first_in_requested_order() -> None:
    plan = plan_playlist(
        constraints(include_video_ids=[vid("z"), vid("y")]),
        [candidate("x", 10, 1.0), candidate("y", 5, 0.0), candidate("z", 5, 0.0)],
        quota_policy=POLICY,
    )
    assert ids(plan) == [vid("z"), vid("y"), vid("x")]


@pytest.mark.parametrize(
    ("include", "pool"),
    [
        (["missing"], [candidate("x", 5)]),
        (["long"], [candidate("long", 13)]),
        (["unknown"], [candidate("unknown", None)]),
        (["a", "b", "c", "d"], [candidate(name, 9) for name in "abcd"]),
    ],
)
def test_unusable_includes_fail_with_the_include_field(include, pool) -> None:
    request = constraints(include_video_ids=[vid(name) for name in include])
    assert domain_field(lambda: plan_playlist(request, pool, quota_policy=POLICY)) == (
        "include_video_ids"
    )


def test_language_matches_primary_subtag_and_missing_evidence_is_unverified() -> None:
    plan = plan_playlist(
        constraints(language="en"),
        [
            candidate("fr", 5, 1.0, language="fr"),
            candidate("gb", 5, 0.9, language="en-GB"),
            candidate("bad", 5, 0.8, language="en-!!!"),
            candidate("none", 5, 0.5),
        ],
        quota_policy=POLICY,
    )
    assert ids(plan) == [vid("gb"), vid("bad"), vid("none")]
    assert plan.skipped == {"language_mismatch": 1}
    assert plan.constraint_status["language"] == "unverified"
    assert "language_unverified_for_some_items" in plan.warnings


def test_language_is_satisfied_when_every_item_has_matching_evidence() -> None:
    plan = plan_playlist(
        constraints(language="en"), [candidate("us", 5, language="en-US")], quota_policy=POLICY
    )
    assert plan.constraint_status["language"] == "satisfied"


@pytest.mark.parametrize(("seconds", "status"), [(539, "unmet"), (540, "satisfied")])
def test_ninety_percent_fill_boundary(seconds: int, status: str) -> None:
    plan = plan_playlist(
        constraints(target_total_minutes=10, max_video_minutes=10),
        [PlaylistCandidate(vid("only"), seconds, 0.5)],
        quota_policy=POLICY,
    )
    assert plan.constraint_status["total_duration"] == status


def test_quota_estimate_uses_configured_write_costs() -> None:
    plan = plan_playlist(
        constraints(), [candidate("a", 10), candidate("b", 10)], quota_policy=POLICY
    )
    assert plan.estimated_quota_units == 7 + 2 * 3


def test_no_feasible_candidate_returns_an_empty_unmet_plan() -> None:
    plan = plan_playlist(constraints(), [candidate("long", 20)], quota_policy=POLICY)
    assert plan.items == ()
    assert plan.total_duration_seconds == 0
    assert plan.constraint_status["total_duration"] == "unmet"
    assert "no_feasible_candidates" in plan.warnings


@pytest.mark.parametrize(
    "bad",
    [
        None,
        PlaylistCandidate("", 60, 0.5),
        PlaylistCandidate(5, 60, 0.5),  # type: ignore[arg-type]
        PlaylistCandidate(vid("a"), -1, 0.5),
        PlaylistCandidate(vid("a"), True, 0.5),  # type: ignore[arg-type]
        PlaylistCandidate(vid("a"), 60, float("nan")),
        PlaylistCandidate(vid("a"), 60, 0.5, 5),  # type: ignore[arg-type]
    ],
)
def test_malformed_candidates_are_rejected_with_value_error(bad: object) -> None:
    with pytest.raises(ValueError):
        plan_playlist(constraints(), [bad], quota_policy=POLICY)  # type: ignore[list-item]


def test_plans_500_candidates_within_one_second() -> None:
    pool = [candidate(f"v{index:04d}", 1, 0.5) for index in range(499)]
    pool.append(candidate("winner", 1, 1.0))
    started = time.perf_counter()
    plan = plan_playlist(constraints(target_total_minutes=600), pool, quota_policy=POLICY)
    assert time.perf_counter() - started < 1.0
    assert len(plan.items) == 50
    assert plan.items[0].video_id == vid("winner")
    assert "item_limit_reached" in plan.warnings


def test_malformed_candidate_language_is_missing_evidence_not_a_match() -> None:
    plan = plan_playlist(
        constraints(language="en"), [candidate("bad", 5, language="en-!!!")], quota_policy=POLICY
    )
    assert plan.items[0].language is None
    assert plan.constraint_status["language"] == "unverified"
