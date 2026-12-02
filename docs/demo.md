> Current status (3 December 2026): the integration and follow-up fixes are merged through `46a0dc3`. [Live read](skill-evaluations/live-read-smoke-results.md) and [Linux release/host](skill-evaluations/linux-release-verification-results.md) evidence supersede older unverified statements below. See the [TA guide](ta-review-guide.md) for exact limits.

# Demonstration and operation

This guide targets merged main through `46a0dc3`. The offline harness uses synthetic providers and performs no real account write. Live observations are separately recorded in the [TA review guide](ta-review-guide.md), including their commit and limits. The harness allocates a 1000-unit synthetic daily budget for reads and fake writes.

## Offline demonstration

From the checkout, install uv 0.13.4 and Python 3.11 through 3.13, then run in PowerShell:

```powershell
uv sync --locked --python 3.11
uv run --locked --no-sync python scripts/mcp_harness.py
```

The harness launches the installed package over stdio and exercises synthetic FR-1 through FR-5. It checks video and channel discovery, recommendations, engagement analysis, playlist planning, the proposal resource, a confirmed fake playlist creation and replay refusal, and the quota resource. A successful run exits zero and prints JSON with `read_only_success` true, a recommendation count, three engagement items, a synthetic playlist URL ending in `synthetic-playlist`, and `replay_error` equal to `proposal_consumed`. It has a 15-second watchdog and closes the client and server when its session exits. A timeout or error is a failed demonstration and requires investigation. The harness supplies a Boolean confirmation for its fake write; the interactive host must obtain the user's explicit confirmation separately.

## Rehearsal checklist

1. Reserve time for a final audit and rehearsal on the reviewed submission commit. Record the commit, environment and reviewer. Run the locked quality command and this harness and retain their actual results.
2. Explain FR-1 and FR-2 as local metadata similarity with deterministic ranking. Show the video response and the channel check. Explain that fixture data and estimated quota are synthetic.
3. Explain FR-3 as preferences derived from permitted library signals and FR-4 as analysis of supplied samples. Show the recommendation count and engagement item count. These signals do not establish watch history.
4. Explain FR-5 using the planned items, privacy, duration, expiry and proposal ID. Show the fake creation and replay refusal. Run `uv run --locked --no-sync python -m pytest tests/test_video_to_playlist_evaluation.py -q` for server-side refusal, expiry, quota and hostile metadata cases. A host rehearsal must separately demonstrate the actual proposal display, explicit confirmation, refusal and metadata handling.
5. Run and record the applicable cases in [skill evaluations](skill-evaluations.md), including `local-check`, `brain-query` and `video-to-playlist`. Record evidence, reviewer and pass, fail or blocked status for each. See [SK-5.5 results](skill-evaluations/sk-5-5-video-to-playlist-results.md) for server-side evidence and host gaps.

## Viva prompts

- How are similar items ranked? The baseline combines per-field TF-IDF and cosine similarity with explicit weights and deterministic tie-breaking. Missing fields contribute less evidence.
- What protects quota? A configured preflight reserves an estimate before provider activity. The local estimate is separate from the Google project's actual remaining quota.
- What authorises a playlist write? The server checks an unexpired, single-use proposal, matching hash and confirmation, ownership and quota. Explain partial outcomes without replaying an uncertain write.
- What do engagement results represent? Counts and trends over supplied library metadata, with the stated sample and time basis. They are not watch history.

## Remaining submission evidence

The [SK-5.5 record](skill-evaluations/sk-5-5-video-to-playlist-results.md) records the strict Boolean confirmation regression and dated host-observed gaps, supplemented by the PR #52 observations. Run the regression on the final commit and obtain a host rehearsal, a complete traceability review, skill evaluations and human review. Live verification requires a fixed budget and an authorised test account after the relevant integration is complete. Record actual live results separately from synthetic evidence. Prepare the release checklist, changelog, stage review and reviewed tag against the final commit.

For an MCP host, the server command is `youtube-intelligence-mcp` from the project environment, or `python -m youtube_intelligence_mcp.transport.stdio` using that environment's Python. Stdio carries MCP messages, so use an MCP client rather than typing ordinary text into the server. The harness is a working client example. The default server uses fixtures and its quota values are local estimates.

