> Start here for assessment: [TA review guide](docs/ta-review-guide.md). Main includes PR #50 and #52; live and host evidence is recorded with explicit limits.

# YouTube Video Intelligence MCP Server

For public live reads, configure `YOUTUBE_API_KEY` outside the repository and start the
stdio server with `--live-channels --read-budget 306 --daily-read-budget 306` or greater. This enables public
channel and video reads; the local conservative estimate reserves three attempts each
for source metadata, candidate search, and one bounded metadata batch. This local estimate is not Google's quota
allocation: Google documents a separate search bucket with one unit per search call.
See the [official quota calculator](https://developers.google.com/youtube/data/determine_quota_cost).
Search uses the source video's title as its query and returns public search
snippets, so results are candidates rather than guaranteed related videos. OAuth and
authorised library access require separate setup and are not enabled by this option.

Live mode stores its cache and quota ledger in `youtube-video-intelligence/state.sqlite3`
under `%LOCALAPPDATA%` on Windows or `$XDG_DATA_HOME` (default `~/.local/share`)
on Unix. Use `--database-path PATH` to select another local database. Offline mode
uses temporary in-memory state unless a path is supplied. Clearing the cache removes
cached results; clearing the quota ledger or deleting the database also removes local
quota history, including uncertain reservations, so remaining budget cannot be inferred
from the new database. The state database does not store the API key.

A local-first Model Context Protocol server for explainable YouTube discovery, analysis, recommendations, and guarded playlist creation through the official YouTube Data API v3.

## Project status

The release-candidate branch implements six local stdio tools: video and channel
similarity, authorized recommendations, engagement analysis, playlist planning and
confirmation-gated creation. Default operation is deterministic and offline.
Public live adapters and protected desktop OAuth are implemented. Budgeted Windows/Linux
real-account and Codex-host verification is recorded in the [TA guide](docs/ta-review-guide.md).
Final human ADR ratification, submission audit and deferred checks remain explicit.

## Core constraints

- Use only official YouTube Data API v3 and Google OAuth endpoints.
- Compute similarity locally from metadata using a TF-IDF, cosine-similarity, and weighted-feature baseline.
- Keep provider access behind replaceable interfaces.
- Estimate quota before provider calls.
- Require explicit, proposal-specific confirmation before playlist creation.
- Never commit credentials, tokens, or private account data.

## Repository map

- `output/documents/` contains the approved Stage 1 SRS.
- `brain/` contains the Obsidian-compatible PARA knowledge base.
- `docs/` contains planning, decisions, and traceability records.
- `.agents/skills/` contains reusable project skills.
- `src/youtube_intelligence_mcp/` contains application, domain, provider, credential,
  persistence, scoring and transport modules.
- `tests/` contains offline automated checks.

## Local validation

Use Python 3.11 through 3.13 with uv 0.13.4. Python 3.14 is outside the supported policy.

```powershell
uv sync --locked --python 3.11
uv run --locked --no-sync python scripts/quality.py
```

The locked quality command is offline with respect to YouTube and Google. See [development environment](docs/development-environment.md) for clean bootstrap and troubleshooting evidence rules.

## Team

Atharva, Vansh, and Dev.


For an offline channel discovery example and public API configuration, see [channel similarity](docs/architecture/channel-similarity-baseline.md).

## Desktop Google authorization

Complete the reviewed [Google Cloud handoff](docs/collaboration/vansh-google-cloud-handoff.md)
and save the downloaded **Desktop app** client JSON privately outside Git. The API
key is for public reads; it does not grant private-library or playlist-write access.
No credential contents belong in chat, logs or the brain.

After human review, stop any running server/auth command before authorization: one
OS-account-derived lifetime lock protects the single active credential record.
Consent opens in Brave. These commands do not create a playlist:

```powershell
uv run --locked --no-sync youtube-intelligence-auth authorize --client-file "C:\private\desktop-client.json" --capability read
uv run --locked --no-sync youtube-intelligence-auth status --client-file "C:\private\desktop-client.json"
```

When playlist writing is needed, repeat `authorize` with `--capability write` and
complete that explicit consent. This grants the management capability, which covers
reads too; a readonly grant never permits writes. Account change, reauthorization
and process restoration rotate the local owner, so create a new proposal afterward.
Access-token refresh is lazy, behind workflow preflight; invalid grants require
reauthorization. Tokens remain in the native OS credential store with no plaintext
fallback. Desktop client endpoints are fixed in code, not taken from its JSON.

With `YOUTUBE_API_KEY` entered locally and a separately agreed fixed demo budget,
start the real MCP composition:

```powershell
uv run --locked --no-sync youtube-intelligence-mcp --live-channels --oauth-client-file "C:\private\desktop-client.json" --read-budget 1000 --daily-budget 1000 --write-budget 150
```

These values are a local example policy, not Google's allocation. The daily budget
covers coordinated authorized/public reads and confirmed writes, including attempts;
the legacy `--daily-read-budget` spelling and `public_reads` resource key remain
compatible. Private-library data is never put in the public cache. A write still
requires an unexpired owner-bound proposal, exact hash and explicit Boolean confirmation;
the CLI sign-in is not confirmation to create a playlist. Unknown write outcomes
remain reserved and are never automatically replayed.

To remove local authorization without revoking the Google grant, use `clear` with
the same `--client-file`. To explicitly revoke the grant and then clear it locally,
use `revoke`; a failed remote revocation preserves the local record for recovery.
Stop the server first. The command outputs only a fixed state label. Reauthorizing
is the recovery path after local clearing. Do not clear quota history to regain budget.

## Live activity console

For a plain separate console showing actual server tool/cache/quota/provider events,
run `uv run --locked --no-sync python scripts/activity_demo.py --open-console`.
This demonstration is offline and makes no real account changes.
See [activity console](docs/architecture/activity-console.md) to attach it to a live MCP host.
