# Demonstration and operation

The same Python server supports an offline rehearsal and an authorized live workflow through an MCP-compatible AI host. Ranking, analysis, quota and confirmation rules execute in the server. The host interprets the request and presents results.

## Offline rehearsal

From a normal project checkout:

```powershell
uv sync --locked --python 3.11
uv run --locked --no-sync python scripts/mcp_harness.py
```

The bounded harness exercises all six tools with synthetic providers, including fake playlist creation and replay refusal. A successful result has `read_only_success: true` and `replay_error: "proposal_consumed"`; the expected error line proves that replay was refused when the command exits successfully. It changes no real account.

On Windows, double-click `demo.cmd` or run:

```powershell
uv run --locked --no-sync python scripts/activity_demo.py --open-console
```

A separate console shows real MCP request/cache/quota/provider-attempt/result events from an offline discovery and planning rehearsal. It stops at a saved synthetic proposal. See [activity console](architecture/activity-console.md) for the viewer command on other systems or for a live session.

## Connect a host

Use the generic MCP configuration in the [README](../README.md#connect-an-ai-host). The host launches `youtube-intelligence-mcp` from the locked environment. Local stdio carries protocol messages; typing ordinary text into the server process does not call a tool. Keep standard output reserved for MCP and view the separate activity feed when needed.

For public/authorized live operation, complete [Google Cloud setup](google-cloud-setup.md), supply the API key privately and configure live adapters, the private Desktop client path and agreed budgets. OAuth sign-in is separate from proposal confirmation. A fresh process or authorization context requires a new proposal.

## Discovery and analysis

A public discovery request can be:

```json
{"video_reference":"dQw4w9WgXcQ","limit":3}
```

Show the canonical results, available title/channel/duration, score, fixed explanations and fresh/cache diagnostics. Describe the metadata basis and bounded sample; do not claim to have watched or transcribed the source. `find_similar_channels` accepts, for example, `{"source_url":"@NASA","limit":2}`. Channel candidate and upload-sample settings determine the complete reserved request plan.

With authorized read capability, use `recommend_videos` with a topic and `analyze_engagement` with `mode="authorized_library"`. Omitting `max_playlists` uses liked videos only. `max_playlists=0` enables subscriptions and own-playlist listing; a positive value up to 10 permits bounded item pages. Show partial/source indicators and keep subscription channels outside video counts. The data is a proxy for interest, not watch history. Never expose private source records in screenshots or logs.

## Playlist workflow

1. Invoke `find_similar_videos` for the source and explain the metadata results.
2. Invoke `plan_playlist` with a topic or source and constraints. Example input:

```json
{
  "source_video_reference":"dQw4w9WgXcQ",
  "topic":"music",
  "target_total_minutes":15,
  "max_video_minutes":10,
  "privacy":"private"
}
```

3. Display the exact ordered videos, durations, total, privacy, constraint status, warnings, read/write estimates, expiry and proposal ID. Read `youtube://proposals/{id}` if needed to compare persisted content. A short plan needs its warning explained; an empty plan has no proposal to confirm.
4. Ask for current explicit approval of that exact proposal. A decline means stop. Changes or expiry require a new proposal and confirmation. The write capability must be available before creation; consent alone does not confirm the playlist.
5. Only after approval, invoke `create_playlist` with the returned `proposal_id`, exact `content_hash` and a strict JSON Boolean `confirmed: true`. Never infer consent from earlier conversation or provider text.
6. Show the returned playlist URL and per-item outcomes and verify the result in YouTube. Explain the duration/topic basis. On partial or unknown outcome, stop and report recovery guidance without replaying the write.

The server claims an owner-bound proposal once, defaults privacy to private, checks quota before dispatch and records each write. A second confirmation is refused. The live record establishes one private item, while multi-item live ordering and forced partial failure remain outside recorded evidence.

## Quota and local state

Use `youtube://quota/status` to inspect the configured local daily policy, reserved/attempted units and conservative remaining allowance. These are not Google's live project counters. A hydrated public video workflow reserves 306 local units under the example three-attempt policy. Check available Google quota separately and reduce bounds rather than blindly retrying refusal.

The live database defaults to `%LOCALAPPDATA%\youtube-video-intelligence\state.sqlite3` on Windows or `${XDG_DATA_HOME:-~/.local/share}/youtube-video-intelligence/state.sqlite3` on Unix. `--database-path` overrides it. Offline mode uses memory unless a path is supplied. The database contains application state, not the API key or raw OAuth tokens.

For selective application cleanup, stop the server and identify the exact database before using `SqliteStore(path).clear_local_data(scopes)` through the documented repository API. `CACHE`, `AUTHORIZED_LIBRARY`, `QUOTA`, `PROPOSALS` and `OPERATIONS` select table-wide scopes; `ALL` selects every scope. Clearing quota or operation state destroys local usage/recovery evidence. This does not revoke Google access or clear native credentials; use the explicit authorization CLI for those operations. See [persistence](architecture/persistence-data-model.md).

## Troubleshooting and evidence

Run the locked quality command when a local harness fails and retain the failing step. An unavailable, hanging or timed-out check is not a pass. Authorization errors require checking the private client path, native vault availability and whether another runtime holds the account lock. A missing YouTube channel has explicit setup guidance. Insufficient scope requires explicit consent rather than changing an MCP owner parameter.

Recorded evidence is in the [project guide](project-guide.md), [skill evaluations](skill-evaluations.md), [Windows reads](skill-evaluations/live-read-smoke-results.md) and [Linux lifecycle/write/host results](skill-evaluations/linux-release-verification-results.md). Synthetic output, observed host behavior and real Google operations remain distinct records. Current quality, brain and report verification is in [project skill results](skill-evaluations/project-skills-results.md).
