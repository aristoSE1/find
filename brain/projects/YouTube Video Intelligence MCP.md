---
type: project
status: active
owners: [Atharva, Vansh, Dev]
created: 2026-11-11
---

# YouTube Video Intelligence MCP

The project provides explainable YouTube discovery, recommendation, analysis, and guarded playlist creation through an MCP server and the official YouTube Data API.

## Stage 1

Stage 1 established the SRS, PARA brain, research baseline, agent rules, repository skeleton, lifecycle documents, and CI skeleton. Stage 2 architecture and interface evidence is recorded in [[Stage 2 review]]. See [[Research index]], [[Security and privacy]], and [[Stage 1 review]].

## Requirement focus

SB-1 through SB-7, SE-1, SE-4, SE-5, SE-8, SK-1, and SK-6.

## S2-05 design session

**Model:** gpt-5.6-terra (medium effort)

**Scope:** [Issue #5](https://github.com/aristoSE1/find/issues/5), “S2-05: Design immutable playlist confirmation and recoverable write workflow”
**Delivery:** [PR #6](https://github.com/aristoSE1/find/pull/6), `codex/05-mcp-and-playlist-workflow`

Issue #5 implements the confirmation and playlist-write design for FR-5.1 through FR-5.8, NFR-SAFE-1 through NFR-SAFE-3, NFR-REL-2, and BR-1 through BR-4.

### Decisions

- Persist an immutable proposal with its content hash, owner context, expiry, ordered canonical video IDs, and outcome state; consume it atomically only after its exact, explicit, current confirmation, trusted authenticated owner check, and whole-workflow quota preflight.
- Keep authorization out of the MCP confirmation payload. `AuthenticatedOwnerContext` is injected by the credential boundary, which S2-06 must bind to the active authorized session.
- Default a missing privacy value to `private`; accept only normalized playlist-write commands at the provider boundary.
- Never retry or automatically reconcile an uncertain write. Checkpoint every successful remote response before the next operation; persist structured partial outcomes and require a new proposal for recovery.
- Treat titles, descriptions, tags, comments, channel text, and provider responses as untrusted data. They cannot determine confirmation, command construction, or recovery. This is recorded in [ADR-0002](../../docs/adr/0002-playlist-confirmation-and-recovery.md).

### Evidence and checks

- Architecture: [playlist confirmation and write design](../../docs/architecture/playlist-confirmation-and-write-design.md) and [ADR-0002](../../docs/adr/0002-playlist-confirmation-and-recovery.md).
- Offline tests: [`tests/test_playlist_write_service.py`](../../tests/test_playlist_write_service.py), including the S2-05 hostile provider-metadata case that proves a prompt-injection string cannot bypass current matching confirmation or trigger a provider write.
- Skill-evaluation record: [S2-05 results](../../docs/skill-evaluations/s2-05-results.md). The component-level guarded-write case passes; the end-to-end `video-to-playlist` tool case remains deferred until S2-07 supplies MCP tool wiring.
- Repository validation, Ruff, Pytest, and the no-isolation package build passed locally; PR #6 CI passed its Python 3.11–3.13 quality and secret-scan jobs. The isolated build remains environment-blocked because dependency downloads are unavailable.

See [[MCP tools and human confirmation]], [[YouTube playlist writes]], [[YouTube quota planning]], [[SQLite transaction boundaries]], and [[Security and privacy]].

## S2-07 MCP contract and stdio composition

**Source:** [Issue #9](https://github.com/aristoSE1/find/issues/9), [MCP Python SDK server documentation](https://py.sdk.modelcontextprotocol.io/), and the repository's approved SRS.

The local composition root now registers six structured tools and two read-only resources over stdio. Provider, ranker, quota, clock, persistence, owner context, correlation IDs, and playlist-write provider are injected through `MCPDependencies`; the default provider is deterministic and synthetic. Tool failures use stable domain error codes and correlation IDs, while proposal creation and playlist writes continue to enforce immutable hashes, expiry, single-use state, quota preflight, and explicit confirmation. The in-memory client tests and stdio harness remain offline; live Google and OAuth adapters are deferred to later stages.

**Project implication:** S2-07 closes the MCP transport contract needed to exercise discovery, recommendation, engagement, quota, and guarded playlist workflows without making provider calls. Captured normal-CMD Python 3.11 evidence confirms repository validation, Ruff, all 69 pytest tests, the normal package build, and the stdio harness pass. The managed sandbox can still time out during event-loop startup; bounded watchdogs retain that diagnostic context without making it a release blocker. The successful build emitted only a future setuptools license-deprecation warning, which is non-blocking.

See [[MCP tools and human confirmation]] and [[MCP resources and stable URIs]].

## Stage 2 delivery ledger

The consolidated review in [[Stage 2 review]] is the source of truth for S2-01
through S2-07. S2-01 and S2-02 have implementation evidence but no historical
GitHub issue or pull request; S2-03 and S2-04 have merged PRs #2 and #4; S2-05,
S2-06, and S2-07 have Issues #5, #7, and #9 with PRs #6, #8, and #10. The
merged environment contract is recorded in Issue #13 / PR #14. Live
Google/OAuth activity, account testing, and later Stage 3 work are not
represented as completed here.

