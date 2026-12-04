# YouTube Video Intelligence MCP Server

Project Report

Atharva, Vansh and Dev

Software Engineering Project | December 2026 | Package version 0.1.0

## Abstract

The YouTube Video Intelligence MCP Server is a local Python application that exposes discovery, recommendation, analysis and playlist tools to a Model Context Protocol client. It retrieves public or authorized metadata through official Google interfaces and computes its own deterministic ranking and analysis. An AI host interprets natural-language requests, while the server validates inputs, enforces access and quota rules, stores local state and controls account writes.

The implementation provides six tools, two read-only resources, protected Desktop OAuth and an optional local activity console. Video and channel ranking use TF-IDF, cosine similarity and documented weights. Personalized recommendations use available liked-video, subscription and playlist signals without claiming access to watch history. Playlist planning produces an immutable, expiring proposal; creation requires explicit confirmation of that exact proposal and never retries uncertain writes automatically.

The reviewed activity-console baseline passed 625 automated tests and the complete locked quality gate. Separate live records establish public and authorized reads, protected credential restoration, explicit refresh and account lifecycle operations, and one confirmed private playlist with independent readback. The report distinguishes these observations from synthetic tests and from deferred natural-expiry refresh, multi-item live ordering, real-network latency and native macOS verification. The project demonstrates that conversational orchestration can remain separate from deterministic product logic and account safety.

## 1 Introduction

### 1.1 Problem and objectives

YouTube discovery often gives users little control over why a result is recommended or whether a collection satisfies a duration constraint. A conversational assistant can make requests easier to express, but conversation alone does not provide reproducible ranking, bounded API use or reliable authorization for account changes. This project addresses those concerns through a dedicated backend with explicit interfaces and observable behavior.

The objectives are to resolve public video and channel references, return explained rankings, derive recommendations from legitimately available personal signals, analyze metadata distributions and create useful playlists under user constraints. The server must reject invalid or over-budget requests before provider activity, keep secrets out of application records and preserve a clear boundary between proposing a playlist and creating it.

### 1.2 Scope

The first release uses local stdio transport and Python 3.11 through 3.13. Official YouTube Data API v3 and Google OAuth endpoints are the only external product interfaces. Scoring and analysis execute locally. SQLite stores application state and an operating-system credential store holds OAuth material.

The product does not scrape YouTube, use an unavailable related-videos endpoint, access watch history or claim to have watched or transcribed a video. An MCP host is the conversational interface; a graphical dashboard is not required. A deterministic client harness can invoke the same backend without an LLM, and a separate activity console can display execution events during a host demonstration.

## 2 Requirements and development method

### 2.1 Requirements organization

The approved Software Requirements Specification assigns stable identifiers to functional behavior, quality, data, skills and lifecycle obligations. The identifiers are retained in issues, commits, architecture records, tests and traceability notes. The repository matrix supplies the detailed links; this report summarizes their implementation.

| Group | Main requirement | Implemented responsibility |
| --- | --- | --- |
| FR-1 | Similar videos | Canonical references, bounded search and hydration, filters, local ranking and explanations |
| FR-2 | Similar channels | ID/handle resolution, profile and upload sampling, source exclusion and deterministic ordering |
| FR-3 | Personalized recommendations | Authorization, available library signals, weighted preference scores, exclusions and partial disclosure |
| FR-4 | Engagement analysis | Channel/category counts, duration summaries, date coverage and period comparisons |
| FR-5 | Playlist planning and creation | Constraint solver, immutable proposal, explicit confirmation and recoverable write outcomes |
| FR-6 | Supporting controls | Configurable quota, cache, protected authorization, normalized failures and public access |
| NFR and BR | Quality and account safety | Separated modules, reproducible tests, redaction, least scope and single-use writes |
| DR, SB, SK and SE | Data and engineering lifecycle | Local schema, linked brain, reusable skills, design records and review evidence |

### 2.2 Delivery process

Development followed requirements and foundation, architecture and interfaces, offline implementation, and live integration stages. Feature work used separate branches, scoped acceptance criteria, fake providers, regression tests and pull requests. The locked quality command runs repository validation, lint, tests, an offline build and a bounded stdio harness. Live Google checks run separately under a declared budget.

