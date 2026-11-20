# Traceability matrix

This matrix starts the repository-level trace from approved SRS requirements to planned work and Stage 1 evidence. Issue, pull request, implementation, and test links will be added as they exist.

| Requirement group | Stage | Planned component or evidence | Current repository evidence | Status |
| --- | --- | --- | --- | --- |
| FR-1 | 2–3 | Video discovery service and ranker | [[TF-IDF for metadata similarity]], [[YouTube video metadata retrieval]], `transport/server.py`, `tests/test_mcp_server.py`, `domain/video_references.py`, `application/video_discovery.py`, `tests/test_video_references.py`, Issue [#9](https://github.com/aristoSE1/find/issues/9), Issue [#11](https://github.com/aristoSE1/find/issues/11) | S3-01 parser and MCP validation/provider-input seam implemented; provider adapter and ranking deferred |
| FR-2 | 2–3 | Channel discovery service and ranker | [[YouTube search and candidate discovery]], `transport/server.py`, `tests/test_mcp_server.py`, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 local contract complete; provider adapter deferred |
| FR-3 | 2–3 | Preference and recommendation service and credential boundary | [[Google OAuth for installed applications]], [ADR-0003](adr/0003-oauth-credential-and-trusted-identity-boundary.md), `credentials/contracts.py`, `tests/test_credential_contracts.py`, Issue [#7](https://github.com/aristoSE1/find/issues/7), PR [#8](https://github.com/aristoSE1/find/pull/8) | S2-06 implementation pending review |
| FR-4 | 2–3 | Engagement analysis service | `transport/server.py`, `tests/test_mcp_server.py`, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 local contract complete; provider adapter deferred |
| FR-5 | 2–4 | Playlist planner, proposal store, write service | [[MCP tools and human confirmation]], [[YouTube playlist writes]], ADR-0001, ADR-0002, `application/playlist_writes.py`, `providers/playlist.py`, `persistence/sqlite.py`, `tests/test_playlist_write_service.py`, Issue [#5](https://github.com/aristoSE1/find/issues/5), PR [#6](https://github.com/aristoSE1/find/pull/6) | S2-05 implementation pending review |
| FR-6 | 2–3 | Quota, cache, and authorisation policies | [[YouTube quota planning]], [[Google OAuth for installed applications]], ADR-0001, [ADR-0003](adr/0003-oauth-credential-and-trusted-identity-boundary.md), `providers/quota.py`, `providers/executor.py`, `credentials/contracts.py`, Issue [#1](https://github.com/aristoSE1/find/issues/1), Issue [#7](https://github.com/aristoSE1/find/issues/7), PR [#8](https://github.com/aristoSE1/find/pull/8) | S2-03 and S2-06 implementation pending review |
| NFR-PERF | 3 | Benchmarks and bounded provider calls | Development plan | Planned |
| NFR-REL | 2–4 | Bounded retry, proposal idempotency, and recovery state | `providers/retry.py`, `application/playlist_writes.py`, `persistence/sqlite.py`, `tests/test_sqlite_persistence.py`, `tests/test_playlist_write_service.py`, [[SQLite transaction boundaries]], ADR-0002, Issue [#5](https://github.com/aristoSE1/find/issues/5), PR [#6](https://github.com/aristoSE1/find/pull/6) | S2-05 implementation pending review |
| NFR-SAFE / BR | 2–4 | Confirmation state model and guarded writes | AGENTS.md, [[MCP tools and human confirmation]], ADR-0002, `application/playlist_writes.py`, `tests/test_playlist_write_service.py`, Issue [#5](https://github.com/aristoSE1/find/issues/5), PR [#6](https://github.com/aristoSE1/find/pull/6) | S2-05 implementation pending review |
| NFR-SEC / NFR-PRIV | 1–4 | Security rules, credential adapter, redaction tests | AGENTS.md, `.gitignore`, CI, `domain/contracts.py`, `domain/errors.py`, [ADR-0003](adr/0003-oauth-credential-and-trusted-identity-boundary.md), `credentials/contracts.py`, `tests/test_credential_contracts.py`, Issue [#7](https://github.com/aristoSE1/find/issues/7), PR [#8](https://github.com/aristoSE1/find/pull/8) | S2-06 implementation pending review |
| NFR-MAINT / SE-6 | 1–3 | Package boundaries and substitutable interfaces | `src/youtube_intelligence_mcp/transport/`, `docs/architecture/mcp-tool-resource-contract.md`, ADR-0001, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 composition complete |
| NFR-TEST / TQ | 1–4 | Offline unit, integration, system, negative, and skill evaluation suites | `tests/test_mcp_server.py`, `scripts/mcp_harness.py`, `docs/skill-evaluations/s2-07-results.md`, CI, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 deterministic coverage added |
| NFR-PORT | 1–4 | Python 3.11+ and cross-platform CI | `pyproject.toml`, CI | Foundation present |
| NFR-DOC / SE-7 | 1–4 | User and developer documentation | `docs/architecture/mcp-tool-resource-contract.md`, `docs/skill-evaluations/s2-07-results.md`, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 contract documented |
| SB-1–SB-7 | 1–4 | PARA brain, logs, research, stage reviews | `brain/`, `brain/log.md`, `docs/stage-reviews/stage-1.md` | Stage 1 accepted; GitHub evidence pending |
| SK-1 | 1 | Brain ingestion workflow | `.agents/skills/brain-ingest/SKILL.md` | Stage 1 present |
| SK-2–SK-5 | 2–4 | Refinement, query, local check, product workflow skills | `.agents/skills/`, `docs/skill-evaluations.md`, `docs/skill-evaluations/stage-1-results.md`, `docs/skill-evaluations/s2-05-results.md`, `docs/skill-evaluations/s2-06-results.md`, `tests/test_playlist_write_service.py`, `tests/test_credential_contracts.py`, Issue [#5](https://github.com/aristoSE1/find/issues/5), PR [#6](https://github.com/aristoSE1/find/pull/6), Issue [#7](https://github.com/aristoSE1/find/issues/7), PR [#8](https://github.com/aristoSE1/find/pull/8) | S2-05 and S2-06 automated cases pending review; live OAuth deferred by dependency |
| SK-6 | 1–4 | Skill validation | Repository validator and CI | Foundation present |
| SE-1 | 1–4 | Maintained approved SRS | `output/documents/YouTube_Video_Intelligence_MCP_SRS.docx` | Baseline present |
| SE-2 / SE-3 | 2 | Architecture documents and ADRs | ADR-0001, `docs/architecture/mcp-server-boundary.md`, `docs/architecture/mcp-tool-resource-contract.md`, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 composition documented |
| SE-4 | 1–2 | Development plan and issue breakdown | `docs/development-plan.md`, `docs/stage-2-task-breakdown.md` | Design started |
| SE-5 | 1–4 | Requirement-to-evidence mapping | This file, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 evidence mapped |
| SE-6 | 1–4 | Modular boundaries and injectable seams | `transport/server.py`, `providers/contracts.py`, `persistence/contracts.py`, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 seams explicit |
| SE-7 | 1–4 | Documentation and skill-evaluation evidence | `docs/architecture/mcp-tool-resource-contract.md`, `docs/skill-evaluations/s2-07-results.md`, Issue [#9](https://github.com/aristoSE1/find/issues/9) | S2-07 evidence recorded |
| SE-8 | 1 | Automated quality gates | `.github/workflows/ci.yml`, `tests/test_repository_structure.py`, PR #2 | Secret-scan permission regression covered |
| DR-1–DR-5 | 2–3 | SQLite schema, migrations, clearing procedures | [[SQLite transaction boundaries]], `persistence/sqlite.py`, `tests/test_sqlite_persistence.py`, `docs/architecture/persistence-data-model.md`, #3 | S2-04 implementation pending review |

## S3-02 evidence additions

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

