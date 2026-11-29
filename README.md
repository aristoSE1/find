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

Stage 1 establishes requirements, project knowledge, repository structure, engineering rules, traceability, and continuous integration. Product features begin in later stages.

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
- `src/youtube_intelligence_mcp/` defines the future package boundaries.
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