The second brain uses a PARA organization with project, area, resource and archive notes, plus an inbox and activity log. Research notes ground decisions about metadata scoring, OAuth, SQLite, quota and confirmation. Reusable skills support source ingestion, note refinement, grounded queries, local checking and the video-to-playlist workflow. Stage retrospectives preserve what changed rather than rewriting earlier evidence as if it had always been complete.

## 3 System architecture

### 3.1 Components

![System architecture](images/system-architecture.svg)

The MCP transport registers the tools and resources, validates protocol inputs and maps safe errors. Application services own workflow order. Domain values represent references, constraints, confirmation and operational contracts. Provider adapters normalize official API responses. Scoring modules work without network or credentials. Persistence implements cache, reservation, proposal and operation repositories. The credential runtime owns consent, verified identity, protected storage and authorized requests.

This separation keeps the AI host substitutable. Codex was used for the recorded host evaluation, but the server does not depend on Codex-specific ranking or conversation state. A different compliant host can call the same tools. The server can also be exercised directly by a Python MCP client, which is how the offline stdio harness proves the product logic independently of natural-language presentation.

### 3.2 Tool and resource interface

| Interface | Input or purpose | Main result |
| --- | --- | --- |
| find_similar_videos | Video reference, limit and optional filters | Canonical public items, scores, explanations and diagnostics |
| find_similar_channels | Channel reference and limit | Canonical channel matches and explanations |
| recommend_videos | Topic, bounds and exclusions | Authorized preference ranking, source labels and partial flags |
| analyze_engagement | Supplied samples or authorized-library mode | Aggregates, source coverage, date basis and limitations |
| plan_playlist | Topic/source and duration/language/privacy constraints | Ordered items and an immutable proposal when feasible |
| create_playlist | Proposal ID, content hash and strict Boolean confirmation | Playlist URL and item outcomes after all guards pass |
| quota resource | Read-only local budget view | Aggregate reserved, attempted and remaining local units |
| proposal resource | Read-only saved proposal view | Exact pending content, expiry and state |

Successful tool responses contain data and a correlation identifier. Failures use a stable code, a plain-language cause, recovery guidance and safe details. Public titles and channel text are bounded, marked untrusted and never treated as instructions. Display URLs are generated from validated identifiers rather than copied from provider-supplied URLs.

## 4 Discovery and recommendation algorithms

### 4.1 Video similarity

The video service resolves an accepted YouTube URL or 11-character identifier before provider activity. It retrieves source metadata, searches a configured bounded candidate pool and hydrates candidate IDs in one batch of at most 50. The candidate bound is independent of the requested output limit. Source, duplicate, private, deleted, unavailable and malformed candidates are excluded or reduced to usable evidence before ranking.

Each metadata field is normalized with Unicode NFKC, case folding and deterministic tokenization. Smoothed inverse document frequency is log((N + 1) / (df + 1)) + 1. The scorer computes TF-IDF cosine similarity separately for each field and combines the scores using the documented weights below. Missing fields contribute zero evidence. Results sort by score descending and canonical ID ascending, providing a stable tie order.

| Field | Weight |
| --- | --- |
| Title | 0.35 |
| Description | 0.25 |
| Tags | 0.20 |
| Category | 0.10 |
| Channel | 0.10 |

Duration and publication-date filters use validated bounds. Language filtering uses declared default audio language, compares primary language subtags and excludes unknown evidence only when the filter is enabled. The server does not infer spoken language from a translated title or the general default-language field. Cache identity includes request-shape and filter settings so differently filtered requests cannot share an incompatible result.

### 4.2 Channel similarity

Channel references support canonical IDs, handles and accepted YouTube channel URLs. The service resolves the source, obtains public profile data and samples a bounded number of recent uploads where available. Candidates are scored by title, description, topics, categories and upload metadata with weights 0.15, 0.25, 0.20, 0.15 and 0.25 respectively.

Hidden or empty upload collections leave a channel eligible on available profile evidence. The source and duplicates are excluded, and ties sort deterministically. Resolution and sampling are included in the complete retry-aware quota plan. Handle/alias requests bypass canonical-ID caching where a canonical identity is not known before the first provider read.

### 4.3 Personalized recommendations

Authorized signals come from liked videos, subscription channels and accessible playlist items. Subscription records remain channel observations rather than being misrepresented as watched videos. Available video metadata can be hydrated in explicitly budgeted batches, while playlist-addition dates retain their distinct meaning. Missing pages or capped sources set fixed partial flags.

