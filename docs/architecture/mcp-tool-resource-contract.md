# S2-07 MCP tool and resource contract

Issue #9 completes the local MCP boundary for FR-1.1, FR-2.1, FR-3.1, FR-4.1, FR-5.1, FR-5.4, FR-5.5, FR-6.1, FR-6.5, NFR-SEC-3, NFR-MAINT-1, NFR-TEST-1, NFR-USE-1, SE-2, SE-3, SE-5, SE-6, SE-7, TQ-1 through TQ-5, and SK-4.

## Composition root

`youtube_intelligence_mcp.transport.stdio:main` builds the server through `build_server()` and runs the Python MCP SDK over local stdio. `MCPDependencies` injects the provider, ranker, proposal store, quota policy, clock, owner context, read budget, correlation-ID factory, and playlist-provider factory. The default composition uses synthetic fakes and SQLite `:memory:` state; it makes no Google, OAuth, or network request.

## Registered capabilities

| Capability | Input | Structured result |
| --- | --- | --- |
| `find_similar_videos` | `video_reference` (canonical 11-character ID or supported HTTPS YouTube URL), optional `limit` | ranked synthetic video candidates |
| `find_similar_channels` | `source_url`, optional `limit` | ranked synthetic channel candidates |
| `recommend_videos` | `topic`, optional `limit` | ranked synthetic recommendations |
| `analyze_engagement` | `video_id` | deterministic engagement summary |
| `plan_playlist` | ordered `video_ids`, `title`, `privacy`, optional expiry | immutable proposal ID, hash, expiry, and quota estimate |
| `create_playlist` | `proposal_id`, `content_hash`, `confirmed` | guarded write outcome; explicit matching confirmation is required |

Resources are `youtube://quota/status` and `youtube://proposals/{proposal_id}`. Resource reads are read-only and return JSON-safe views. The proposal resource exposes the persisted hash, owner, expiry, ordered IDs, and state without exposing credentials.

Every successful tool response is `{data, correlation_id}`. Failures use `{error: {code, message, recovery, details}, correlation_id}`. Validation, quota, proposal, confirmation, provider, and unexpected failures map to stable domain codes; provider payloads are never copied into error text.

## Verification

`tests/test_mcp_server.py` uses the SDK in-memory client with deterministic fakes to enumerate capabilities, invoke a read-only tool, and verify validation and confirmation errors. The S3-01 additions cover canonical video IDs and supported HTTPS URL forms, invalid-reference stability, and zero provider calls on validation failure. `scripts/mcp_harness.py` launches the same composition over stdio, performs the equivalent read-only calls, prints JSON evidence, and exits cleanly. S3-03 adds the offline scoring baseline documented in [video-similarity-baseline.md](video-similarity-baseline.md), but does not yet connect it to `find_similar_videos`: that MCP capability still returns synthetic candidates until candidate discovery and ranking integration are separately approved. Normal CMD Python 3.11 evidence passed 100 tests, repository validation, Ruff, the package build, and the stdio harness. Managed-agent sandbox socket limitations can prevent async setup in that environment; this is an environment limitation, not a release blocker. The successful build emitted only the existing setuptools `project.license` deprecation warning.
