# S2-07 MCP tool and resource contract

Issue #9 completes the local MCP boundary for FR-1.1, FR-2.1, FR-3.1, FR-4.1, FR-5.1, FR-5.4, FR-5.5, FR-6.1, FR-6.5, NFR-SEC-3, NFR-MAINT-1, NFR-TEST-1, NFR-USE-1, SE-2, SE-3, SE-5, SE-6, SE-7, TQ-1 through TQ-5, and SK-4.

## Composition root

`youtube_intelligence_mcp.transport.stdio:main` builds the server through `build_server()` and runs the Python MCP SDK over local stdio. `MCPDependencies` injects the provider, ranker, proposal store, quota policy, clock, owner context, read budget, correlation-ID factory, and playlist-provider factory. The default composition uses synthetic fakes and SQLite `:memory:` state; it makes no Google, OAuth, or network request.

## Registered capabilities

| Capability | Input | Structured result |
| --- | --- | --- |
| `find_similar_videos` | `video_reference` (canonical 11-character ID or supported HTTPS YouTube URL), optional `limit` | bounded, quota-preflighted public candidates ranked by local metadata similarity |
| `find_similar_channels` | `source_url`, optional `limit` | explained channel matches with canonical URLs from bounded profile and public upload reads |
| `recommend_videos` | `topic`, optional `limit` | bounded, deduplicated recommendations from authorized local-library signals and eligible public candidates; canonical IDs, scores, and fixed labels only |
| `analyze_engagement` | `video_id` | deterministic engagement summary |
| `plan_playlist` | ordered `video_ids`, `title`, `privacy`, optional expiry | immutable proposal ID, hash, expiry, and quota estimate |
| `create_playlist` | `proposal_id`, `content_hash`, `confirmed` | guarded write outcome; explicit matching confirmation is required |

Resources are `youtube://quota/status` and `youtube://proposals/{proposal_id}`. Resource reads are read-only and return JSON-safe views. The proposal resource exposes the persisted hash, owner, expiry, ordered IDs, and state without exposing credentials.

Every successful tool response is `{data, correlation_id}`. Failures use `{error: {code, message, recovery, details}, correlation_id}`. Validation, quota, proposal, confirmation, provider, and unexpected failures map to stable domain codes; provider payloads are never copied into error text.

`recommend_videos` validates the topic and limit, requires the minimum read-only authorization before every authorized-library read, and preflights the complete authorized-library plus public-candidate workflow before either read. It uses the same bounded retry executor as other provider reads. Candidate IDs are canonicalized, deduplicated, ranked by score then ID, and returned with only fixed explanation labels. Empty or malformed authorized history returns an empty result without public-candidate activity. It does not claim access to watch history; channel/category/recency/duration weighting, exclusion filters, and a public-only fallback remain explicitly deferred.

## Verification

`tests/test_mcp_server.py` uses the SDK in-memory client with deterministic fakes to enumerate capabilities, invoke a read-only tool, and verify validation and confirmation errors. The S3-01 additions cover canonical video IDs and supported HTTPS URL forms, invalid-reference stability, and zero provider calls on validation failure. `scripts/mcp_harness.py` launches the same composition over stdio, performs the equivalent read-only calls, prints JSON evidence, and exits cleanly. S3-03b connects the baseline in [video-similarity-baseline.md](video-similarity-baseline.md): after validation, it preflights the combined source-metadata and bounded candidate-search workflow before either provider request. The response contains canonical IDs, scores, and fixed explanation labels; provider text is not echoed in explanations. The default remains a deterministic fake composition with no Google, OAuth, or network request.