Personalized requests default to liked videos only when `max_playlists` is omitted. Supplying `max_playlists=0` also reads subscriptions and the own-playlist listing; a positive value (up to 10) permits bounded playlist-item pages. Results disclose capped or incomplete sources.

The local preference ranker combines content similarity (0.45), channel preference (0.20), category preference (0.15), recency (0.10) and duration preference (0.10). Recency uses an injected reference date; duration preference compares a positive candidate duration with the library median. Recency and duration adjust a qualifying result but do not qualify a result without content, channel or category evidence.

Exclusions are validated and applied before truncation. Duplicate candidates have deterministic selection and ordering. Responses disclose contributing signal categories without returning private source records. If the authorized profile has no usable signals, the service returns an explained empty result and skips public-candidate activity. A topic-only fallback within personalized recommendations remains optional future work.

## 5 Engagement analysis and playlist planning

### 5.1 Metadata analysis

Engagement analysis describes available metadata as a proxy for interest, not watch history. It reports channel and category counts and proportions, total and median duration, configured duration bands, skipped data and sample bounds. Subscription channels are reported separately from video denominators, preventing a subscription from inflating video item counts or missing-date statistics.

Time analysis uses publication date or playlist-addition date only when present, normalizes offset timestamps to UTC and reports coverage. Period comparison uses inclusive valid ranges. A zero baseline produces explicit undefined percentage guidance rather than a divide-by-zero error. Empty data is a successful empty analysis with guidance.

### 5.2 Constraint solver

Playlist planning accepts a source video or topic and constraints for target duration, maximum video duration, language, title, privacy and explicit includes/excludes. Contradictions and malformed values are rejected before provider activity. Candidate retrieval and hydration are bounded, then a local deterministic solver selects and orders eligible items. The result reports actual total duration, per-item lengths, skipped candidates, satisfaction status, warnings and estimated write cost.

Duration is a target rather than a promise that useful candidates exist. A result can be short or empty, and its warning must be shown instead of silently relaxing constraints. The solver may select short, weaker matches to approach the target; the user reviews the exact set before approving. An empty plan has no proposal to confirm.

### 5.3 Proposal and write lifecycle

A nonempty plan becomes an immutable record containing the trusted local owner, normalized constraints, ordered IDs, duration total, content hash, creation time and expiry. A changed plan requires a new identifier and confirmation. Proposal IDs use a UUID-based generator, avoiding collisions after process restart.

![Proposal lifecycle](images/proposal-lifecycle.svg)

Creation checks the strict JSON Boolean confirmation, exact ID/hash, current owner, expiry, pending state and both workflow and daily quota. A SQLite transaction claims the proposal before the first write, preventing replay. Privacy defaults to private. The service creates one playlist and inserts items in the proposed order, recording outcomes after successful responses.

Writes are not automatically retried. A failure after dispatch may have changed the account even if no usable response arrived. Such an outcome remains unknown or partial, keeps a conservative reservation and prohibits replay. Recovery must use observed state and explicit user action. Concurrent confirmation tests ensure a proven zero-dispatch loser does not retain an unjustified extra reservation.

## 6 Authorization privacy and quota

### 6.1 Desktop OAuth

Desktop consent uses a loopback-only ephemeral callback, one-use state, S256 PKCE and nonce. The listener is bound before Brave opens and enforces deadlines including stalled clients. The credential boundary validates Google's response issuer and the ID-token signature, issuer, audience, expiry, nonce and access-token hash through fixed official endpoints.

Library reads request read-only scope. Playlist writes require separate management consent; that capability covers reads, while read-only never grants writes. An authorized request is bound to the verified active session, never to an owner in MCP arguments. Refresh is lazy behind preflight. Reusing an omitted refresh token requires the same verified subject and proven scope coverage, preventing a narrow grant from being relabeled as a broader one.

Tokens are stored in a native credential backend with no plaintext fallback. A stable native-account lock prevents competing local writers. Restore and account changes rotate the opaque owner, invalidating stale requests and proposals. Local clear and remote revoke are separate operations; a failed remote revocation preserves recoverable local state. ADR-0003 was explicitly accepted on 3 December 2026 after independent review.

### 6.2 Local state and shared budget