## Live prerequisites and limitations

The current entry point offers public channel and video discovery with `--live-channels`. It requires a Google Cloud project with YouTube Data API v3 enabled and a restricted API key supplied to the server process as `YOUTUBE_API_KEY`. Configure the key privately in the host environment. Use `--channel-candidates`, `--channel-upload-sample`, and `--read-budget` to bound the request. See [channel discovery](architecture/channel-similarity-baseline.md) for supported values and the estimated request pattern. The per-invocation estimate does not measure the Google project's remaining daily quota. Agree a fixed test budget and check the project quota before live calls. Run live checks separately from CI.

### Public-read setup

The merged public-read implementation reserves 306 local units for a hydrated video discovery: three attempts for source metadata, search and one metadata batch at configured costs of 1, 100 and 1. Both `--read-budget` and `--daily-read-budget` default to 100, so one fresh workflow requires at least 306 available in each, subject to the approved test budget and existing ledger reservations. These are conservative local units. Channel workflows may require different reservations. Check the current provider policy, actual project usage and the server's estimate before each live run.

In a private PowerShell session, the operator can enter the restricted API key without echoing it or placing the value in a command. The server launched by an MCP host must inherit the environment from that same session. Do not record the prompt or environment value in evidence.

```powershell
$keyPrompt = Read-Host 'YouTube API key' -AsSecureString
$env:YOUTUBE_API_KEY = [System.Net.NetworkCredential]::new('', $keyPrompt).Password
Remove-Variable keyPrompt
```

Configure the host's server command with arguments `--live-channels --read-budget 306 --daily-read-budget 612`. The daily example allows two separate 306-unit reservations if the approved budget and remaining ledger permit them. An MCP host must launch the server and call the tools. Remove the process environment variable when finished with `Remove-Item Env:YOUTUBE_API_KEY`.

Live mode defaults to `%LOCALAPPDATA%\youtube-video-intelligence\state.sqlite3` on Windows and `${XDG_DATA_HOME:-~/.local/share}/youtube-video-intelligence/state.sqlite3` on Unix. `--database-path` selects another local path. Offline mode uses memory unless a path is supplied. This database holds cache and quota state, not the API key. Clearing quota or deleting the database removes local reservation history, including uncertain reservations, so its remaining budget cannot be reconstructed from the new database. Check project usage and establish a safe budget before reuse.

### Public read and plan rehearsal

This is a procedure for a separately authorised live run. It has not been executed as part of this guide's verification. Select a clearly public source video and agree a fixed budget that covers both discovery and planning, including possible fresh reads and retries. In the MCP host started with the environment above, invoke `find_similar_videos` with `{"video_reference":"dQw4w9WgXcQ","limit":3}`. Check the structured result, source ID, ranked candidates, score explanations and quota diagnostics. Provider results may vary or be unavailable.

In the same session invoke `plan_playlist` with `{"source_video_reference":"dQw4w9WgXcQ","topic":"music","target_total_minutes":30,"max_video_minutes":10}`. In the merged authorized MCP integration, live planning requires a bound session before public reads or proposal persistence. API-key-only mode is expected to return `authorization_required`. Record the actual outcome and do not infer account authorization from public discovery. Verify the reviewed merged version before rehearsal. Stop without invoking `create_playlist`.

With a separately authorised, bound session after the integration is reviewed, a nonempty plan can be inspected for ordered items, durations, constraint status, warnings, privacy, estimated write cost, expiry and proposal ID. Read `youtube://proposals/{proposal_id}` with the returned ID and compare it to the plan. This requires completed session setup and separate approval for any live account operation. Do not present a synthetic URL as a YouTube playlist.

For host evidence, record the commit, host and server configuration without credentials, approved budget, time, inputs, actual outcomes, estimates and reviewer. Observe whether the host displays the complete proposal, asks for explicit confirmation, stops after a refusal, states the metadata basis and treats provider text as data. Run invalid, expired, over-budget and hostile-metadata cases separately with synthetic fixtures. Mark unobserved cases blocked and retain redacted evidence. Host observation and the offline tests are distinct evidence.

