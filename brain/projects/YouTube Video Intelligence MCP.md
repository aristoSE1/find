---
type: project
status: active
owners: [Atharva, Vansh, Dev]
created: 2026-11-11
---

# YouTube Video Intelligence MCP

The project provides explainable YouTube discovery, recommendation, analysis, and guarded playlist creation through an MCP server and the official YouTube Data API.

## Current implementation

The six MCP tools, protected OAuth, metadata ranking, shared quota ledger, immutable proposals and local activity console are implemented. Scoped Windows/Linux live results are linked in [[Linux release verification]] and the [project guide](../../docs/project-guide.md). Atharva accepted ADR-0003 and ADR-0005 on 3 December 2026. The report and ordinary checkout describe the product without worktree-specific operating paths.

The dated sessions below are historical records; their earlier pending items do not override current implementation or evidence limits.

## Stage 1

The active work establishes the SRS, PARA brain, research baseline, agent rules, repository skeleton, lifecycle documents, and CI skeleton. See [[Research index]], [[Security and privacy]], and [[Stage 1 review]].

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


## 2026-11-22 channel scorer session

Vansh and Codex selected Issue #21 to implement the offline FR-2 channel scoring core. The SRS requires profile and bounded-upload metadata. The implementation reuses the video TF-IDF and cosine engine with channel-specific fields and fixed explanation labels. The initial weights are a reviewable implementation decision. The locked quality gate passed with 139 tests on Linux and Python 3.11.17. Candidate retrieval, canonical channel validation, URLs, and MCP integration remain future work. Relevant research: [[TF-IDF for metadata similarity]] and [[Cosine similarity and deterministic ranking]].

The follow-up on PR #22 connects canonical channel resolution, public candidate discovery, upload sampling and scoring to the existing MCP tool. One synthetic stdio call exercises the same orchestration as the opt-in public API adapter. Per-request quota preflight reserves the worst-case number of reads before source resolution. Live Google verification remains pending.

## 2026-11-23 S3-04 public-read operations

The FR-1 and FR-2 public-read paths now use an application-owned coordinator for
normalized local cache entries, conservative UTC daily quota reservations, and
allowlisted diagnostics. Cache hits make no provider call and do not mutate the
ledger; budget rejection makes no provider, retry, cache, or ledger change.
Expired lookup is read-only, and failure retains the reservation because remote
cost can be uncertain. The local quota resource reports only safe aggregates.
The implementation follows the Control-approved ADR-0004 decision, whose
repository record is still pending at the implementation base. See [[YouTube quota planning]],
[[SQLite transaction boundaries]], and [[Security and privacy]].
## 2026-11-23 FR-3 corrective session