SQLite schema version 2 stores normalized public cache entries, legacy quota observations, durable workflow reservations, immutable proposals and operation state. Versioned migration is transactional and rollback-tested. Expired cache lookup is read-only; maintenance is separate. Credentials and raw access tokens are excluded from the schema.

Fresh public cache hits make no provider call or ledger mutation. Misses reserve the complete bounded workflow and retry allowance atomically before activity. Every attempt records configured cost. Known success settles attempted units; pending or ambiguous work remains conservatively reserved across restart. Authorized payloads are not placed in the public cache.

Public and authorized operations share a UTC daily ledger. The legacy resource key public_reads remains for compatibility even when the summary includes coordinated authorized reads and writes. CLI values are configurable local safety units, not measurements of the Google project's actual quota allocation. ADR-0005, covering shared accounting, was explicitly accepted on 3 December 2026.

### 6.3 Execution transparency

The optional activity feed emits actual handler, cache, quota, provider-attempt and terminal events through an injected operational port. A separate plain console groups them by correlation identifier. A proposal event says waiting for confirmation; successful creation is a separate completed result.

Only allowlisted labels and bounded numbers enter the local JSONL feed. Raw parameters, URLs, owner/proposal/entity IDs, titles, exceptions, credentials and private-library records are excluded. The viewer revalidates log contents before printing, including protection from terminal control sequences. Runtime monitoring failure cannot change an account operation or its result. The feed is an execution aid, not a signed audit trail, provider-success guarantee or display of LLM reasoning.

## 7 Verification and results

### 7.1 Automated testing

The activity-console baseline at commit 079038e passed 625 tests, repository validation, Ruff, package build and the bounded offline stdio harness. Exact-commit GitHub CI passed quality jobs on Python 3.11, 3.12 and 3.13 plus secret scanning. Tests substitute clocks, stores, identity verification, credential backends and HTTP adapters, so CI does not require Google credentials or account access.

| Test area | Important cases |
| --- | --- |
| References and schemas | Invalid URLs, identifiers, Boolean coercion, numeric/date bounds and conflicting constraints |
| Ranking and projection | Missing fields, source/duplicate exclusion, stable ties, audio language, hydration identity and oversized search responses |
| Quota and persistence | Whole-plan retries, zero-call refusal, cache identity/expiry, atomic reservations, restart conservation and failed migration rollback |
| Authorization | State/issuer/nonce/signature checks, callback deadlines, scope coverage, active-owner lifecycle, fixed-host HTTP and protected-store failures |
| Writes | Matching confirmation, expiry, owner mismatch, replay, ambiguous response identity, checkpoint recovery and concurrent confirmation |
| MCP and monitor | Production-client calls, protocol isolation, partial disclosure, safe error labels, log redaction and cache/refusal event counts |

Confirmed defects received regressions. Significant examples include strict-Boolean confirmation, retry undercounting, daily-ledger bypass, incomplete metadata hydration, callback issuer handling, the native Windows Unicode credential contract and candidate-pool/output-limit coupling. Failed or unavailable checks were recorded as such until corrected and rerun.

### 7.2 Separate live observations

Windows records establish operator consent, protected storage and restoration in fresh processes, public channel/video discovery, empty and populated authorized analysis, recommendations for two topics and a repeat served from cache with zero provider calls. The bounded run retained 536 settled local units and zero pending reservations under its 1,000-unit policy. No account write was performed in that read-only record.

Linux follow-up evidence at 6fe8c8c records channel upload sampling, owned playlist-item reads, explicit refresh, local clear, remote revoke and switching between two consented accounts. A separately confirmed private playlist containing one proposed item was created and independently checked for privacy, identity and position. Replay returned proposal_consumed. This establishes a one-item write, not live multi-item ordering or a forced partial failure.

The Codex MCP host separately displayed a synthetic two-item proposal with duration, privacy, quota and expiry. It honored decline, relayed invalid-input guidance and disregarded instructions embedded in untrusted metadata. These host observations complement server tests rather than being inferred from them.

### 7.3 Performance evidence

Recorded Windows synthetic measurements evaluated 500 in-memory planner candidates in 0.000855 seconds. Twenty-five warm in-process MCP cache calls returning 25 results had a nearest-rank p95 of 0.001281 seconds with zero extra provider calls or ledger writes. These satisfy the recorded local reference objectives of one second for planning and two seconds for warm reads. They do not establish a real Google-network p95 or a deployment guarantee.