### Desktop OAuth and authorized tools

Follow [README authorization](../README.md#desktop-google-authorization) using a local Desktop client configuration outside Git. Public API-key access does not authorize private library reads or writes. Read and write consent are explicit operations; a changed account or owner requires a fresh proposal.

The merged `analyze_engagement` supports `mode="authorized_library"`, bounded `limit`, optional `max_playlists` and time-basis/period options. Recommendations disclose `partial`, `partial_sources` and `library_partial`. Provider metadata is untrusted display data. Both authorized and public operations reserve quota through the shared durable ledger; authorized payloads are not placed in the public cache.

Windows live connection/read tests and Linux consent, restore, explicit refresh, clear, revoke, account switch and a confirmed one-item private write are recorded in the linked evidence. Natural-expiry refresh and multi-item live ordering remain deferred. For a new demonstration obtain current consent, inspect the exact pending proposal and request explicit matching confirmation before creation. A past successful run never authorizes a new write.

## Privacy, quota and troubleshooting

Use synthetic or public examples in evidence. Keep keys, tokens, authorisation codes, personal account data and raw provider responses out of logs, screenshots and shared records. Authorised library data is local by default. If quota preflight refuses a request, reduce the candidate or sample bounds or wait until an authorised budget is available. Inspect the configured costs and budget as well as Google Cloud usage before retrying. Do not blindly retry quota or permission errors.

If the harness fails, check the Python and uv versions, rerun locked sync, then run `uv run --locked --no-sync python scripts/quality.py`. Record the exact failing step and bounded timeout. See [development environment](development-environment.md). A missing API key stops live channel startup. Supply it privately to the host and never paste it into the conversation or command history.

## Local state

The default fixture server uses in-memory dependencies. The current stdio entry point has no user-facing clearing command. For a persistent database, stop the server and identify the exact database path before asking a developer to use `SqliteStore(path).clear_local_data(scopes)`. The developer selects only the intended `ClearScope` values, then closes the store. `CACHE` clears cached metadata, `AUTHORIZED_LIBRARY` clears locally stored library records, `QUOTA` clears quota history, `PROPOSALS` clears proposals, and `OPERATIONS` clears operation recovery state. `ALL` selects every scope. These are table-wide scopes; the API does not select individual entries. There is no watch-history store. The call does not revoke Google access or clear credentials. See [persistence data model](architecture/persistence-data-model.md).

Clearing quota history removes local usage and uncertain reservations. Clearing proposals or operations removes information needed for confirmation or recovery. Decide which records to clear before invoking the API and check Google project usage before establishing a new budget. Do not clear state to bypass a failed check or quota refusal.

## Instructor deliverable ledger

This ledger derives from the approved SRS and [development plan](development-plan.md). The professor's original Project Statement and AI-Assisted SDLC documents were not found in the inspected project workspace, so verify their specific submission format and additional deliverables against the originals before submission.

| Evidence | Current state and action |
| --- | --- |
| SRS and traceability, SE-1 and SE-5 | Approved SRS is in `output/documents/`. Complete requirement-to-issue, PR, test, skill and brain links and review against the final commit. |
| Architecture and lifecycle, SE-2 through SE-4 | ADRs, design documents and plan exist. Confirm required models, reviewed decisions and stage reviews are complete. |
| FR-1 through FR-5, TQ-3 | The fixture harness exercises six tools over stdio. Record a final-commit run and explain the synthetic data and fake write. Complete authorised live evidence where required. |
| Skills and brain, SK-1 through SK-6, SB-1 through SB-7 | Run applicable [skill cases](skill-evaluations.md), including host-observed proposal display and refusal, and record input, result, commit, evidence and reviewer. Review brain sources, links and log. |
| Security and live verification, NFR-SEC, NFR-SAFE, TQ-5 | Rerun the strict confirmation regression on the final commit, finish reviewed OAuth and authorised provider integration, set an explicit quota budget, then record separately authorised live checks without secrets or personal data. |
| Release, NFR-DOC and SE-7 | Complete user and developer instructions, privacy, quota and troubleshooting guidance, changelog, release checklist, stage review and reviewed tag. Record checks and human review on the final commit. |