Issue [#30](https://github.com/aristoSE1/find/issues/30) corrects the offline recommendation integration from Issue #24 / PR #29. The recommendation service now requires authorization before one complete preflight of its authorized-library and public-candidate reads, routes both reads through the bounded retry executor, deduplicates canonical candidate IDs, and exposes only IDs, scores, and fixed labels. Provider rate-limit guidance remains normalized as a safe retry-after value.

Deferred decisions: FR-3.3 needs agreed channel/category/recency/duration weights; FR-3.4 needs an approved safe signal-category disclosure contract; the exclusion-filter portion of FR-3.5 needs an input contract; and FR-3.6 needs an agreed explanation or public-only fallback contract. Until then, empty or malformed history returns an empty result without a public-candidate read. This work must not overlap Issue #27 planner integration. See [[Google OAuth for installed applications]], [[YouTube quota planning]], and [[Security and privacy]].

## 2026-11-22 playlist planner session

**Model:** Claude Opus 5.5

Dev and Claude took Issue #25 to build the offline FR-5 constraint planner as new files only. That avoids `transport/server.py` and the discovery code, which have unmerged work in progress. The planner validates and normalises constraints, rejects contradictions with the failing field, and selects candidates deterministically by relevance, duration and ID within the target total. It reports skip counts, constraint status, warnings and configured write quota. An ISO 8601 parser converts YouTube durations. Live and upcoming `P0D` videos count as unknown length, a gap found during self-review and fixed test-first. Language is reported as unverified because `VideoMetadata` has no language field.

What worked: test-first development, plus nine deliberate code mutations, each caught by the suite. What remains: wiring `plan_playlist` to this planner, candidate discovery and the configured quota budget, after the team agrees the interface on Issue #25. Relevant research: [[YouTube playlist writes]] and [[YouTube quota planning]].

Vansh reviewed `823e4d9` and reproduced six defects:
- conflicting duplicate records made the result depend on input order
- `dataclasses.replace` bypassed the constraint checks
- short non-canonical IDs were accepted
- language tags were validated loosely and malformed candidate tags could crash or falsely match
- a derived title could exceed 150 characters
- oversized or non-ASCII duration digits escaped as raw errors

Each was reproduced, covered by a failing regression test and then fixed. Mutation checks confirmed the new tests catch each defect. One mutation, a malformed candidate language being trusted, survived the first suite and needed a focused test. The 90% fill rule and the empty-plan language and quota semantics remain team decisions.

## 2026-11-23 public-read cache and quota decision

ADR-0004 accepts an application-owned public-read coordinator for the existing FR-1 and FR-2 paths. It keys only typed public projections by namespace, canonical ID, and representation version; uses an injected UTC clock, a 15-minute configurable default TTL, and a configurable 100-unit local daily budget; and retains pending or unknown work conservatively after a reserved workflow is interrupted. Expired lookup is read-only, and a rejected over-budget request makes no provider, retry, cache, or ledger effect.

The quota resource and per-tool diagnostic use an allowlist rather than raw provider data, request input, exception text, OAuth material, or token-shaped values. The design keeps transport, application coordination, provider attempts, SQLite repositories, and scoring separate. Implementation is deferred to the S3-04 issue; no Google, OAuth, or playlist work is included. See [ADR-0004](../../docs/adr/0004-public-read-cache-quota-and-diagnostics.md), [the focused design](../../docs/architecture/public-read-cache-quota-diagnostics.md), [[YouTube quota planning]], [[SQLite transaction boundaries]], [[MCP resources and stable URIs]], and [[Security and privacy]].

## Offline playlist planner merge and follow-up

PR #26 merged as `2799c15` and closed Issue #25 for the offline FR-5.1–FR-5.3 core. Issue #28 fixes the remaining constraint construction gap: the planner stores trimmed video IDs before it checks inclusion and exclusion overlap, and trims user language input before validating its supported syntax. The fill threshold and empty-plan semantics remain team decisions for the MCP integration in Issue #27.

## 2026-11-26 plan_playlist MCP wiring session

**Model:** Claude Opus 5.5

Dev and Claude took Issue #27 to connect the offline planner to the `plan_playlist` MCP tool. No team member answered the interface questions, so Dev directed the work to proceed with the recommended defaults, recorded on the issue. The tool now takes constraints and a source video, runs the existing discovery path, plans with the merged planner, preflights the write against a configured budget and stores a proposal with its real total duration. An empty plan succeeds without a stored proposal. One additive field on the discovery result exposes the already-projected candidate metadata, because similarity matches carry no durations.

What worked: tests first, then deliberate code breaks. Four of five were caught; the fifth guarded a case discovery already excludes. Remaining: topic-only search, a language field on `VideoMetadata` and live verification. See [[MCP tools and human confirmation]] and [[YouTube quota planning]].

## Offline engagement analysis Phase 1

[Issue #33](https://github.com/aristoSE1/find/issues/33) implements FR-4.1, FR-4.2 and FR-4.6 over explicitly supplied metadata and lays the groundwork for FR-4.5. Each metric uses the available fields independently, and counts describe sample observations rather than distinct videos or watch history. The [offline engagement contract](../../docs/architecture/offline-engagement-analysis.md) records the denominators, skip rules and duration bands. Phase 2 adds trends, time basis and period comparison.

## 2026-11-26 SK-5.5 video-to-playlist evaluation

**Model:** Claude Opus 5.5

Dev and Claude ran the recorded SK-5.5 evaluation offline against `main` at `42b11ae`. A new MCP-level suite drives discovery, planning, the proposal resource and creation for six cases: happy path, refusal, invalid input, expired confirmation, insufficient quota and prompt injection. All six pass server-side, and deliberate breaks of confirmation, insert order and the write budget are each caught. Expiry is enforced twice, in the write service and in the SQLite claim.

What failed: the evaluation found that the MCP SDK converts a string `confirmed: "true"` to `True` before the server's Boolean check, so the strict-Boolean contract is not enforced. Metadata cannot set tool arguments, so injection still cannot confirm a write. The gap is pinned by a strict expected-failure test pending a reviewed dependency change. Host-observed display and refusal behaviour were not run and are recorded as blocked. See [[MCP tools and human confirmation]] and [[Security and privacy]].

## Offline engagement analysis Phase 2

[Issue #36](https://github.com/aristoSE1/find/issues/36) adds monthly observation counts, date coverage and period comparisons for FR-4.3–4.5. Callers select publication or playlist-addition dates. Offset timestamps use UTC, comparisons use inclusive endpoints, and zero baselines produce an undefined percentage with guidance. Existing source and skip counts keep their Phase 1 meaning. See the [offline engagement contract](../../docs/architecture/offline-engagement-analysis.md).

## FR-1.5 similar-video filters

The similarity tool accepts inclusive duration and publication dates. Filtered requests search the configured candidate pool and preserve similarity scores and tie-breaking before applying the final limit. Missing metadata excludes candidates only for active filters. Language filtering awaits a declared language field in the video provider projection. See the [MCP tool contract](../../docs/architecture/mcp-tool-resource-contract.md).

## 2026-11-26 FR-3 preference-signal session

**Model:** Claude Opus 5.5

Dev and Claude implemented the offline FR-3.3 to FR-3.6 behaviour deferred from Issue #30. Recommendations now combine content similarity (0.45, TF-IDF cosine against pooled library text) with channel (0.20), category (0.15), recency (0.10, linear over 365 days from an injected reference date) and duration-preference (0.10, ratio to the library median) signals. Each item explains its signals and contributing library categories with fixed labels only. Optional video and channel exclusions are validated before any provider call and applied before the limit. A library with no usable signals returns a successful empty result with a reason code and no public-candidate read. The data is supplied library metadata, not watch history.

What worked: tests first, then eleven deliberate code breaks, all caught after one mutation was corrected to genuinely move the exclusion after the limit. Output changed: scores moved from raw overlap counts to 0–1 and `library_preference_match` became per-signal labels. Remaining: the topic-only public fallback, and live OAuth verification. See [[TF-IDF for metadata similarity]], [[Google OAuth for installed applications]] and [[Security and privacy]].

## Offline FR-6 provider audit

The [offline provider audit](../../docs/architecture/offline-provider-audit.md) found that similarity and playlist discovery reserved only first attempts while the executor could retry. Quota reservation now covers allowed retries centrally, and channel discovery applies the same bounded retry policy within its call budget. SQLite cache storage already supports expiry. Provider integration still needs public cache hit accounting and diagnostics. See [[YouTube quota planning]].

## 2026-11-26 FR-4 engagement MCP session

**Model:** Claude Opus 5.5

Dev and Claude wired the offline engagement engine from Issues #33 and #36 into the `analyze_engagement` MCP tool. The tool now accepts supplied source samples, an optional `published_at` or `playlist_added_at` basis, inclusive baseline and comparison periods, and duration cutoffs. These are validated at the boundary with field-specific errors, while every aggregation rule stays in the engine. The data is supplied library metadata, not watch history, and the tool makes no provider call.

Compatibility: no repository code called the old `video_id` input, but no contract change was approved, so `video_id` alone still returns the unchanged synthetic placeholder and is mutually exclusive with `samples`. What worked: tests first through the in-memory client, a stdio case, and eight deliberate boundary breaks, all caught. Remaining: real authorized library reads and OAuth, and a team decision to retire `video_id`. See [[Security and privacy]].

## Strict playlist confirmation

The follow-up to PR #38 enforces a strict JSON Boolean at the MCP input boundary. Offline tests verify that malformed confirmations leave the proposal pending and make zero writes. Host-side evaluation remains open. See [[MCP tools and human confirmation]].

## 2026-12-03 activity monitor

A local opt-in activity feed supports NFR-OBS-1/SEC-5 through an injected event port. Only allowlisted labels/counts are persisted; it is an execution aid, not LLM reasoning or signed proof. Monitoring cannot change quota or confirmation decisions. See [console design](../../docs/architecture/activity-console.md) and [[Security and privacy]]. Human review is required before merge.

## 2026-12-03 project documentation

The README, project report, 102-requirement traceability matrix and reconstructed Stage 2 retrospective consolidate the implementation and its evidence. ADR-0003/0005 acceptance records the explicit owner decision. The activity console supports transparent execution without exposing private payloads. See [[Security and privacy]], [[YouTube quota planning]] and [project report](../../docs/project-report.md).
