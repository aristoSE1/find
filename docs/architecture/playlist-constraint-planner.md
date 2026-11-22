# Offline playlist constraint planner

Issue #25 covers FR-5.1 through FR-5.3 and NFR-PERF-3. The planner is a pure application function, `plan_playlist` in `application/playlist_planning.py`. It turns validated user constraints and a supplied candidate list into a deterministic, ordered playlist plan. It makes no provider, persistence, OAuth or transport calls. Immutable proposal storage, confirmation and writes stay with the existing workflow in [ADR-0002](../adr/0002-playlist-confirmation-and-recovery.md).

## Constraints

`PlaylistConstraints.from_values` accepts these fields:

| Field | Rule |
| --- | --- |
| `topic` | Required trimmed text, up to 200 characters |
| `target_total_minutes` | Required integer, 1 to 1440 |
| `max_video_minutes` | Required integer, 1 to 720, and no more than the target |
| `language` | Optional BCP 47 tag, stored in lower case |
| `title` | Optional, up to 150 characters; defaults to the topic |
| `privacy` | `private` (default), `unlisted` or `public` |
| `include_video_ids` | Up to 50 unique canonical IDs |
| `exclude_video_ids` | Up to 200 unique canonical IDs; must not overlap includes |

Invalid or contradictory values raise `validation_error` with the failing `field`, before any candidate or provider activity (FR-5.2).

## Candidates and durations

`PlaylistCandidate` is planner-owned: video ID, duration in seconds, an upstream relevance score and an optional language. It deliberately avoids changing the shared `VideoMetadata` type. `domain/durations.py` converts YouTube ISO 8601 durations such as `PT4M13S` into seconds. It rejects weeks, months, years, fractions and malformed values as `validation_error`. Malformed candidate objects are programming errors and raise `ValueError`.

## Selection

1. Duplicate IDs keep the highest relevance, then the shorter duration.
2. Included videos come first in their requested order. An include that is missing, too long, of unknown length or in the wrong language, or includes that exceed the target, fail on `include_video_ids`.
3. Remaining candidates are skipped and counted as `excluded`, `unknown_duration`, `over_max_video_duration` or `language_mismatch`. A zero duration (YouTube's `P0D` for live or upcoming broadcasts) counts as unknown.
4. Eligible candidates are ordered by relevance (descending), then duration (ascending), then ID. Each is added if it still fits within the target. The playlist stops at 50 items.

Ordering never depends on input order.

## Result

The plan returns ordered items, per-item and total duration, skip counts, warnings and the estimated write quota. That estimate is one `playlist_create` plus one `playlist_item_insert` per item, using the configured `QuotaPolicy` costs.

| Constraint | Status rule |
| --- | --- |
| `total_duration` | `satisfied` at 90% or more of the target, otherwise `unmet` |
| `max_video_duration` | Always `satisfied`, because longer videos are filtered |
| `language` | `not_requested`, `satisfied`, or `unverified` when any selected item has no language metadata |

Language matching compares primary subtags, so `en-GB` satisfies `en`. Current `VideoMetadata` has no language field, so an `unverified` status with the `language_unverified_for_some_items` warning is expected until one is added. The planner never reports an unverified language as satisfied.

An infeasible request returns an empty plan with `no_feasible_candidates` rather than an error. The later MCP integration decides how to present it.

## Not yet integrated

The `plan_playlist` MCP tool still accepts an explicit `video_ids` list, with a hard-coded quota budget. Connecting this planner to the tool, candidate discovery and the configured budget follows in the same pull request after the team agrees the interface on Issue #25. The 90% fill tolerance and the selection order are initial choices for review, grounded in [[YouTube playlist writes]] and [[YouTube quota planning]].
