# YouTube Video Intelligence MCP Server

[![CI](https://github.com/aristoSE1/find/actions/workflows/ci.yml/badge.svg)](https://github.com/aristoSE1/find/actions/workflows/ci.yml)
![Python 3.11–3.13](https://img.shields.io/badge/Python-3.11%E2%80%933.13-blue)
![Transport stdio](https://img.shields.io/badge/MCP-stdio-555555)

A local Python MCP server for explained YouTube discovery, personalized recommendations, engagement analysis and confirmation-gated playlist creation. Ranking and safety rules run in this repository; an MCP-compatible AI host supplies conversation and tool selection.

**Try it:** run the offline demo below. It needs no Google account, API key or LLM. For a conversational demonstration, connect the same server to an MCP host.

## Features

| Tool | What it does |
| --- | --- |
| `find_similar_videos` | Resolves a video ID or URL, discovers bounded candidates, applies filters and ranks public metadata locally. |
| `find_similar_channels` | Resolves an ID, handle or URL and compares channel profiles and bounded upload samples. |
| `recommend_videos` | Uses authorized liked-video, subscription and playlist signals, with explanations and partial-data disclosure. |
| `analyze_engagement` | Reports channel/category distributions, durations, trends and period comparisons over available metadata. |
| `plan_playlist` | Selects an ordered playlist from a topic or source video and saves an expiring proposal. |
| `create_playlist` | Creates the exact owner-bound proposal only after current, matching, single-use confirmation. |

The server also exposes `youtube://quota/status` and `youtube://proposals/{id}`. It uses official Google endpoints, local TF-IDF/cosine scoring, SQLite and the operating system credential store. It does not scrape YouTube or claim access to watch history, video understanding or transcripts.

## Quick start

Install [uv](https://docs.astral.sh/uv/getting-started/installation/) 0.13.4 and use Python 3.11–3.13.

```powershell
git clone https://github.com/aristoSE1/find.git
cd find
uv sync --locked --python 3.11
uv run --locked --no-sync python scripts/mcp_harness.py
```

The harness calls all six tools over MCP stdio using synthetic data. It verifies a fake playlist creation and refuses replay. `read_only_success: true` and `replay_error: "proposal_consumed"` are expected. The intentional replay-error line is not a failed harness when the command exits successfully. No real account is changed.

### Activity console

```powershell
uv run --locked --no-sync python scripts/activity_demo.py --open-console
```

On Windows this opens a separate plain console showing actual request, cache, quota, provider-attempt, result and proposal events from an offline rehearsal. You can also double-click `demo.cmd` after installing uv. On other systems use the [viewer command](docs/architecture/activity-console.md) in a second terminal.

For an existing MCP session add `--activity-log PATH` to the server arguments. The feed is optional and local; credentials, raw requests, private-library records and provider text are excluded. Provider lines describe attempts, not successful HTTP responses. The [console guide](docs/architecture/activity-console.md) explains its scope and limits.

Personalized requests default to liked videos only when `max_playlists` is omitted. Supplying `max_playlists=0` also reads subscriptions and the own-playlist listing; a positive value (up to 10) permits bounded playlist-item pages. Results disclose capped or incomplete sources.

## Connect an AI host

The server uses local stdio. The host launches the Python process and exchanges structured tool calls; the server owns validation, scoring, provider access and write safeguards.

```text
User → MCP host → Python server → official YouTube and Google endpoints
                         ├── local ranking and analysis
                         ├── SQLite cache, quota and proposals
                         └── native credential store
```

A generic offline host configuration is:

```json
{
  "mcpServers": {
    "youtube-intelligence": {
      "command": "uv",
      "args": [
        "--directory", "C:/path/to/find",
        "run", "--locked", "--no-sync", "youtube-intelligence-mcp",
        "--daily-budget", "1000",
        "--activity-log", "C:/path/to/find/tmp/activity.jsonl"
      ]
    }
  }
}
```

Replace the installation path. Host configuration formats vary; see the [demonstration guide](docs/demo.md). Starting a server directly and typing into its terminal does not invoke a tool.

## Desktop Google authorization

Public live reads require YouTube Data API v3 enabled and an API key. Personalized reads and writes additionally require a **Desktop app OAuth client**, an allowed test account and explicit consent. Keep the downloaded client JSON outside the repository. See [Google Cloud setup](docs/google-cloud-setup.md).

Stop the MCP server before authorization commands. A single native-account lock prevents competing credential writers. The following uses an example local path, not an included credential:

```powershell
uv run --locked --no-sync youtube-intelligence-auth authorize --client-file "C:\private\desktop-client.json" --capability read
uv run --locked --no-sync youtube-intelligence-auth status --client-file "C:\private\desktop-client.json"
```

Consent opens in Brave. Request `--capability write` only when playlist creation is needed. Write capability covers reads; read-only capability never grants writes. Tokens stay in the native secure store with no plaintext fallback. A restored or changed account has a new local owner, so generate a fresh proposal afterward.

Enter the public API key privately in the process environment inherited by the host. Do not put its value in committed configuration, command history or screenshots. A private PowerShell session can use:

```powershell
$keyPrompt = Read-Host 'YouTube API key' -AsSecureString
$env:YOUTUBE_API_KEY = [System.Net.NetworkCredential]::new('', $keyPrompt).Password
Remove-Variable keyPrompt
```

Then configure the host to launch:

```text
youtube-intelligence-mcp --live-channels --oauth-client-file C:\private\desktop-client.json --read-budget 1000 --daily-budget 1000 --write-budget 500 --activity-log C:\private\mcp-activity.jsonl
```

Agree budgets before a live run and preserve the durable ledger. These are conservative **local units**, not Google's remaining quota or permanent API prices. Hydrated public-video discovery reserves three attempts for source metadata, search and one metadata batch; at the example costs this is 306 units. An API key does not authorize private data. Sign-in is not confirmation to create a playlist.

Use the authorization CLI's `clear` action to remove local authorization or `revoke` to revoke the Google grant and then clear local state. Both require the same client-file option and a stopped server. Remove an entered process key afterward with `Remove-Item Env:YOUTUBE_API_KEY`.

## Validation

```powershell
uv sync --locked --python 3.11
uv run --locked --no-sync python scripts/quality.py
```

The bounded gate runs repository validation, Ruff, pytest, package build and the offline stdio harness. CI runs on Python 3.11, 3.12 and 3.13 plus secret scanning, with no Google calls. The activity-console baseline passed **625 tests** locally and exact-commit CI; verification details are recorded in the [verification records](docs/project-guide.md#verification).

## Documentation

- [Project guide](docs/project-guide.md) — architecture, evidence and limitations.
- [Project report](docs/project-report.md) and [PDF report](output/pdf/YouTube_Video_Intelligence_Project_Report.pdf).
- [Demonstration guide](docs/demo.md) and [MCP tool/resource reference](docs/architecture/mcp-tool-resource-contract.md).
- [Architecture decisions](docs/adr/README.md), [requirements traceability](docs/traceability.md) and [development plan](docs/development-plan.md).
- [Knowledge base](brain/index.md), [skill evaluations](docs/skill-evaluations.md), [development environment](docs/development-environment.md) and [performance reference](docs/performance/offline-reference.md).

## Privacy and operating limits

Authorized metadata stays local by default, apart from the selected MCP host and necessary official Google requests. External titles and descriptions are untrusted data. Public display URLs are built from validated IDs. SQLite contains application state; OAuth material belongs in the native vault.

Live state defaults to `%LOCALAPPDATA%\youtube-video-intelligence\state.sqlite3` on Windows and `$XDG_DATA_HOME/youtube-video-intelligence/state.sqlite3` (default `~/.local/share`) on Unix. `--database-path` overrides it. Offline mode uses memory unless a path is supplied. Clearing quota history destroys local usage evidence and must not be used to bypass refusals.

The recorded live write verifies a **single-item private playlist**, not live multi-item ordering or forced partial failure. Natural-expiry automatic refresh, real-network p95 and native macOS verification remain outside the recorded evidence. Optional topic fallback for an empty personalized profile is not implemented. See [verification details](docs/project-guide.md#verification).

## Team and license

Atharva, Vansh and Dev. Package version: **0.1.0**. License: **LicenseRef-Proprietary**; no open-source license grant is implied.

## Course submissions

- [Project Submission 2 · Design](docs/design.md)
- [Project Submission 3 · Testing](docs/testing.md)
