> Current evidence baseline: main `46a0dc3` (PR #50 and #52). See the [TA review guide](ta-review-guide.md) and [Stage 4 review](stage-reviews/stage-4-verification.md). Dated increment sections preserve historical scope; their pending statements are not current completion claims.

# Traceability matrix

[Issue #49](https://github.com/aristoSE1/find/issues/49) tracks the reviewed live
verification corrections for FR-1.2/1.3/1.4, FR-4.1, FR-6.4/6.5, NFR-SEC-1/2,
NFR-USE-1, NFR-TEST-1, TQ-2/3/5 and SE-8. The combined review branch includes
issuer validation, native Windows input-contract correction, narrow channel-setup
recovery, bounded candidate scanning and sanitized live-read evidence.

FR-1/2/3/4, FR-6.1/6.4/6.5 and TQ-3/5: [budgeted live stdio evidence](skill-evaluations/live-read-smoke-results.md)
records public discovery, real authorized empty/populated reads, recommendations
for two topics, account prerequisite recovery and a zero-provider cache repeat.
Write operations, host-observed behavior and the remaining lifecycle cases are
explicitly separate; no private library rows or credential values are retained.

FR-4.1, FR-6.4/6.5, NFR-USE-1 and TQ-2/5: an authorized own-playlist
`GET playlists.list(mine=true)` returning 404 `channelNotFound` now maps to the
safe `youtube_signup_required` recovery instead of misleading permission denial.
The mapping is limited to the own-channel read: explicit channel/playlist filters,
other endpoints and writes do not acquire that classification. Unit and actual
MCP fake-transport regressions verify fixed recovery, redaction and no retries/writes.
See [Google's playlist error reference](https://developers.google.com/youtube/data/reference/rest/v3/playlists/list#errors).

FR-1.2/1.3/1.4, NFR-TEST-1, TQ-2 and SE-8: `tests/test_video_candidate_pool_regression.py`
reproduces the source-first empty result through the MCP client and public video adapter. The
configured bounded candidate pool is independent of the requested output limit, which is applied
after exclusion and ranking. A new cache namespace avoids reusing prior underfilled results while
retaining the payload shape and retry-aware quota accounting.

FR-6.4, NFR-SEC-1/2 and TQ-5: [live desktop connection evidence](skill-evaluations/oauth-live-connection-results.md)
records successful operator consent, official token exchange, signed identity
verification, native protected storage and restoration in two fresh processes
at `7b9b4ac`. Live YouTube reads, refresh/lifecycle and guarded writes remain
separate unverified cases; this does not mark Stage 4 complete.

FR-6.4, NFR-SEC-1/2 and TQ-2/5: the Windows vault adapter now supplies Unicode
text to pywin32 `CredWrite` and decodes native UTF-16LE read results. The strict
Windows mock regression fails against the former pre-encoded bytes input and
retains one-write replacement, failed-update preservation and owner isolation.
A separately run native synthetic probe reproduced the byte-input `TypeError`,
verified text save/read round trips, and removed its temporary test target. No
personal credential value is included in this evidence.

FR-6.4, NFR-SEC-1/2 and TQ-2/5: `credentials/loopback.py` validates the Google
authorization response issuer (`iss=https://accounts.google.com`) before returning
the code/state to the exchange boundary. `tests/test_oauth_loopback.py` reproduces
the formerly rejected valid Google-shaped callback and rejects missing, duplicate,
empty and foreign issuers without consuming a subsequent valid callback. Response
bodies remain generic; callback values never enter logs or evidence. See the
[official Google response parameter reference](https://developers.google.com/identity/openid-connect/reference)
and [RFC 9207](https://www.rfc-editor.org/rfc/rfc9207.html).

Live public video read: FR-1.2, FR-1.3, FR-6.1, FR-6.2, FR-6.5, FR-6.6,
NFR-SEC-1, NFR-TEST-1, SE-6 and TQ-2 are supported by
`providers/video_data.py`, `providers/channel_data.py`, `transport/stdio.py`,
and `tests/test_public_video_provider.py`. Live account setup and verification remain pending.
## Authorized YouTube adapter increment

FR-6.4 / FR-6.5 / FR-5.7: `credentials/contracts.py`, `providers/authorized_youtube.py`, and `tests/test_authorized_youtube.py` map fixed authorized quota, rate-limit, and YouTube-signup failure categories without forwarding provider text; guarded write regressions verify no replay and retain unknown outcomes for rate limits.

FR-6.4, NFR-SEC-1, NFR-SEC-2 and TQ-5: `credentials/youtube_http.py` and `tests/test_youtube_http.py` provide an injectable, fixed-host HTTPS transport with exact method/path allowlisting, bounded payloads and timeout, redirect refusal, header-only bearer injection, and non-retrying, sanitized failure handling. Tests use fake connections only. The transport is not a credential store or a verified owner session, and live integration remains pending.

FR-3.1, FR-4.1ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“FR-4.6, FR-5.5ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“FR-5.7, FR-6.1, NFR-SEC-1, NFR-PRIV-1 and TQ-6: the owner-bound read/write adapter and authorized MCP integration are covered by synthetic HTTP and production-client tests. Strict Boolean confirmation is fixed in main and retained here. Concrete OAuth/session composition and real-account verification remain separate dependencies.

FR-3.1, FR-4.1ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“FR-4.6 and FR-6.1: `providers/authorized_youtube.py` and `tests/test_authorized_sources.py` add single-page subscription, own-playlist and playlist-item operations plus an explicit bounded worst-case request plan. Consumers must preflight all planned requests and retries before the first call. Source orchestration and MCP disclosure remain pending; subscriptions are channel-only and playlist addition dates are never video publication or watch dates.

FR-4.2: `tests/test_authorized_youtube.py` checks that an explicitly reported zero-second video duration remains zero for the engagement engine rather than being treated as unavailable. Playlist-item metadata hydration remains a separate, quota-planned integration concern.

FR-3.3 / FR-4.2ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“FR-4.4 / FR-6.1: `providers/authorized_youtube.py` and `tests/test_authorized_sources.py` define one-request authorized video metadata batches of at most 50 IDs, requested-identity binding, partial missing-ID disclosure and a conservative preflight plan including hydration batches. Orchestration and MCP disclosure remain pending.
## Proposed desktop OAuth review increment

FR-3.1, FR-6.4, NFR-SEC-1, NFR-SEC-2, NFR-PRIV-1 and TQ-5: the draft
`credentials/desktop.py`, `google_identity.py`, `loopback.py`, `secure_store.py`,
`sessions.py`, `runtime.py` and offline tests are review evidence only. ADR-0003
remains proposed. Live use and production composition remain blocked pending review,
including callback hardening, runtime exclusivity and account lifecycle verification.
Follow-up review evidence includes `credentials/active_store.py`, `cli_auth.py`,
`tests/test_active_store.py`, `test_oauth_loopback.py`, and `test_single_writer.py`;
live use remains disabled pending human security review and integration.

This matrix maps the approved SRS to current implementation and evidence. Group rows reflect the integrated release candidate; dated increment sections below retain historical findings. Human review, Google account verification and host-observed skill evaluations remain separate pending evidence.

| Requirement group | Stage | Planned component or evidence | Current repository evidence | Status |
| --- | --- | --- | --- | --- |
| FR-1 | 2ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“3 | Video discovery service and ranker |[[TF-IDF for metadata similarity]], [[YouTube video metadata retrieval]], [[YouTube search and candidate discovery]], `application/video_candidate_discovery.py`, `scoring/video_similarity.py`, `transport/server.py`, `tests/test_video_candidate_discovery.py`, Issue [#9](https://github.com/aristoSE1/find/issues/9), Issue [#11](https://github.com/aristoSE1/find/issues/11), Issue [#17](https://github.com/aristoSE1/find/issues/17), Issue [#19](https://github.com/aristoSE1/find/issues/19), `tests/test_public_video_provider.py`, `tests/test_video_language.py`, PR #44, PR #46| Video discovery, filters, hydration and ranked presentation implemented; offline/public-adapter tests pass; budgeted live evidence recorded in PR #50/#52; final audit pending |
| FR-2 | 2ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“3 | Channel discovery service and ranker |[[YouTube search and candidate discovery]], `transport/server.py`, `tests/test_mcp_server.py`, Issue [#9](https://github.com/aristoSE1/find/issues/9), `application/channel_discovery.py`, `providers/channel_data.py`, `tests/test_channel_discovery.py`, PR #22, PR #44| Channel ID/handle/URL resolution, bounded sampling and ranking implemented; offline and adapter evidence present; live verification recorded in PR #50/#52 with deferred cases listed in the TA guide |
| FR-3 | 2ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“3 | Preference and recommendation service and credential boundary |[[Google OAuth for installed applications]], [ADR-0003](adr/0003-oauth-credential-and-trusted-identity-boundary.md), `application/recommendations.py`, `credentials/contracts.py`, `tests/test_recommendations.py`, Issue [#24](https://github.com/aristoSE1/find/issues/24), PR [#29](https://github.com/aristoSE1/find/pull/29), Issue [#30](https://github.com/aristoSE1/find/issues/30), `application/library_hydration.py`, `credentials/desktop.py`, `tests/test_authorized_mcp.py`, PR #31, PR #40, PR #46| Bounded multi-source recommendations, exclusions, scoring, partial disclosure and protected OAuth composition implemented; live consent and restoration recorded; lifecycle evidence in PR #52 |
| FR-4 | 2ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“3 | Engagement analysis service |[Issue #33](https://github.com/aristoSE1/find/issues/33), [Issue #36](https://github.com/aristoSE1/find/issues/36), `application/engagement.py`, `tests/test_engagement.py`, `tests/test_engagement_trends.py`, [offline engagement contract](architecture/offline-engagement-analysis.md), [[YouTube Video Intelligence MCP]], `application/authorized_engagement.py`, `tests/test_library_hydration.py`, `tests/test_engagement_mcp.py`, PR #46| Supplied-sample and authorized MCP modes, trends/comparisons, source counts and metadata hydration implemented; live verification recorded in PR #50/#52 with deferred cases listed in the TA guide |
| FR-5 | 2ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“4 | Playlist planner, proposal store, write service |[[MCP tools and human confirmation]], [[YouTube playlist writes]], ADR-0001, ADR-0002, `application/playlist_writes.py`, `providers/playlist.py`, `persistence/sqlite.py`, `tests/test_playlist_write_service.py`, Issue [#5](https://github.com/aristoSE1/find/issues/5), PR [#6](https://github.com/aristoSE1/find/pull/6), `tests/test_topic_plan_live_adapter.py`, `tests/test_write_quota_concurrency.py`, PR #43, PR #46| Source/topic planning, strict confirmation, owner/hash/expiry checks, partial-write recovery and shared daily quota implemented; one-item private live write and synthetic host evidence recorded in PR #52; broader live cases deferred |
| FR-6 | 2ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“3 | Quota, cache, and authorisation policies |[[YouTube quota planning]], [[SQLite transaction boundaries]], [[MCP resources and stable URIs]], [[Security and privacy]], ADR-0001, [ADR-0003](adr/0003-oauth-credential-and-trusted-identity-boundary.md), [ADR-0004](adr/0004-public-read-cache-quota-and-diagnostics.md), `providers/quota.py`, `providers/executor.py`, `credentials/contracts.py`, Issue [#1](https://github.com/aristoSE1/find/issues/1), Issue [#7](https://github.com/aristoSE1/find/issues/7), PR #44 and PR #46 integration evidence, `transport/oauth_cli.py`, `tests/test_oauth_production_cli.py`, `tests/test_single_writer.py`, proposed ADR-0005, PR #46| Configurable cache/quota, durable read/write ledger, error mapping and native-vault OAuth/refresh implemented; human ADR review and live verification recorded in PR #50/#52 with deferred cases listed in the TA guide |
| NFR-PERF | 3 | Benchmarks and bounded provider calls |Development plan, `scripts/benchmark.py`, `docs/performance/offline-reference.md`| 500-candidate planner and 25-result warm-cache reference benchmarks pass; real-network p95 remains unverified |
| NFR-REL | 2ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“4 | Bounded retry, proposal idempotency, and recovery state | `providers/retry.py`, `application/playlist_writes.py`, `persistence/sqlite.py`, `tests/test_sqlite_persistence.py`, `tests/test_playlist_write_service.py`, [[SQLite transaction boundaries]], ADR-0002, Issue [#5](https://github.com/aristoSE1/find/issues/5), PR [#6](https://github.com/aristoSE1/find/pull/6) | Implemented and merged; offline confirmation/recovery coverage plus scoped PR #52 live evidence |
| NFR-SAFE / BR | 2ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“4 | Confirmation state model and guarded writes | AGENTS.md, [[MCP tools and human confirmation]], ADR-0002, `application/playlist_writes.py`, `tests/test_playlist_write_service.py`, Issue [#5](https://github.com/aristoSE1/find/issues/5), PR [#6](https://github.com/aristoSE1/find/pull/6) | Implemented and merged; offline confirmation/recovery coverage plus scoped PR #52 live evidence |
| NFR-SEC / NFR-PRIV | 1ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“4 | Security rules, credential adapter, redaction tests | AGENTS.md, `.gitignore`, CI, `domain/contracts.py`, `domain/errors.py`, [ADR-0003](adr/0003-oauth-credential-and-trusted-identity-boundary.md), `credentials/contracts.py`, `tests/test_credential_contracts.py`, Issue [#7](https://github.com/aristoSE1/find/issues/7), PR [#8](https://github.com/aristoSE1/find/pull/8) | Protected OAuth implemented and merged; scoped live evidence recorded; ADR-0003 ratification pending |
| NFR-MAINT / SE-6 | 1ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“3 | Package boundaries and substitutable interfaces | `src/youtube_intelligence_mcp/transport/`, `scoring/video_similarity.py`, `application/video_similarity.py`, `docs/architecture/video-similarity-baseline.md`, `docs/architecture/public-read-cache-quota-diagnostics.md`, ADR-0001, ADR-0004, Issue [#9](https://github.com/aristoSE1/find/issues/9), Issue [#17](https://github.com/aristoSE1/find/issues/17) | S3-03 scoring core separated from metadata mapping, provider, and transport; ADR-0004 assigns cache/quota/diagnostics to application and persistence seams |
| NFR-TEST / TQ | 1ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“4 | Offline unit, integration, system, negative, and skill evaluation suites | `tests/test_mcp_server.py`, `tests/test_video_similarity.py`, `scripts/mcp_harness.py`, `docs/skill-evaluations/s2-07-results.md`, `docs/skill-evaluations/s3-03-results.md`, CI, Issue [#9](https://github.com/aristoSE1/find/issues/9), Issue [#17](https://github.com/aristoSE1/find/issues/17) | S3-03 deterministic and negative scorer coverage added |
| NFR-PORT | 1ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“4 | Python 3.11+ and cross-platform CI | `pyproject.toml`, CI | Foundation present |
| NFR-DOC / SE-7 | 1ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“4 | User and developer documentation | `docs/architecture/mcp-tool-resource-contract.md`, `docs/skill-evaluations/s2-07-results.md`, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 contract documented |
| SB-1ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“SB-7 | 1ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“4 | PARA brain, logs, research, stage reviews | `brain/`, `brain/log.md`, `docs/stage-reviews/stage-1.md` | Stage 1 accepted; GitHub evidence pending |
| SK-1 | 1 | Brain ingestion workflow | `.agents/skills/brain-ingest/SKILL.md` | Stage 1 present |
| SK-2ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“SK-5 | 2ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“4 | Refinement, query, local check, product workflow skills | `.agents/skills/`, `docs/skill-evaluations.md`, `docs/skill-evaluations/stage-1-results.md`, `docs/skill-evaluations/s2-05-results.md`, `docs/skill-evaluations/s2-06-results.md`, `docs/skill-evaluations/s3-03-results.md`, `tests/test_playlist_write_service.py`, `tests/test_credential_contracts.py`, `tests/test_video_similarity.py`, Issue [#5](https://github.com/aristoSE1/find/issues/5), PR [#6](https://github.com/aristoSE1/find/pull/6), Issue [#7](https://github.com/aristoSE1/find/issues/7), PR [#8](https://github.com/aristoSE1/find/pull/8), Issue [#17](https://github.com/aristoSE1/find/issues/17) | S3-03 offline ranker and local-contract evaluation recorded; live OAuth deferred by dependency |
| SK-6 | 1ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“4 | Skill validation | Repository validator and CI | Foundation present |
| SE-1 | 1ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“4 | Maintained approved SRS | `output/documents/YouTube_Video_Intelligence_MCP_SRS.docx` | Baseline present |
| SE-2 / SE-3 | 2 | Architecture documents and ADRs | ADR-0001, ADR-0004, `docs/architecture/mcp-server-boundary.md`, `docs/architecture/mcp-tool-resource-contract.md`, `docs/architecture/public-read-cache-quota-diagnostics.md`, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 composition documented; ADR-0004 accepted for the public-read cache, daily ledger, and diagnostics boundary |
| SE-4 | 1ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“2 | Development plan and issue breakdown | `docs/development-plan.md`, `docs/stage-2-task-breakdown.md` | Design started |
| SE-5 | 1ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“4 | Requirement-to-evidence mapping | This file, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 evidence mapped |
| SE-6 | 1ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“4 | Modular boundaries and injectable seams | `transport/server.py`, `providers/contracts.py`, `persistence/contracts.py`, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 seams explicit |
| SE-7 | 1ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“4 | Documentation and skill-evaluation evidence | `docs/architecture/mcp-tool-resource-contract.md`, `docs/skill-evaluations/s2-07-results.md`, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 evidence recorded |
| SE-8 / TQ-7 | 1ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“4 | Automated quality gates and bounded timeout diagnostics | `.github/workflows/ci.yml`, `scripts/quality.py`, `tests/test_quality_runner.py`, `tests/test_repository_structure.py`, `docs/skill-evaluations/s3-03-results.md`, Issue [#17](https://github.com/aristoSE1/find/issues/17), PR #2 | S3-03 validated the locked quality workflow and repaired Windows descendant cleanup on timeout |
| DR-1ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“DR-5 | 2ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“3 | SQLite schema, migrations, clearing procedures |[[SQLite transaction boundaries]], `persistence/sqlite.py`, `tests/test_sqlite_persistence.py`, `docs/architecture/persistence-data-model.md`, `docs/architecture/public-read-cache-quota-diagnostics.md`, ADR-0004, #3, `tests/test_sqlite_persistence.py`, `docs/demo.md`, `credentials/active_store.py`| SQLite v2 migration, durable quota/proposals and clearing scopes implemented; credential material stays only in native vault; live procedures pending |

## S3-03b evidence additions

## S3-04 evidence additions

FR-1.5 / FR-6.3: `transport/server.py` includes each validated duration and
publication-date filter in the bounded video-cache namespace;
`tests/test_mcp_server.py` verifies cache isolation for all four bounds.

Follow-up: `tests/test_public_read_operations.py` covers durable attempts and
retention; `tests/test_mcp_server.py` covers refusal before bounded retries.
The channel workflow reserves its bounded one-attempt calls; video reserves all
three attempts. Diagnostics expose correlation and attempted units without payloads.

| Requirement | S3-04 evidence | Status |
| --- | --- | --- |
| FR-6.1 / FR-6.2 / DR-2 / TQ-6 | `application/public_read_operations.py`, `persistence/sqlite.py`, `tests/test_public_read_operations.py` | The configured UTC daily ledger atomically reserves bounded estimates before a fresh public-provider action; over-budget rejection has zero action or ledger mutation. |
| FR-6.3 / DR-1 | `application/public_read_operations.py`, `persistence/sqlite.py`, `tests/test_public_read_operations.py`, `docs/architecture/public-read-operations.md` | Bounded namespaces, canonical entity IDs, representation versions, configured 15-minute expiry, and read-only expired lookup protect normalized public projections. |
| NFR-OBS-1 / NFR-SEC-5 | `application/public_read_operations.py`, `transport/server.py`, `tests/test_public_read_operations.py`, `tests/test_mcp_server.py` | Allowlisted duration, cache, estimated-quota, provider-call, and status data are exposed without provider text, request parameters, or credentials. |
| NFR-MAINT-1 / NFR-TEST-1 / SE-6 / TQ-1 / TQ-2 / TQ-8 | `application/public_read_operations.py`, `transport/server.py`, `tests/test_public_read_operations.py`, `docs/skill-evaluations/s3-04-results.md` | The application-owned coordinator has injected clock, persistence, quota, diagnostic, and provider seams with deterministic cache, budget, expiry, and failure coverage. |

## S3-05 evidence additions

| Requirement | S3-05 evidence | Status |
| --- | --- | --- |
| FR-3.1 / FR-6.1 / FR-6.4 / FR-6.5 / NFR-REL-1 / TQ-6 | `application/recommendations.py`, `providers/executor.py`, `providers/retry.py`, `tests/test_recommendations.py`, Issue [#30](https://github.com/aristoSE1/find/issues/30) | Authorization and one combined preflight occur before either provider read; bounded retry retains a safe rate-limit retry-after value. |
| FR-3.5 / NFR-SEC-1 / NFR-SEC-2 / NFR-PRIV-1 | `application/recommendations.py`, `credentials/contracts.py`, `tests/test_recommendations.py`, Issue [#30](https://github.com/aristoSE1/find/issues/30) | Candidates are deduplicated by canonical ID; only safe IDs, scores, and fixed labels leave the service. |
| NFR-MAINT-1 / NFR-TEST-1 / SE-6 / TQ-1 / TQ-2 / TQ-4 / TQ-5 | `transport/server.py`, `tests/test_recommendations.py`, `tests/test_mcp_server.py`, `docs/architecture/mcp-tool-resource-contract.md`, Issue [#30](https://github.com/aristoSE1/find/issues/30) | Offline injected credential, quota, retry, provider, and transport seams have deterministic positive and negative coverage. |

### Deferred FR-3 decisions

FR-3.3 to FR-3.6 were deferred from Issue #30 and are now covered by the FR-3 preference-signal evidence below. Only the optional topic-only public fallback in FR-3.6 remains deferred.

## S3-03b evidence additions

| Requirement | S3-03b evidence | Status |
| --- | --- | --- |
| FR-1.2 / FR-1.6 | `application/video_candidate_discovery.py`, `tests/test_video_candidate_discovery.py`, Issue [#19](https://github.com/aristoSE1/find/issues/19) | Source, private, deleted, unavailable, malformed, duplicate, and missing-metadata candidates are safely excluded or reduced to available evidence |
| FR-1.3 / FR-1.4 | `application/video_candidate_discovery.py`, `application/video_similarity.py`, `transport/server.py`, `tests/test_mcp_server.py`, Issue [#19](https://github.com/aristoSE1/find/issues/19) | Typed projections flow into the existing deterministic ranker and MCP returns canonical IDs, scores, and fixed labels |
| FR-6.1 / FR-6.2 / TQ-6 | `providers/executor.py`, `application/video_candidate_discovery.py`, `tests/test_video_candidate_discovery.py`, Issue [#19](https://github.com/aristoSE1/find/issues/19) | One configurable combined preflight rejects before source or candidate provider activity |
| FR-6.5 / FR-6.6 / NFR-REL-1 | `application/video_candidate_discovery.py`, `providers/executor.py`, `tests/test_video_candidate_discovery.py`, Issue [#19](https://github.com/aristoSE1/find/issues/19) | Public no-OAuth reads map normalized failures safely and retain bounded retry behind the provider seam |
| NFR-MAINT-1 / NFR-TEST-1 / SE-6 / TQ-1 / TQ-2 / TQ-4 | `application/video_candidate_discovery.py`, `providers/executor.py`, `transport/server.py`, `tests/test_video_candidate_discovery.py`, `tests/test_mcp_server.py`, `docs/skill-evaluations/s3-03b-results.md`, Issue [#19](https://github.com/aristoSE1/find/issues/19) | Provider orchestration, typed projection, scoring, and transport remain separate with deterministic fake-provider coverage |

## S3-03 evidence additions

| Requirement | S3-03 evidence | Status |
| --- | --- | --- |
| FR-1.3 | `scoring/video_similarity.py`, `application/video_similarity.py`, `tests/test_video_similarity.py`, `docs/architecture/video-similarity-baseline.md`, Issue [#17](https://github.com/aristoSE1/find/issues/17) | Pure per-field TF-IDF/cosine scoring combines the documented five-field validated weights |
| FR-1.4 | `scoring/video_similarity.py`, `tests/test_video_similarity.py`, `docs/architecture/video-similarity-baseline.md`, Issue [#17](https://github.com/aristoSE1/find/issues/17) | Scores sort by score then canonical ID and use fixed concise explanation labels |
| FR-1.6 / TQ-4 | `application/video_similarity.py`, `scoring/video_similarity.py`, `tests/test_video_similarity.py`, Issue [#17](https://github.com/aristoSE1/find/issues/17) | Empty descriptions and tags become zero evidence; source, duplicates, invalid weights, and invalid IDs have negative coverage |
| NFR-MAINT-1 / SE-6 | `application/video_similarity.py`, `scoring/video_similarity.py`, `docs/architecture/video-similarity-baseline.md`, Issue [#17](https://github.com/aristoSE1/find/issues/17) | Application mapping remains thin while the scorer is provider-, transport-, persistence-, and OAuth-free |
| NFR-TEST-1 / TQ-1 | `tests/test_video_similarity.py`, `docs/skill-evaluations/s3-03-results.md`, Issue [#17](https://github.com/aristoSE1/find/issues/17) | Offline deterministic unit tests and evaluation cover ordering, normalization, duplicate selection, explanations, and missing metadata |

## S3-02 evidence additions

FR-6.1 / FR-6.2 / TQ-6 / TQ-8: `providers/executor.py` estimates every bounded retry for a single read; `tests/test_provider_quota_contracts.py` verifies insufficient retry budget rejects before provider or clock activity.

| Requirement | S3-02 evidence | Status |
| --- | --- | --- |
| FR-1.2 | `application/video_metadata.py`, `tests/test_video_metadata.py`, [[YouTube video metadata retrieval]] | Canonical public metadata read is preflighted and mapped into typed application data |
| FR-6.1 / FR-6.2 | `providers/executor.py`, `providers/quota.py`, `application/video_metadata.py`, `tests/test_video_metadata.py`, [[YouTube quota planning]] | Configured cost and budget reject over-budget reads before provider or retry activity |
| FR-6.5 / NFR-USE-1 | `application/video_metadata.py`, `tests/test_video_metadata.py`, `domain/errors.py` | Not-found, unavailable, quota, rate-limit, and unexpected failures map to stable safe errors |
| FR-6.6 / SE-6 | `application/video_metadata.py`, `tests/test_video_metadata.py`, `providers/fakes.py` | Public access uses no OAuth dependency and one replaceable provider request |
| NFR-MAINT-1 / NFR-TEST-1 / NFR-REL-1 / TQ-1 / TQ-2 / TQ-4 / TQ-6 | `application/video_metadata.py`, `tests/test_video_metadata.py` | Typed projection, injected retry clock, deterministic fake, negative coverage, and zero-call preflight regression |

## S3-01 evidence additions

These entries record only the S3-01 video-reference parsing and MCP-boundary integration scope; they do not claim provider-adapter or ranking implementation.

| Requirement | S3-01 evidence | Status |
| --- | --- | --- |
| FR-1.1 | `domain/video_references.py`, `application/video_discovery.py`, `transport/server.py`, `tests/test_video_references.py`, `tests/test_mcp_server.py`, `docs/architecture/mcp-tool-resource-contract.md`, Issue [#11](https://github.com/aristoSE1/find/issues/11) | Canonical ID/URL parsing and MCP wiring implemented; provider adapter and ranking deferred |
| FR-6.5 | `domain/video_references.py`, `tests/test_video_references.py`, `tests/test_mcp_server.py`, Issue [#11](https://github.com/aristoSE1/find/issues/11) | Invalid references return stable validation errors before provider activity |
| NFR-SEC-3 | `domain/video_references.py`, `tests/test_video_references.py`, `tests/test_mcp_server.py`, `docs/architecture/mcp-tool-resource-contract.md`, Issue [#11](https://github.com/aristoSE1/find/issues/11) | Host, scheme, userinfo, duplicate-query, and malformed-reference checks covered |
| NFR-TEST-1 | `tests/test_video_references.py`, `tests/test_mcp_server.py`, `scripts/mcp_harness.py`, Issue [#11](https://github.com/aristoSE1/find/issues/11) | Offline unit, MCP integration, negative, and stdio harness evidence recorded |
| NFR-USE-1 | `transport/server.py`, `tests/test_mcp_server.py`, `docs/architecture/mcp-tool-resource-contract.md`, Issue [#11](https://github.com/aristoSE1/find/issues/11) | `video_reference` accepts a canonical ID or supported HTTPS URL with stable recovery errors |
| SE-6 | `application/video_discovery.py`, `transport/server.py`, `tests/test_mcp_server.py`, Issue [#11](https://github.com/aristoSE1/find/issues/11) | Parser/service seam remains separate from transport and provider interfaces |
| TQ-1 | `tests/test_video_references.py`, `tests/test_mcp_server.py`, `scripts/mcp_harness.py`, Issue [#11](https://github.com/aristoSE1/find/issues/11) | Deterministic validation and integration checks pass offline |
| TQ-4 | `tests/test_mcp_server.py`, `docs/architecture/mcp-tool-resource-contract.md`, `docs/traceability.md`, Issue [#11](https://github.com/aristoSE1/find/issues/11) | Requirement-to-test-and-documentation evidence added for S3-01 |


## Issue #21 channel similarity evidence

[Issue #21](https://github.com/aristoSE1/find/issues/21) and [PR #22](https://github.com/aristoSE1/find/pull/22) cover FR-2.1 through FR-2.5. See `domain/channel_references.py`, `application/channel_discovery.py`, `providers/channel_data.py` and `scoring/channel_similarity.py`. Evidence includes `tests/test_channel_discovery.py`, `tests/test_channel_similarity.py` and the stdio channel call in `scripts/mcp_harness.py`. See [the channel discovery contract](architecture/channel-similarity-baseline.md) and [[TF-IDF for metadata similarity]]. Live Google verification requires a configured test account and quota budget.

## Issue #25 playlist constraint planner evidence

[Issue #25](https://github.com/aristoSE1/find/issues/25) covers FR-5.1 through FR-5.3 and NFR-PERF-3 in an offline planner core. See `application/playlist_planning.py` and `domain/durations.py`, with `tests/test_playlist_planning.py` and `tests/test_durations.py`. The evidence covers constraint validation, contradiction rejection, canonical video IDs, BCP 47 language tags, order-independent duplicate handling, deterministic selection, skip accounting, language status, bounded ASCII duration parsing, configured write-quota estimates and a 500-candidate benchmark. Review repairs for six defects reported on `823e4d9` are covered by regression tests. See [the planner contract](architecture/playlist-constraint-planner.md), [[YouTube playlist writes]] and [[YouTube quota planning]]. The offline core merged in [PR #26](https://github.com/aristoSE1/find/pull/26). [Issue #28](https://github.com/aristoSE1/find/issues/28) adds regression coverage for padded exclusions and include/exclude overlap on direct and replacement construction paths, plus trimming for user language tags. [Issue #27](https://github.com/aristoSE1/find/issues/27) tracks MCP `plan_playlist` integration.

## Issue #27 plan_playlist MCP integration evidence

[Issue #27](https://github.com/aristoSE1/find/issues/27) connects the FR-5 planner to MCP (FR-5.1 to FR-5.4, FR-6.1, FR-6.2, TQ-3, TQ-4, TQ-6, NFR-SEC-4). See `transport/server.py`, `application/playlist_proposals.py` and the additive `candidates` field on `VideoCandidateDiscoveryResult`. Evidence: `tests/test_plan_playlist_mcp.py` (persisted selection, real duration and hash, confirmation-gated creation, injected-title metadata kept out of the response, validation before provider calls, zero provider calls on read-budget refusal, configured write budget, empty plans) and the stdio `plan_playlist` call in `scripts/mcp_harness.py`. See [the MCP tool contract](architecture/mcp-tool-resource-contract.md), [[MCP tools and human confirmation]] and [[YouTube quota planning]]. Live Google verification and topic-only discovery remain out of scope.

## SK-5.5 video-to-playlist evaluation evidence

SK-5.5 (with SK-5.2, SK-5.4, FR-5.5, FR-6.1, NFR-SAFE-1, BR-2 and TQ-6) is evaluated server-side through MCP in `tests/test_video_to_playlist_evaluation.py`, recorded in [SK-5.5 results](skill-evaluations/sk-5-5-video-to-playlist-results.md). The happy path, refusal, invalid input, expired confirmation, insufficient quota and prompt-injection cases pass against `main` at `42b11ae` with synthetic fixtures and a fake write provider. Host-observed proposal display and refusal handling are recorded as blocked. Lax coercion of a string `confirmed` value is recorded as an open finding with a strict expected-failure test. See [[MCP tools and human confirmation]].

## FR-1.5 similar-video filters

The [MCP tool contract](architecture/mcp-tool-resource-contract.md), `application/video_filters.py` and `tests/test_mcp_server.py` record inclusive duration and publication-date filtering, bounded retrieval before truncation, and field-specific errors before provider activity. `tests/test_video_language.py` covers declared audio-language projection and invalid input before reads. Live provider projection and cache identity integration remain pending. See [[YouTube Video Intelligence MCP]].
FR-3/FR-4 authorized integration: `application/authorized_engagement.py`, `application/recommendations.py`, `providers/authorized_youtube.py` and `transport/server.py` connect bounded liked/subscription/playlist sources through an injected trusted session. `tests/test_authorized_mcp.py` exercises the production MCP client, real adapters and synthetic HTTP: authorization/quota refusal before reads, distinct subscription denominators, date semantics, search/hydration, safe partial disclosure, owner mismatch and write replay. `tests/test_recommendations.py` covers bounded distinct hydration. API-key-only live mode refuses synthetic authorized success. Concrete OAuth composition and separately authorized live/host verification remain pending. See [integration evidence](skill-evaluations/authorized-mcp-integration-results.md).

## FR-3 preference-signal evidence

| Requirement | Evidence | Status |
| --- | --- | --- |
| FR-3.3 | `scoring/preference_scoring.py`, `application/recommendations.py`, `tests/test_recommendation_signals.py`, [preference recommendation scoring](architecture/preference-recommendation-scoring.md) | Content (0.45), channel (0.20), category (0.15), recency (0.10) and duration (0.10) signals each shown to change the ranking. Missing metadata contributes 0. Recency uses an injected reference date. Deduplication and ID tie-breaks preserved. |
| FR-3.4 / NFR-PRIV-1 | `scoring/preference_scoring.py`, `tests/test_recommendation_signals.py` | Fixed signal labels and fixed library-source labels only; no library records, titles or channel IDs in responses. |
| FR-3.5 / NFR-SEC-3 | `application/recommendations.py`, `transport/server.py`, `tests/test_recommendation_signals.py` | Optional video (ÃƒÂ¢Ã¢â‚¬Â°Ã‚Â¤200) and channel (ÃƒÂ¢Ã¢â‚¬Â°Ã‚Â¤50) exclusions validated with field-specific errors before any provider call, and applied before the result limit. |
| FR-3.6 / FR-6.1 / TQ-6 | `application/recommendations.py`, `tests/test_recommendation_signals.py`, `tests/test_recommendations.py` | No usable signals returns a successful explained empty result with zero public-candidate reads. Over-budget and invalid requests make zero provider calls. Topic-only public fallback deferred. |
| TQ-3 | `tests/test_recommendation_signals.py`, `tests/test_mcp_server.py` | New inputs and outputs exercised through the in-memory MCP client. |

## Offline FR-6 provider audit

The [offline provider audit](architecture/offline-provider-audit.md) and the provider quota, video metadata, channel discovery, and MCP tests record FR-6.1, FR-6.2, FR-6.5, FR-6.6, NFR-REL-1, and TQ-6 evidence. Shared reads reserve every allowed attempt before provider activity. Channel discovery retries transient reads within its reservation. FR-6.3 cache integration and FR-6.4 real OAuth remain follow-ups. See [[YouTube Video Intelligence MCP]].

## FR-4 analyze_engagement MCP evidence

| Requirement | Evidence | Status |
| --- | --- | --- |
| FR-4.1 / FR-4.2 / FR-4.5 / FR-4.6 | `application/engagement_requests.py`, `transport/server.py`, `tests/test_engagement_mcp.py` | Populated and empty reports through the MCP client, with distributions, duration bands, counts, guidance and the watch-history limitation |
| FR-4.3 / FR-4.4 | `tests/test_engagement_mcp.py`, `scripts/mcp_harness.py` | Both date bases, inclusive period comparison and zero-baseline guidance through MCP and over stdio |
| NFR-SEC-3 / NFR-USE-1 / TQ-3 / TQ-4 | `application/engagement_requests.py`, `tests/test_engagement_mcp.py` | Boundary validation of samples, bounds, periods, basis and cutoffs, with field-specific errors and recovery steps; JSON type mismatches rejected by the tool schema |
| NFR-DOC-1 | [MCP tool contract](architecture/mcp-tool-resource-contract.md#engagement-analysis-fr-4) | Inputs, output, validation and `video_id` compatibility documented; removing `video_id` awaits team approval |

## Strict playlist confirmation

FR-5.5, NFR-SAFE-1 and NFR-SEC-3 are covered by the strict JSON Boolean input on `create_playlist` in `transport/server.py` and the in-memory MCP cases in `tests/test_video_to_playlist_evaluation.py`. The regression verifies malformed confirmations leave the proposal pending and make zero writes. The existing happy-path, refusal, expiry and replay tests cover the proposal checks. See the [SK-5.5 evaluation](skill-evaluations/sk-5-5-video-to-playlist-results.md).

## SRS result presentation and topic planning closure

SRS Section 3.1, FR-1 and FR-3 ranked results now include canonical URLs, bounded
public titles/channels and nullable duration via `application/video_presentation.py`.
All display text is explicitly untrusted; only public candidate metadata is projected.
`tests/test_video_presentation.py`, `tests/test_mcp_server.py` and the revised injection
evaluation verify display bounds, identity/link safety, old-cache representation bypass
and the unchanged action/confirmation boundary.

FR-5.1 topic-only planning is implemented by `application/topic_candidate_discovery.py`
and the optional source input in `transport/server.py`. Service and actual MCP tests
cover bounded search, single hydration batch, local stable ranking, partials, complete
retry preflight, daily refusal with zero effects and no topic cache. Earlier statements
deferring topic-only planning are historical. Full locked gate: 470 tests, validator,
Ruff, build and stdio harness passed after the usage allowance was restored.
Live OAuth and host-observed skill behavior remain separate evidence requirements.

Issue [#45](https://github.com/aristoSE1/find/issues/45) and
PR [#46](https://github.com/aristoSE1/find/pull/46) track this integration for human
review. `tests/test_topic_plan_live_adapter.py` exercises actual MCP, both real
public adapters and synthetic HTTPS for topic search/hydration, audio/duration,
retry-aware workflow/daily quota refusal and confirmation-gated writes.
`scripts/benchmark.py` and [offline reference](performance/offline-reference.md)
record NFR-PERF-1/3 synthetic measurements with explicit network-evidence limits.
The integrated adapter/acceptance/benchmark gate passed with 518 tests.

## Linux live verification and MCP host evaluation

[Issue #51 evidence](skill-evaluations/linux-release-verification-results.md) records
FR-2 channel upload sampling, FR-4.1 owned playlist-item reads, FR-5.5ÃƒÂ¢Ã¢â€šÂ¬Ã¢â‚¬Å“5.7 a
confirmed one-item private playlist and replay refusal, and FR-6.4 protected
restore, explicit refresh, local clear, remote revoke and live account switching.
SK-5.5 was observed in the Codex MCP host with synthetic fixtures for proposal
presentation, refusal, validation guidance and untrusted metadata. Automatic
refresh after natural expiry and multi-item live ordering were deferred. See [[Linux release verification]].

## TA documentation reconciliation

SE-5/7, SB-2/3, NFR-DOC-1 and TQ-5/7: [Issue #53](https://github.com/aristoSE1/find/issues/53), [TA guide](ta-review-guide.md), [Stage 4 review](stage-reviews/stage-4-verification.md), README/demo and brain navigation reconcile merged PR #50/#52 evidence. Historical runs remain dated; outstanding ADR ratification and final submission evidence are explicit. No new live test is claimed.

## Local activity console

NFR-OBS-1, NFR-SEC-5, NFR-PRIV-1, SE-6/7 and TQ-2/3/6: `domain/activity.py`, `transport/activity_console.py`, coordinator/handler events and the opt-in stdio flag expose sanitized execution in a separate local console. `tests/test_activity_console.py` verifies actual stdio, cache-hit and quota-refusal zero attempts, proposal/confirmation states, redaction and monitoring failure isolation. See [console design](architecture/activity-console.md).

[Issue #55](https://github.com/aristoSE1/find/issues/55) tracks the optional activity console. Locked local evidence: 625 tests, repository validation, Ruff, build and offline stdio passed. The visible-console launcher completed the synthetic discovery/cache/proposal demonstration with zero real account writes. No new live Google calls were needed for this feature.
