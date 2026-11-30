# S2-07 MCP tool and resource contract

Issue #9 completes the local MCP boundary for FR-1.1, FR-2.1, FR-3.1, FR-4.1, FR-5.1, FR-5.4, FR-5.5, FR-6.1, FR-6.5, NFR-SEC-3, NFR-MAINT-1, NFR-TEST-1, NFR-USE-1, SE-2, SE-3, SE-5, SE-6, SE-7, TQ-1 through TQ-5, and SK-4.

## Composition root

`youtube_intelligence_mcp.transport.stdio:main` builds the server through `build_server()` and runs the Python MCP SDK over local stdio. `MCPDependencies` injects the provider, ranker, proposal store, quota policy, clock, owner context, read budget, correlation-ID factory, and playlist-provider factory. The default composition uses synthetic fakes and SQLite `:memory:` state; it makes no Google, OAuth, or network request.

Production OAuth is an explicit `--oauth-client-file` configuration alongside live
public providers. `youtube-intelligence-auth` handles operator-selected consent,
status, local clearing and remote revocation; ordinary server startup never opens
consent. The local-only runtime factory adapts the protected credential boundary to
`AuthorizedReadContext`, and the stdio process closes it on exit. See README for
commands, native-store prerequisites and the live evidence boundary. Private source
metadata is hydrated only through the owner-bound adapter after whole-plan preflight.

`--daily-budget` covers coordinated reads and confirmed writes; the old
`--daily-read-budget` name is an alias. A write first validates its immutable
confirmation without mutation, reserves all one-attempt operations, records each
attempt and never retries. Proven zero-dispatch concurrent losers settle zero cost;
ambiguous dispatched writes retain their reservation. The `public_reads` resource
key remains compatible. Success returns per-video inserted outcomes.

## Registered capabilities

The optional `find_similar_videos` `language` filter accepts a BCP 47 tag and compares
primary language subtags case-insensitively. It uses only the provider's normalized
`default_audio_language` (YouTube `snippet.defaultAudioLanguage`), not
`snippet.defaultLanguage` or localized title/description language. Missing or malformed
audio language is unknown and excluded when filtering. Playlist candidates carry the same
audio-language evidence; absent evidence remains unverified. The public provider projects this
field and the cache identity includes the normalized filter.

| Capability | Input | Structured result |
| --- | --- | --- |
| `find_similar_videos` | `video_reference` (canonical 11-character ID or supported HTTPS YouTube URL), optional `limit`, `min_duration_seconds`, `max_duration_seconds`, `published_on_or_after`, `published_on_or_before`, `language` | bounded, quota-preflighted public candidates ranked by local metadata similarity |
| `find_similar_channels` | `source_url`, optional `limit` | explained channel matches with canonical URLs from bounded profile and public upload reads |
| `recommend_videos` | `topic`, optional `limit`, `exclude_video_ids`, `exclude_channel_ids`, `max_playlists` | ranked recommendations with public display fields, fixed signal labels and partial-source indicators |
| `analyze_engagement` | supplied `samples` or `mode="authorized_library"` with optional `limit`, `max_playlists` and date options | distributions, duration and trend statistics, sample counts, limitations and authorized-source status where applicable; legacy `video_id` is fixture-only |
| `plan_playlist` | `topic`, `target_total_minutes`, `max_video_minutes`, optional `source_video_reference`, `language`, `title`, `privacy` (default `private`), `include_video_ids`, `exclude_video_ids`, `expires_in_seconds` | ordered items with durations, relevance and labels; total duration; constraint status; skips; warnings; read and write quota estimates; and, when at least one item qualifies, an immutable proposal ID, hash and expiry |
| `create_playlist` | `proposal_id`, `content_hash`, `confirmed` (required JSON Boolean) | guarded write outcome; explicit matching confirmation is required |

Resources are `youtube://quota/status` and `youtube://proposals/{proposal_id}`. Resource reads are read-only and return JSON-safe views. The proposal resource exposes the persisted hash, owner, expiry, ordered IDs, and state without exposing credentials.

Every successful tool response is `{data, correlation_id}`. Failures use `{error: {code, message, recovery, details}, correlation_id}`. Validation, quota, proposal, confirmation, provider, and unexpected failures map to stable domain codes; provider payloads are never copied into error text.

Ranked video discovery and recommendation items also expose a canonical YouTube `url`,
bounded public `title` and `channel`, and nullable `duration_seconds`. The
`metadata_untrusted: true` marker identifies provider text as display data, never
instructions. Text is limited to 256 characters; links are generated from validated
video IDs and never copied from provider URLs. Missing optional fields remain null.
No private library records are copied into this display projection. The discovery
cache namespace versions this response shape so older cached results cannot omit it.

