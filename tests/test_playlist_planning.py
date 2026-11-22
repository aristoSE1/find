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
    {ProviderOperation.PLAYLIST_CREATE: 50, ProviderOperation.PLAYLIST_ITEM_INSERT: 50}
)


def constraints(**overrides: object) -> PlaylistConstraints:
    values: dict[str, object] = {
        "topic": "linear algebra",
        "target_total_minutes": 30,
        "max_video_minutes": 12,
    }
    values.update(overrides)
    return PlaylistConstraints.from_values(**values)


def candidate(video_id: str, minutes: float | None, relevance: float = 0.5, **extra: object):
    seconds = None if minutes is None else int(minutes * 60)
    return PlaylistCandidate(video_id, seconds, relevance, **extra)


def failed_field(**overrides: object) -> str:
    with pytest.raises(DomainError) as error:
        constraints(**overrides)
    assert error.value.code is ErrorCode.VALIDATION_ERROR
    return error.value.as_dict()["details"]["field"]


def test_constraints_normalise_and_default_to_private() -> None:
    result = constraints(topic="  linear algebra ", language="EN")
    assert result.topic == "linear algebra"
    assert result.language == "en"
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
    assert failed_field(include_video_ids=["a"], exclude_video_ids=["a"]) == "exclude_video_ids"
    assert failed_field(include_video_ids=["a", "a"]) == "include_video_ids"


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
    assert [item.video_id for item in plan.items] == ["c", "a", "b"]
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


def test_long_unknown_excluded_and_duplicate_candidates_are_skipped_with_warnings() -> None:
    plan = plan_playlist(
        constraints(exclude_video_ids=["gone"]),
        [
            candidate("long", 13, 1.0),
            candidate("unknown", None, 1.0),
            candidate("gone", 5, 1.0),
            candidate("ok", 5, 0.2),
            candidate("ok", 5, 0.9),
        ],
        quota_policy=POLICY,
    )
    assert [(item.video_id, item.relevance) for item in plan.items] == [("ok", 0.9)]
    assert plan.skipped == {"over_max_video_duration": 1, "unknown_duration": 1, "excluded": 1}
    assert plan.constraint_status["max_video_duration"] == "satisfied"
    assert plan.constraint_status["total_duration"] == "unmet"
    assert "total_duration_below_target" in plan.warnings


def test_includes_come_first_in_requested_order() -> None:
    plan = plan_playlist(
        constraints(include_video_ids=["z", "y"]),
        [candidate("x", 10, 1.0), candidate("y", 5, 0.0), candidate("z", 5, 0.0)],
        quota_policy=POLICY,
    )
    assert [item.video_id for item in plan.items] == ["z", "y", "x"]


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
    with pytest.raises(DomainError) as error:
        plan_playlist(constraints(include_video_ids=include), pool, quota_policy=POLICY)
    assert error.value.code is ErrorCode.VALIDATION_ERROR
    assert error.value.as_dict()["details"]["field"] == "include_video_ids"


def test_language_mismatch_is_skipped_and_unknown_language_is_unverified() -> None:
    plan = plan_playlist(
        constraints(language="en"),
        [
            candidate("fr", 5, 1.0, language="fr"),
            candidate("en", 5, 0.8, language="en-GB"),
            candidate("unknown", 5, 0.5),
        ],
        quota_policy=POLICY,
    )
    assert [item.video_id for item in plan.items] == ["en", "unknown"]
    assert plan.skipped == {"language_mismatch": 1}
    assert plan.constraint_status["language"] == "unverified"
    assert "language_unverified_for_some_items" in plan.warnings


def test_quota_estimate_uses_configured_write_costs() -> None:
    plan = plan_playlist(
        constraints(), [candidate("a", 10), candidate("b", 10)], quota_policy=POLICY
    )
    assert plan.estimated_quota_units == 50 + 2 * 50


def test_no_feasible_candidate_returns_an_empty_unmet_plan() -> None:
    plan = plan_playlist(constraints(), [candidate("long", 20)], quota_policy=POLICY)
    assert plan.items == ()
    assert plan.total_duration_seconds == 0
    assert plan.constraint_status["total_duration"] == "unmet"
    assert "no_feasible_candidates" in plan.warnings


def test_malformed_candidates_are_rejected() -> None:
    with pytest.raises(ValueError):
        plan_playlist(constraints(), [None], quota_policy=POLICY)
    with pytest.raises(ValueError):
        plan_playlist(constraints(), [candidate("", 5)], quota_policy=POLICY)
    with pytest.raises(ValueError):
        plan_playlist(constraints(), [PlaylistCandidate("a", -1, 0.5)], quota_policy=POLICY)


def test_plans_500_candidates_within_one_second() -> None:
    pool = [
        candidate(f"v{index:04d}", 1 + index % 12, (index * 7919 % 1000) / 1000)
        for index in range(500)
    ]
    started = time.perf_counter()
    plan = plan_playlist(constraints(target_total_minutes=600), pool, quota_policy=POLICY)
    assert time.perf_counter() - started < 1.0
    assert plan.items


def test_zero_length_live_or_upcoming_videos_count_as_unknown_duration() -> None:
    plan = plan_playlist(
        constraints(), [candidate("live", 0, 1.0), candidate("ok", 5, 0.1)], quota_policy=POLICY
    )
    assert [item.video_id for item in plan.items] == ["ok"]
    assert plan.skipped == {"unknown_duration": 1}