## 8 Installation and demonstration

### 8.1 Offline operation

The repository is runnable from a regular clone. uv 0.13.4 and the committed lockfile provide reproducible Python 3.11–3.13 environments. Run uv sync with the locked Python selection, then the quality command or scripts/mcp_harness.py. The harness exercises six tools, proposal resources, a confirmed fake creation and replay refusal. The expected replay error is part of the test when the command exits successfully.

On Windows, demo.cmd starts the offline activity rehearsal. Alternatively, scripts/activity_demo.py with --open-console opens the separate viewer. This rehearsal performs discovery, demonstrates a cache hit and saves a synthetic proposal without a real account write. The AI host and the same backend can then be demonstrated together with the feed enabled.

### 8.2 Live operation

Enable YouTube Data API v3, create a Desktop OAuth client and keep the downloaded client configuration outside Git. A public key is supplied privately to the host's environment. Stop the server before explicit consent commands; only one credential runtime may hold the native-account lock. Start the MCP host with live adapters, client-file path, agreed read/daily/write budgets and an optional local activity path.

The user supplies a source, reviews explained discovery and requests a plan. The host shows the exact ordered items, total, privacy, warnings, write estimate, expiry and proposal ID. Only a fresh explicit approval permits creation. The final response includes the playlist URL and item outcomes, which can be checked in YouTube. Reauthorization or process restoration requires a new proposal.

### 8.3 Maintenance

Stop the server before clearing local authorization or application state. Native credential clearing and Google revocation are distinct from SQLite cleanup. Selective application scopes cover cache, authorized-library records, quota, proposals and operation state. Clearing quota or recovery records destroys local evidence and must not be used to bypass a refusal. Credentials, databases, activity feeds, virtual environments and worktrees are excluded from the distributed source archive.

## 9 Limitations and future work

The system ranks a bounded corpus using available metadata; scores are relative to that corpus and are not calibrated measures of content quality. Sparse text, unknown duration/language and provider changes affect the result. Recommendations reflect partial authorized signals rather than complete behavior. Target-duration planning can select weaker short clips, so a human review remains useful even when mechanical constraints are satisfied.

The recorded evidence does not cover natural-expiry automatic refresh, multiple live insertions in order, forced live partial-write failure, real-network p95 or native macOS behavior. Synthetic tests cover many corresponding failure paths but do not convert them into live observations. An optional topic fallback for an empty personalized profile, a graphical client and a future HTTP transport are not part of the first release.

Future improvements can evaluate relevance with a documented dataset, introduce a minimum-relevance or minimum-length policy in the planner, refine batching under measured provider budgets and extend platform/live tests. These changes should retain substitutable scoring/provider interfaces and exact-confirmation safeguards rather than altering the account boundary through conversation alone.

## 10 Conclusion

The project implements an MCP backend whose discovery, recommendation, analysis, quota and write behavior is defined in code and exercised independently of an AI host. Local ranking and explicit data provenance make results explainable, while protected authorization and immutable proposals make account changes reviewable and single-use. Reproducible offline testing, scoped live verification and a separate activity console provide complementary evidence of the implementation and its limits.

## References

1. Approved Software Requirements Specification. output/documents/YouTube_Video_Intelligence_MCP_SRS.docx. Version 1.0, 10 November 2026.
2. Architecture decisions ADR-0001 through ADR-0005. docs/adr/README.md. OAuth and shared-quota decisions accepted 3 December 2026.
3. Requirement implementation and evidence. docs/traceability.md; docs/architecture/mcp-tool-resource-contract.md.
4. Windows OAuth and read evidence. docs/skill-evaluations/oauth-live-connection-results.md; live-read-smoke-results.md.
5. Linux lifecycle, guarded write and host evidence. docs/skill-evaluations/linux-release-verification-results.md. Issue 51 and PR 52.
6. Activity console verification. docs/skill-evaluations/activity-console-results.md. Issue 55 and PR 56.
7. Offline performance reference. docs/performance/offline-reference.md; scripts/benchmark.py.
8. Google. YouTube Data API v3 reference. https://developers.google.com/youtube/v3/docs
9. Google. OAuth 2.0 for mobile and desktop apps. https://developers.google.com/identity/protocols/oauth2/native-app
10. Model Context Protocol. Protocol and SDK documentation. https://modelcontextprotocol.io/