The MCP input schema rejects non-Boolean playlist confirmations before invoking the tool handler. Boolean `false` is a refusal. Boolean `true` still requires the matching proposal and content hash, an unexpired pending proposal, and the existing owner and quota checks.

`recommend_videos` validates the topic, limit and optional exclusion lists before any provider activity. It requires the minimum read-only authorization, then preflights the complete authorized-library plus public-candidate workflow, retries included, before either read. Scoring combines content similarity with channel, category, recency and duration-preference signals; weights and missing-metadata rules are in [preference recommendation scoring](preference-recommendation-scoring.md). Exclusions are applied before the result limit. Candidate IDs are canonicalized, deduplicated and ranked by score then ID. Display metadata comes only from public candidates and is marked untrusted. An authorized library with no usable signals returns a successful empty result with `empty_reason: no_usable_library_signals` and makes no public-candidate read. The service does not claim access to watch history. A topic-only public fallback for recommendations is not implemented.

## Provider quota and retries

Public video discovery and authorized recommendations reserve the configured cost of all logical reads and their allowed retries before the first provider call. Channel discovery reserves the worst-case profile, search, and upload-read sequence multiplied by its retry bound. Retryable failures have bounded attempts and permanent failures stop immediately. Estimates report reserved units, which can exceed actual call costs. See the [offline provider audit](offline-provider-audit.md) for the tool-level evidence and cache follow-up.

## Verification

`tests/test_mcp_server.py` uses the SDK in-memory client with deterministic fakes to enumerate capabilities, invoke a read-only tool, and verify validation and confirmation errors. The S3-01 additions cover canonical video IDs and supported HTTPS URL forms, invalid-reference stability, and zero provider calls on validation failure. `scripts/mcp_harness.py` launches the same composition over stdio, performs the equivalent read-only calls, prints JSON evidence, and exits cleanly. S3-03b connects the baseline in [video-similarity-baseline.md](video-similarity-baseline.md): after validation, it preflights the combined source-metadata and bounded candidate-search workflow before either provider request. The response contains canonical IDs, scores, and fixed explanation labels; provider text is not echoed in explanations. The default remains a deterministic fake composition with no Google, OAuth, or network request.

### Similar-video filters

FR-1.5 duration filters accept whole seconds from 0 through 2⁶³−1. Publication filters accept calendar dates in `YYYY-MM-DD` format. Each bound is optional and inclusive, and inverted ranges produce a field-specific validation error with recovery guidance before any provider call. Active filters are combined. A record with missing or invalid metadata for any active filter cannot qualify. Publication timestamps with an offset are interpreted on the UTC calendar. If a video ID occurs more than once, at least one record for that ID must satisfy every active filter.

Filtered calls request the existing configured candidate cap in a single search. The existing ranker scores that bounded pool before eligibility is applied and the final `limit` is enforced. A qualifying result beyond the initial requested result count can therefore appear, with its original score and ordering within that pool. A filtered request may return fewer results than its limit. The same metadata and search operations are quota-preflighted. Unfiltered similarity and playlist discovery still use their previous search bounds.

Language filtering uses the provider's declared audio language as described above.
Live hydration projects `snippet.defaultAudioLanguage`; titles, descriptions and
tags are never used as inferred language evidence. Normalized language participates
in the public discovery cache identity.

### Playlist planning (Issue #27)

`plan_playlist` validates every constraint, the optional source reference and the expiry before any provider call. A source runs bounded similar-video discovery; omitting it runs bounded topic search with optional one-batch live hydration. Both paths map candidates into the same offline planner and use the durable daily ledger plus `read_budget_units`. Topic relevance is local topic-token overlap; provider text cannot change constraints or confirmation. Topic workflows bypass the public cache so no query or authorized data is persisted there. The eventual write is preflighted against `write_budget_units` before the proposal is stored. Planning requires a bound trusted session in live mode; creation still requires write authorization and explicit matching confirmation. Topic service and production MCP regressions passed in the complete 470-test locked quality gate.

The stored proposal records the normalised constraints, ordered IDs and real total duration. Its SHA-256 hash covers constraints, order, total duration and owner, so `create_playlist` keeps its existing confirmation, expiry, owner and single-use checks. When no candidate qualifies, the tool succeeds with an empty `items` list, `no_feasible_candidates`, a write estimate of 0 and `proposal_id`, `content_hash` and `expires_at` set to `null`; nothing is stored, so nothing can be confirmed. Provider titles, descriptions and tags never appear in the plan response. Source-based and topic-only proposals use the same confirmation boundary.

