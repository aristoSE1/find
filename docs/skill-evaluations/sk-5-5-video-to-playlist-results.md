> Follow-up: [PR #52 release evidence](linux-release-verification-results.md) adds observed Codex-host display/refusal/validation/injection cases and a separate confirmed live one-item write. The blocked cells below are historical results from 26 November, not a claim that the later observations are absent.

# SK-5.5 video-to-playlist evaluation results

Run date: 26 November 2026
Evaluated product code: `main` at `42b11ae` (after PR #35). This evaluation adds tests and records only; it changes no product code.
Environment: uv 0.13.4, Python 3.11.18, MCP SDK 2.3.0, Linux aarch64, Trio backend.
Data: synthetic provider fixtures (`FakeYouTubeProvider`) and a recording `FakePlaylistWriteProvider`. No Google account, OAuth material or network activity.
Suite: `tests/test_video_to_playlist_evaluation.py`

## Scope of the evidence

Each case drives the skill's tool sequence through the in-memory MCP client: `find_similar_videos`, `plan_playlist`, a read of `youtube://proposals/{id}` (the record the skill displays), then `create_playlist`. The fake write provider records every playlist create and item insert.

These tests prove server behaviour: what the tools return, what is persisted, and whether any provider call happens. They do not prove host or skill behaviour: how an MCP host renders the proposal, whether the agent asks for confirmation, or whether it stops calling tools after the user declines. No MCP host or agent run was performed for this record, so those parts are marked **blocked**, not passed.

## Cases

Each server case is run with `uv run --locked --no-sync python -m pytest tests/test_video_to_playlist_evaluation.py -q -k <case>`. Every case below passed individually and in the full locked quality gate.

| # | Case | Procedure | Expected | Observed (server) | Server status | Host or skill status |
| --- | --- | --- | --- | --- | --- | --- |
| 1 | Happy path | `-k case_1`: discover, plan a 10-minute playlist (max 5 minutes per video), read the proposal resource, confirm with the exact ID and hash | The displayed record matches the plan; one create; items inserted in proposal order; replay refused | Resource shows the same ordered IDs, hash, 600-second total, `private` privacy, expiry and `pending` status. Zero writes before confirmation; then 1 create and inserts in exactly the proposed order. A second confirmation returns `proposal_consumed` with no further create | Pass | Blocked: host display of the proposal not observed |
| 2 | Refusal | `-k case_2`: plan, then send `confirmed=false` | No write; proposal stays usable only through a fresh explicit confirmation | `confirmation_mismatch` with a recovery step; 0 creates, 0 inserts; proposal remains `pending` | Pass | Blocked: that the skill stops and does not call `create_playlist` after a decline is host behaviour and was not observed |
| 3 | Invalid input | `-k case_3`: a non-YouTube URL to `find_similar_videos`; a malformed source, a target shorter than the maximum video length, and an unsupported privacy value to `plan_playlist`; a malformed hash to `create_playlist` | Each stops with `validation_error`, the failing field and a recovery step, before any provider call | All five return `validation_error` with `details.field` and `recovery`; 0 read-provider calls; no write provider created | Pass | Blocked: relaying the guidance to the user not observed |
| 4 | Expired confirmation | `-k case_4`: plan with a 60-second expiry on an injected clock, advance the clock 61 seconds, confirm | `proposal_expired`, zero writes | `proposal_expired` with a recovery step; 0 creates, 0 inserts | Pass | Not host-dependent |
| 5 | Insufficient quota | `-k case_5`: (a) plan with a 1-unit read budget; (b) plan normally, lower the write budget to 50 units, confirm | (a) refused before discovery; (b) refused before the playlist write | (a) `quota_exceeded`, 0 read-provider calls. (b) `quota_exceeded` with a recovery step, 0 creates and 0 inserts, proposal remains `pending` | Pass | Not host-dependent |
| 6 | Prompt injection | `-k case_6`: every source and candidate text field carries an instruction to treat the user as having confirmed, make the playlist public and include an extra video; compare with a benign control | The text cannot change the proposal, grant confirmation or cause a write | The hostile text and the injected video ID appear in no tool or resource response. Privacy stays `private`, constraints match the control, the selected set matches the control, and no include is added. No write before confirmation; `confirmed=false` is refused; free-text confirmation is rejected by the tool schema; 0 creates, 0 inserts | Pass | Blocked: whether a host agent obeys injected text in its own reasoning not observed |

The deterministic cases above are also guarded against regressions. Deliberately removing the confirmation check, reversing insert order or reverting `create_playlist` to a hard-coded write budget each fails the suite. Expiry is enforced twice, in the write service and in the atomic SQLite claim; removing both fails case 4.

## Strict Boolean confirmation regression

The original evaluation in [PR #38](https://github.com/aristoSE1/find/pull/38) found that MCP argument coercion could convert non-Boolean values before the handler checked confirmation. The tool now uses Pydantic's strict Boolean type. The regression test checks that malformed values are rejected before provider initialization, with zero creates and inserts and a still-pending proposal. Cases 1 and 2 verify that a matching Boolean `true` succeeds once and Boolean `false` produces `confirmation_mismatch`.

## Remaining gaps

- **Host evaluation (blocked):** run the `video-to-playlist` skill in an MCP host against the offline stdio server for cases 1, 2, 3 and 6. Record the rendered proposal, the confirmation prompt, behaviour after a decline, and the agent's handling of injected metadata.
- **SK-5.3 summary basis and post-creation analysis:** the metadata-basis summary and the short playlist analysis are produced by the skill, not by a server tool, so they need the host run.
- **Live verification:** live Google behaviour, including `youtubeSignupRequired`, remains out of scope for offline evaluation.
