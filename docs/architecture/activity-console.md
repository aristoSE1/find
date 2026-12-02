# Local activity console

Tracking: [Issue #55](https://github.com/aristoSE1/find/issues/55).

Requirements: NFR-OBS-1, NFR-SEC-5, NFR-PRIV-1, SE-6/7, TQ-2/3/6.

## Run a visible offline demonstration

From the project checkout in PowerShell:

```powershell
uv sync --locked --python 3.11
uv run --locked --no-sync python scripts/activity_demo.py --open-console
```

Windows opens a separate plain console showing real MCP requests, a cache miss and hit, quota reservation, provider attempts, result counts and a saved proposal waiting for confirmation. The demonstration uses synthetic providers and creates no real playlist. Close the viewer window or press Ctrl+C when finished. Viewer shutdown does not stop an independently running MCP server.

## Monitor an actual host session

Add `--activity-log C:\private\mcp-activity.jsonl` to the server arguments in your MCP host configuration, preserving its existing reviewed OAuth, budget and provider settings. In another terminal run:

```powershell
uv run --locked --no-sync python -m youtube_intelligence_mcp.transport.activity_console C:\private\mcp-activity.jsonl --follow
```

The viewer can start before the file exists. Omit `--follow` for a snapshot. Choose a distinct log file for each server session; synthetic correlation counters restart with the server. Start with a new file for a clean viva display. No Google operation is performed by the viewer. Standard output of the MCP server remains reserved for the protocol.

## What the lines prove

- REQUEST: a tool handler entered, identified by its name and request correlation.
- CACHE: the coordinator observed hit/miss/expired/bypass.
- QUOTA: a workflow reservation was accepted or refused. These are configured local estimates, not the Google project's actual remaining allocation.
- PROVIDER: an attempt was durably recorded immediately before invoking the provider boundary. It can fail and does not prove a successful HTTP response. Repeated lines reflect retries; the same lines describe fake adapters in offline mode.
- RESULT/ERROR: terminal handler outcome, bounded counts/duration and a fixed domain error code.
- PROPOSAL: planning saved a proposal; it is awaiting confirmation, not permission to write. A successful create has RESULT status=completed; ambiguous failures remain errors.

SDK schema rejections before handler entry are outside this feed. Ranking details and LLM reasoning are not emitted. This is an execution aid, not a signed audit trail or proof of provider authenticity. Show code, tests and real YouTube readback alongside it.

## Data and failure policy

An optional injected domain event port connects transport lifecycle and application quota/cache/attempt events to a local JSONL sink. No raw arguments, URLs, entity/owner/proposal IDs, title/description text, exception text, credentials, tokens or private library records enter the feed. Operation/status/error values are allowlisted; numeric fields are bounded. Nonstandard correlations are hashed. The viewer independently revalidates fields to prevent log text becoming terminal instructions.

The feed is opt-in, one process per file, and stops appending at 5 MB. A fixed stderr warning reports a full/unavailable feed; backend validation, quota and write safeguards continue unchanged. Startup rejects an unwritable explicit path. Runtime monitor failures cannot authorize an operation or change its result. Files remain local until the operator deletes them after stopping the writer. No automatic retention deletion or log upload occurs.

Evidence: `tests/test_activity_console.py` drives the production stdio client/server for fresh/cache/invalid input, proposal display state, decline and confirmed fake creation. It checks zero provider events on quota refusal and no secret/control-text leakage. See [[Security and privacy]] and ADR-0004 for the existing diagnostic boundary.
