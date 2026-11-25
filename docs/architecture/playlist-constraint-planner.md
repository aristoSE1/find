# Offline playlist constraint planner

Issue #25 covers FR-5.1 through FR-5.3 and NFR-PERF-3. The planner is a pure application function, `plan_playlist` in `application/playlist_planning.py`. It turns validated user constraints and a supplied candidate list into a deterministic, ordered playlist plan. It makes no provider, persistence, OAuth or transport calls. Immutable proposal storage, confirmation and writes stay with the existing workflow in [ADR-0002](../adr/0002-playlist-confirmation-and-recovery.md).

## Constraints

`PlaylistConstraints.from_values` accepts these fields:

| Field | Rule |
| --- | --- |
| `topic` | Required trimmed text, up to 200 characters |
| `target_total_minutes` | Required integer, 1 to 1440 |
| `max_video_minutes` | Required integer, 1 to 720, and no more than the target |
| `language` | Optional RFC 5646 langtag syntax up to 64 characters after trimming, stored in lower case |
| `title` | Optional, up to 150 characters; defaults to the topic, trimmed to 150 characters |
| `privacy` | `private` (default), `unlisted` or `public` |
| `include_video_ids` | Up to 50 unique canonical 11-character IDs |
| `exclude_video_ids` | Up to 200 unique canonical 11-character IDs; must not overlap includes |

Invalid or contradictory values raise `validation_error` with the failing `field`, before any candidate or provider activity (FR-5.2). The invariants are enforced in `__post_init__`, so a value built directly or through `dataclasses.replace` is checked the same way. Video IDs use the `VIDEO_ID_LENGTH` rule shared with `domain/video_references.py`. Each construction path stores trimmed IDs before checking overlap.

Language tags may use a private-use suffix such as `en-x-private`. Standalone private-use tags such as `x-private` and grandfathered tags outside the supported langtag syntax produce a validation error for user constraints. The planner checks syntax without consulting the language subtag registry.

## Candidates and durations

`PlaylistCandidate` is planner-owned: canonical video ID, duration in seconds, an upstream relevance score and an optional language. It deliberately avoids changing the shared `VideoMetadata` type.

Malformed candidate objects are programming errors and raise `ValueError`. That covers a wrong type, a non-canonical ID, a negative or boolean duration, a non-finite relevance, or a non-text language. Candidate metadata is untrusted provider data, so a language string that is not a supported language tag is treated as missing evidence, never as a match.

`domain/durations.py` converts YouTube ISO 8601 durations such as `PT4M13S` into seconds, using whole days, hours, minutes and seconds. It accepts ASCII digits only and inputs up to 32 characters. Weeks, months, years, fractions, non-ASCII digits, oversized and malformed values all return `validation_error` with the caller's field.

## Selection

1. Duplicate IDs are merged without regard to input order. Duration and language describe the video, so records that disagree make that fact unknown. Relevance comes from a ranker, so the highest score is kept.
2. Included videos come first in their requested order. An include that is missing, too long, of unknown length or in the wrong language, or includes that exceed the target, fail on `include_video_ids`.
3. Remaining candidates are skipped and counted as `excluded`, `unknown_duration`, `over_max_video_duration` or `language_mismatch`. A zero duration (YouTube's `P0D` for live or upcoming broadcasts) counts as unknown.
4. Eligible candidates are ordered by relevance (descending), then duration (ascending), then ID. Each is added if it still fits within the target. Selection stops once 50 items are chosen.

The full result, including status, warnings and quota, never depends on input order.

## Result

The plan returns ordered items, per-item and total duration, skip counts, warnings and the estimated write quota. That estimate is one `playlist_create` plus one `playlist_item_insert` per item, using the configured `QuotaPolicy` costs.

| Constraint | Status rule |
| --- | --- |
| `total_duration` | `satisfied` at 90% or more of the target, otherwise `unmet` |
| `max_video_duration` | Always `satisfied`, because longer videos are filtered |
| `language` | `not_requested`, `satisfied`, or `unverified` when any selected item has no usable language evidence |

Language matching compares primary subtags, so `en-GB` satisfies `en`. Current `VideoMetadata` has no language field, so an `unverified` status with the `language_unverified_for_some_items` warning is expected until one is added. The planner never reports an unverified language as satisfied.

An infeasible request returns an empty plan with `no_feasible_candidates` rather than an error. The later MCP integration decides how to present it.

## Open team decisions

- The 90% fill tolerance is kept pending team agreement. For a 600-second target, 539 seconds is `unmet` and 540 is `satisfied`.
- When zero items qualify, `language` still reports `satisfied` if every candidate was rejected for a language mismatch, and the quota estimate still includes one playlist creation. The team should decide how to express both for an empty plan.
- If the application layer must not import provider modules, the write-cost estimate can move behind an injected estimator.

## MCP integration

[Issue #27](https://github.com/aristoSE1/find/issues/27) connects this planner to the `plan_playlist` tool, candidate discovery and the configured write budget; see [the MCP tool contract](mcp-tool-resource-contract.md#playlist-planning-issue-27). An empty plan is returned to the client as a successful result without a stored proposal. The selection order is an initial choice for review, grounded in [[YouTube playlist writes]] and [[YouTube quota planning]].
