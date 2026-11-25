# Traceability matrix

Live public video read: FR-1.2, FR-1.3, FR-6.1, FR-6.2, FR-6.5, FR-6.6,
NFR-SEC-1, NFR-TEST-1, SE-6 and TQ-2 are supported by
`providers/video_data.py`, `providers/channel_data.py`, `transport/stdio.py`,
and `tests/test_public_video_provider.py`. Live account setup and verification remain pending.

This matrix starts the repository-level trace from approved SRS requirements to planned work and Stage 1 evidence. Issue, pull request, implementation, and test links will be added as they exist.

| Requirement group | Stage | Planned component or evidence | Current repository evidence | Status |
| --- | --- | --- | --- | --- |
| FR-1 | 2–3 | Video discovery service and ranker | [[TF-IDF for metadata similarity]], [[YouTube video metadata retrieval]], [[YouTube search and candidate discovery]], `application/video_candidate_discovery.py`, `scoring/video_similarity.py`, `transport/server.py`, `tests/test_video_candidate_discovery.py`, Issue [#9](https://github.com/aristoSE1/find/issues/9), Issue [#11](https://github.com/aristoSE1/find/issues/11), Issue [#17](https://github.com/aristoSE1/find/issues/17), Issue [#19](https://github.com/aristoSE1/find/issues/19) | S3-03b completes the bounded public source-to-candidate-to-ranker path; live provider integration remains deferred |
| FR-2 | 2–3 | Channel discovery service and ranker | [[YouTube search and candidate discovery]], `transport/server.py`, `tests/test_mcp_server.py`, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 local contract complete; provider adapter deferred |
| FR-3 | 2–3 | Preference and recommendation service and credential boundary | [[Google OAuth for installed applications]], [ADR-0003](adr/0003-oauth-credential-and-trusted-identity-boundary.md), `application/recommendations.py`, `credentials/contracts.py`, `tests/test_recommendations.py`, Issue [#24](https://github.com/aristoSE1/find/issues/24), PR [#29](https://github.com/aristoSE1/find/pull/29), Issue [#30](https://github.com/aristoSE1/find/issues/30) | FR-3.1 authorization and bounded local recommendation integration implemented; FR-3.3–3.6 decisions remain explicitly deferred |
| FR-4 | 2–3 | Engagement analysis service | `transport/server.py`, `tests/test_mcp_server.py`, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 local contract complete; provider adapter deferred |
| FR-5 | 2–4 | Playlist planner, proposal store, write service | [[MCP tools and human confirmation]], [[YouTube playlist writes]], ADR-0001, ADR-0002, `application/playlist_writes.py`, `providers/playlist.py`, `persistence/sqlite.py`, `tests/test_playlist_write_service.py`, Issue [#5](https://github.com/aristoSE1/find/issues/5), PR [#6](https://github.com/aristoSE1/find/pull/6) | S2-05 implementation pending review |
| FR-6 | 2–3 | Quota, cache, and authorisation policies | [[YouTube quota planning]], [[SQLite transaction boundaries]], [[MCP resources and stable URIs]], [[Security and privacy]], ADR-0001, [ADR-0003](adr/0003-oauth-credential-and-trusted-identity-boundary.md), [ADR-0004](adr/0004-public-read-cache-quota-and-diagnostics.md), `providers/quota.py`, `providers/executor.py`, `credentials/contracts.py`, Issue [#1](https://github.com/aristoSE1/find/issues/1), Issue [#7](https://github.com/aristoSE1/find/issues/7), S3-04 issue pending creation | ADR-0004 accepted; S3-04 cache, ledger, and safe-diagnostic implementation pending |
| NFR-PERF | 3 | Benchmarks and bounded provider calls | Development plan | Planned |
| NFR-REL | 2–4 | Bounded retry, proposal idempotency, and recovery state | `providers/retry.py`, `application/playlist_writes.py`, `persistence/sqlite.py`, `tests/test_sqlite_persistence.py`, `tests/test_playlist_write_service.py`, [[SQLite transaction boundaries]], ADR-0002, Issue [#5](https://github.com/aristoSE1/find/issues/5), PR [#6](https://github.com/aristoSE1/find/pull/6) | S2-05 implementation pending review |
| NFR-SAFE / BR | 2–4 | Confirmation state model and guarded writes | AGENTS.md, [[MCP tools and human confirmation]], ADR-0002, `application/playlist_writes.py`, `tests/test_playlist_write_service.py`, Issue [#5](https://github.com/aristoSE1/find/issues/5), PR [#6](https://github.com/aristoSE1/find/pull/6) | S2-05 implementation pending review |
| NFR-SEC / NFR-PRIV | 1–4 | Security rules, credential adapter, redaction tests | AGENTS.md, `.gitignore`, CI, `domain/contracts.py`, `domain/errors.py`, [ADR-0003](adr/0003-oauth-credential-and-trusted-identity-boundary.md), `credentials/contracts.py`, `tests/test_credential_contracts.py`, Issue [#7](https://github.com/aristoSE1/find/issues/7), PR [#8](https://github.com/aristoSE1/find/pull/8) | S2-06 implementation pending review |
| NFR-MAINT / SE-6 | 1–3 | Package boundaries and substitutable interfaces | `src/youtube_intelligence_mcp/transport/`, `scoring/video_similarity.py`, `application/video_similarity.py`, `docs/architecture/video-similarity-baseline.md`, `docs/architecture/public-read-cache-quota-diagnostics.md`, ADR-0001, ADR-0004, Issue [#9](https://github.com/aristoSE1/find/issues/9), Issue [#17](https://github.com/aristoSE1/find/issues/17) | S3-03 scoring core separated from metadata mapping, provider, and transport; ADR-0004 assigns cache/quota/diagnostics to application and persistence seams |
| NFR-TEST / TQ | 1–4 | Offline unit, integration, system, negative, and skill evaluation suites | `tests/test_mcp_server.py`, `tests/test_video_similarity.py`, `scripts/mcp_harness.py`, `docs/skill-evaluations/s2-07-results.md`, `docs/skill-evaluations/s3-03-results.md`, CI, Issue [#9](https://github.com/aristoSE1/find/issues/9), Issue [#17](https://github.com/aristoSE1/find/issues/17) | S3-03 deterministic and negative scorer coverage added |
| NFR-PORT | 1–4 | Python 3.11+ and cross-platform CI | `pyproject.toml`, CI | Foundation present |
| NFR-DOC / SE-7 | 1–4 | User and developer documentation | `docs/architecture/mcp-tool-resource-contract.md`, `docs/skill-evaluations/s2-07-results.md`, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 contract documented |
| SB-1–SB-7 | 1–4 | PARA brain, logs, research, stage reviews | `brain/`, `brain/log.md`, `docs/stage-reviews/stage-1.md` | Stage 1 accepted; GitHub evidence pending |
| SK-1 | 1 | Brain ingestion workflow | `.agents/skills/brain-ingest/SKILL.md` | Stage 1 present |
| SK-2–SK-5 | 2–4 | Refinement, query, local check, product workflow skills | `.agents/skills/`, `docs/skill-evaluations.md`, `docs/skill-evaluations/stage-1-results.md`, `docs/skill-evaluations/s2-05-results.md`, `docs/skill-evaluations/s2-06-results.md`, `docs/skill-evaluations/s3-03-results.md`, `tests/test_playlist_write_service.py`, `tests/test_credential_contracts.py`, `tests/test_video_similarity.py`, Issue [#5](https://github.com/aristoSE1/find/issues/5), PR [#6](https://github.com/aristoSE1/find/pull/6), Issue [#7](https://github.com/aristoSE1/find/issues/7), PR [#8](https://github.com/aristoSE1/find/pull/8), Issue [#17](https://github.com/aristoSE1/find/issues/17) | S3-03 offline ranker and local-contract evaluation recorded; live OAuth deferred by dependency |
| SK-6 | 1–4 | Skill validation | Repository validator and CI | Foundation present |
| SE-1 | 1–4 | Maintained approved SRS | `output/documents/YouTube_Video_Intelligence_MCP_SRS.docx` | Baseline present |
| SE-2 / SE-3 | 2 | Architecture documents and ADRs | ADR-0001, ADR-0004, `docs/architecture/mcp-server-boundary.md`, `docs/architecture/mcp-tool-resource-contract.md`, `docs/architecture/public-read-cache-quota-diagnostics.md`, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 composition documented; ADR-0004 accepted for the public-read cache, daily ledger, and diagnostics boundary |
| SE-4 | 1–2 | Development plan and issue breakdown | `docs/development-plan.md`, `docs/stage-2-task-breakdown.md` | Design started |
| SE-5 | 1–4 | Requirement-to-evidence mapping | This file, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 evidence mapped |
| SE-6 | 1–4 | Modular boundaries and injectable seams | `transport/server.py`, `providers/contracts.py`, `persistence/contracts.py`, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 seams explicit |
| SE-7 | 1–4 | Documentation and skill-evaluation evidence | `docs/architecture/mcp-tool-resource-contract.md`, `docs/skill-evaluations/s2-07-results.md`, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 evidence recorded |
| SE-8 / TQ-7 | 1–4 | Automated quality gates and bounded timeout diagnostics | `.github/workflows/ci.yml`, `scripts/quality.py`, `tests/test_quality_runner.py`, `tests/test_repository_structure.py`, `docs/skill-evaluations/s3-03-results.md`, Issue [#17](https://github.com/aristoSE1/find/issues/17), PR #2 | S3-03 validated the locked quality workflow and repaired Windows descendant cleanup on timeout |
| DR-1–DR-5 | 2–3 | SQLite schema, migrations, clearing procedures | [[SQLite transaction boundaries]], `persistence/sqlite.py`, `tests/test_sqlite_persistence.py`, `docs/architecture/persistence-data-model.md`, `docs/architecture/public-read-cache-quota-diagnostics.md`, ADR-0004, #3 | S2-04 implementation pending review; ADR-0004 defines the non-destructive public-read cache and quota-ledger migration target |

## S3-03b evidence additions

## S3-04 evidence additions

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

FR-3.3 channel/category/recency/duration preference weights, FR-3.4 authorized-signal-category disclosure, FR-3.5 user-supplied exclusion filters, and FR-3.6 an explanatory empty-history result or topic-only public fallback are deferred from Issue #30. The implemented empty-history behavior is a safe empty result with no public candidate read. These require a separately agreed MCP contract and must not be combined with Issue [#27](https://github.com/aristoSE1/find/issues/27) planner integration.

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

[Issue #25](https://github.com/aristoSE1/find/issues/25) covers FR-5.1 through FR-5.3 and NFR-PERF-3 in an offline planner core. See `application/playlist_planning.py` and `domain/durations.py`, with `tests/test_playlist_planning.py` and `tests/test_durations.py`. The evidence covers constraint validation on every construction path, contradiction rejection, canonical video IDs, BCP 47 language tags, order-independent duplicate handling, deterministic selection, skip accounting, language status, bounded ASCII duration parsing, configured write-quota estimates and a 500-candidate benchmark. Review repairs for six defects reported on `823e4d9` are covered by regression tests. See [the planner contract](architecture/playlist-constraint-planner.md), [[YouTube playlist writes]] and [[YouTube quota planning]]. MCP `plan_playlist` integration is pending team agreement on the interface.
