# Traceability matrix

This matrix starts the repository-level trace from approved SRS requirements to planned work and Stage 1 evidence. Issue, pull request, implementation, and test links will be added as they exist.

| Requirement group | Stage | Planned component or evidence | Current repository evidence | Status |
| --- | --- | --- | --- | --- |
| FR-1 | 3 | Video discovery service and ranker | [[TF-IDF for metadata similarity]], [[YouTube video metadata retrieval]] | Planned |
| FR-2 | 3 | Channel discovery service and ranker | [[YouTube search and candidate discovery]] | Planned |
| FR-3 | 2–3 | Preference and recommendation service and credential boundary | [[Google OAuth for installed applications]], [ADR-0003](adr/0003-oauth-credential-and-trusted-identity-boundary.md), `credentials/contracts.py`, `tests/test_credential_contracts.py`, Issue [#7](https://github.com/aristoSE1/find/issues/7), PR [#8](https://github.com/aristoSE1/find/pull/8) | S2-06 implementation pending review |
| FR-4 | 3 | Engagement analysis service | SRS Sections 4.4 and 6.5 | Planned |
| FR-5 | 2–4 | Playlist planner, proposal store, write service | [[MCP tools and human confirmation]], [[YouTube playlist writes]], ADR-0001, ADR-0002, `application/playlist_writes.py`, `providers/playlist.py`, `persistence/sqlite.py`, `tests/test_playlist_write_service.py`, Issue [#5](https://github.com/aristoSE1/find/issues/5), PR [#6](https://github.com/aristoSE1/find/pull/6) | S2-05 implementation pending review |
| FR-6 | 2–3 | Quota, cache, and authorisation policies | [[YouTube quota planning]], [[Google OAuth for installed applications]], ADR-0001, [ADR-0003](adr/0003-oauth-credential-and-trusted-identity-boundary.md), `providers/quota.py`, `providers/executor.py`, `credentials/contracts.py`, Issue [#1](https://github.com/aristoSE1/find/issues/1), Issue [#7](https://github.com/aristoSE1/find/issues/7), PR [#8](https://github.com/aristoSE1/find/pull/8) | S2-03 and S2-06 implementation pending review |
| NFR-PERF | 3 | Benchmarks and bounded provider calls | Development plan | Planned |
| NFR-REL | 2–4 | Bounded retry, proposal idempotency, and recovery state | `providers/retry.py`, `application/playlist_writes.py`, `persistence/sqlite.py`, `tests/test_sqlite_persistence.py`, `tests/test_playlist_write_service.py`, [[SQLite transaction boundaries]], ADR-0002, Issue [#5](https://github.com/aristoSE1/find/issues/5), PR [#6](https://github.com/aristoSE1/find/pull/6) | S2-05 implementation pending review |
| NFR-SAFE / BR | 2–4 | Confirmation state model and guarded writes | AGENTS.md, [[MCP tools and human confirmation]], ADR-0002, `application/playlist_writes.py`, `tests/test_playlist_write_service.py`, Issue [#5](https://github.com/aristoSE1/find/issues/5), PR [#6](https://github.com/aristoSE1/find/pull/6) | S2-05 implementation pending review |
| NFR-SEC / NFR-PRIV | 1–4 | Security rules, credential adapter, redaction tests | AGENTS.md, `.gitignore`, CI, `domain/contracts.py`, `domain/errors.py`, [ADR-0003](adr/0003-oauth-credential-and-trusted-identity-boundary.md), `credentials/contracts.py`, `tests/test_credential_contracts.py`, Issue [#7](https://github.com/aristoSE1/find/issues/7), PR [#8](https://github.com/aristoSE1/find/pull/8) | S2-06 implementation pending review |
| NFR-MAINT / SE-6 | 1–3 | Package boundaries and substitutable interfaces | `src/youtube_intelligence_mcp/`, ADR-0001, `docs/architecture/mcp-server-boundary.md`, `providers/contracts.py`, #1 | S2-03 implementation pending review |
| NFR-TEST / TQ | 1–4 | Offline unit, integration, system, negative, and skill evaluation suites | `tests/`, CI, `tests/test_domain_contracts.py`, `tests/test_provider_quota_contracts.py`, ADR-0001 fake-provider strategy, #1 | S2-03 integration tests pending review |
| NFR-PORT | 1–4 | Python 3.11+ and cross-platform CI | `pyproject.toml`, CI | Foundation present |
| NFR-DOC / SE-7 | 1–4 | User and developer documentation | README, SRS | In progress |
| SB-1–SB-7 | 1–4 | PARA brain, logs, research, stage reviews | `brain/`, `brain/log.md`, `docs/stage-reviews/stage-1.md` | Stage 1 accepted; GitHub evidence pending |
| SK-1 | 1 | Brain ingestion workflow | `.agents/skills/brain-ingest/SKILL.md` | Stage 1 present |
| SK-2–SK-5 | 2–4 | Refinement, query, local check, product workflow skills | `.agents/skills/`, `docs/skill-evaluations.md`, `docs/skill-evaluations/stage-1-results.md`, `docs/skill-evaluations/s2-05-results.md`, `docs/skill-evaluations/s2-06-results.md`, `tests/test_playlist_write_service.py`, `tests/test_credential_contracts.py`, Issue [#5](https://github.com/aristoSE1/find/issues/5), PR [#6](https://github.com/aristoSE1/find/pull/6), Issue [#7](https://github.com/aristoSE1/find/issues/7), PR [#8](https://github.com/aristoSE1/find/pull/8) | S2-05 and S2-06 automated cases pending review; live OAuth deferred by dependency |
| SK-6 | 1–4 | Skill validation | Repository validator and CI | Foundation present |
| SE-1 | 1–4 | Maintained approved SRS | `output/documents/YouTube_Video_Intelligence_MCP_SRS.docx` | Baseline present |
| SE-2 / SE-3 | 2 | Architecture documents and ADRs | ADR-0001, `docs/architecture/mcp-server-boundary.md` | ADR-0001 accepted |
| SE-4 | 1–2 | Development plan and issue breakdown | `docs/development-plan.md`, `docs/stage-2-task-breakdown.md` | Design started |
| SE-5 | 1–4 | Requirement-to-evidence mapping | This file | Baseline present |
| SE-8 | 1 | Automated quality gates | `.github/workflows/ci.yml`, `tests/test_repository_structure.py`, PR #2 | Secret-scan permission regression covered |
| DR-1–DR-5 | 2–3 | SQLite schema, migrations, clearing procedures | [[SQLite transaction boundaries]], `persistence/sqlite.py`, `tests/test_sqlite_persistence.py`, `docs/architecture/persistence-data-model.md`, #3 | S2-04 implementation pending review |