### Engagement analysis (FR-4)

`analyze_engagement` runs the offline engine described in [offline engagement analysis](offline-engagement-analysis.md) over caller-supplied samples. It makes no provider call and consumes no quota. Real authorized library reads and OAuth are separate work.

The authorized MCP integration adds `mode="authorized_library"`, `limit` and `max_playlists` to `analyze_engagement`, and `max_playlists` and partial-source indicators to `recommend_videos`. See authorized mode below. This integration awaits human review and merge; live consent and host evidence remain outstanding.

**Inputs.** `samples` maps up to 10 source labels (letters, digits, `-` or `_`, at most 32 characters) to lists of records, with at most 500 records per source and 2,000 in total. Records may carry `channel_id`, `category_id`, `duration_seconds`, `published_at` and `playlist_added_at`. Malformed rows and fields follow the engine's rules: they are skipped or counted as missing rather than rejected.

| Optional input | Rule |
| --- | --- |
| `time_basis` | `published_at` or `playlist_added_at`; enables `trends` |
| `baseline_period`, `comparison_period` | Supplied together, each `{"start_date", "end_date"}` with ISO dates and the start on or before the end. Both endpoints are inclusive. Requires `time_basis`. |
| `duration_cuts_seconds` | Up to 10 strictly increasing positive whole seconds; the default is `[240, 1200]` |

**Validation.** Requests are checked at the MCP boundary before any record is analysed. Each failure returns `validation_error` with the failing field and a recovery step:
- a bad source label, record list or size bound fails on `samples`
- a malformed or reversed period fails on that period's field
- an unsupported basis fails on `time_basis`
- a period without a basis fails on `time_basis`
- one period without the other fails on the missing period
- bad cutoffs fail on `duration_cuts_seconds`

JSON type mismatches, such as a string where an object is expected, are rejected by the SDK's generated tool schema before the handler runs, as with the other tools.

**Output.** The response contains:
- `sampled_sources`, `item_count` and `skipped_records`
- `channels` and `categories`, as `value`, `count` and `proportion`
- `duration`, with count, total, median and half-open bands
- `watch_history_limitation` and `guidance` (non-null for an empty report)
- `trends`, which is null unless a basis is given. It reports the basis, dated, missing and invalid record counts, monthly counts, and an optional comparison. A zero baseline yields a null `percentage_change` with guidance.

**Authorized mode.** `mode="authorized_library"` retrieves bounded sources after read-only authorization and whole-workflow retry-aware quota preflight. `limit` is 1–50 (default 25). Omit `max_playlists` for liked videos only; an integer 0–10 includes subscriptions and owned-playlist discovery, followed by at most that many distinct playlist-item pages. Subscriptions contribute only `subscription_channel_count`, never video counts or missing video dates. The aggregate response adds `source="authorized_library"`, `sample_limit`, `partial`, `subscription_channel_count` and `estimated_quota_units`. Continuation tokens are never returned. `samples`, `video_id` and `duration_cuts_seconds` cannot be combined with this mode. Date options retain the same meaning; publication dates are never represented as like dates.

**Recommendations.** `recommend_videos` accepts the same optional `max_playlists` source bound. The result includes `partial`, fixed `partial_sources` labels (`authorized_library`, `public_candidates`) and the compatibility Boolean `library_partial`. Live candidates are hydrated in one bounded batch before scoring; the entire source/search/hydration retry plan is reserved before the first read.

**Trusted composition.** `AuthorizedReadContext` groups the credential authorization port, trusted owner and session-bound providers. Its factory resolves local session state without HTTP; provider requests and refresh stay behind application preflight. Owner and credentials are never MCP inputs. A live API-key-only CLI disables synthetic authorized-library, legacy engagement and playlist-write success. A real reviewed OAuth context is required for those workflows. Cached public discovery remains independent of authorization.

Authorized engagement and recommendations reserve their complete retry-aware read plan in the same durable daily ledger as public discovery. Authorized payloads are never cached. The compatible `public_reads` quota-resource key therefore summarizes all coordinated provider reads, including authorized operations. Planning binds a trusted owner before any read and uses restart-safe proposal IDs; public planning does not require a private-library scope. See proposed ADR-0005.

**Compatibility.** The default `mode="samples"` preserves supplied-sample analysis. Legacy `video_id` synthetic summaries remain available only in offline fixture mode. Live callers must supply samples or use authorized retrieval. `video_id` and `samples` are mutually exclusive; with `video_id`, sample-only options fail. `limit` and `max_playlists` belong to authorized mode.

