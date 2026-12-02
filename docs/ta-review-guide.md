# TA review guide â€” 3 December 2026

Tracking: [Issue #53](https://github.com/aristoSE1/find/issues/53).

Baseline: main at `46a0dc3`, including [PR #50](https://github.com/aristoSE1/find/pull/50) and [PR #52](https://github.com/aristoSE1/find/pull/52). This guide reconciles recorded evidence; it does not claim new live tests or final submission approval.

## Suggested review order

1. [Approved SRS](../output/documents/YouTube_Video_Intelligence_MCP_SRS.docx), [development plan](development-plan.md) and [traceability](traceability.md).
2. [Architecture decisions](adr/README.md), [MCP tool/resource contract](architecture/mcp-tool-resource-contract.md) and [brain index](../brain/index.md).
3. [Setup and authorization](../README.md), [demo procedure](demo.md), and [offline performance evidence](performance/offline-reference.md).
4. [Windows connection evidence](skill-evaluations/oauth-live-connection-results.md), [live read evidence](skill-evaluations/live-read-smoke-results.md), and [Linux release verification](skill-evaluations/linux-release-verification-results.md).
5. [Stage 3 review](stage-reviews/stage-3-release-candidate.md), [Stage 4 review](stage-reviews/stage-4-verification.md), [skill cases](skill-evaluations.md), CI and merged PR history.

## What is implemented and demonstrated

| Area | Evidence and limits |
| --- | --- |
| FR-1/FR-2 | Video/channel discovery, filters, hydration, deterministic ranking, canonical presentation and bounded caching. Windows read evidence and Linux upload-sampling evidence are linked above. |
| FR-3/FR-4 | Authorized liked/subscription/playlist sources, hydrated recommendations and engagement with source/partial/date disclosure. No watch-history claim. Populated live reads and owned playlist-item reads are recorded. |
| FR-5 | Source/topic planning, immutable expiring proposal, strict Boolean confirmation, owner/hash checks, replay refusal and recovery state. Linux evidence records one confirmed private playlist with one item and independent readback; it does not prove live multi-item ordering or forced partial failure. |
| FR-6 | Shared durable quota, retry preflight, protected OAuth and account binding. Live explicit refresh, restore, clear, revoke and account switch are recorded; natural-expiry automatic refresh is deferred. |
| Host behavior | Codex CLI MCP host displayed a synthetic proposal, honored decline, relayed validation and resisted hostile metadata. Live account writes and synthetic host observations are separate evidence. |
| Quality | The latest merged evidence reports 619 offline tests and the locked quality gate passing on Windows/Linux. Counts are dated evidence, not a substitute for rerunning the final submission revision. |

## Remaining decisions and evidence

- ADR-0003 and ADR-0005 still say Proposed. Implementation/review and live evidence exist, but a human must explicitly ratify or reject the designs; this audit does not invent approval.
- Stage 2 has architecture artifacts but no standalone retrospective in `docs/stage-reviews/`. Reconstruct it from reviewed artifacts with a human reviewer, rather than pretending a contemporaneous review occurred.
- Run and record final-stage brain-ingest/refine/query and local-check evaluations; the SK-5 host record does not establish all other skill cases.
- Complete the final higher-model audit, human review and reproducible viva rehearsal on a frozen revision. Check original professor instructions against the deliverables: the approved SRS is present, but the original Project Statement/AI-Assisted SDLC source documents were not identified in this checkout.
- Deferred coverage: natural-expiry refresh, live multi-item order, live partial-write failure, network p95 and native macOS verification. Offline coverage must not be presented as these live observations.

## Demonstration interface decision

The product is a stdio MCP server. A custom UI is optional; a protocol-capable client can demonstrate it without ChatGPT. The existing `scripts/mcp_harness.py` is a deterministic runnable demonstration; Codex CLI host evidence is already recorded.

For a visual viva interface, use a small local desktop client around the actual MCP stdio connection: discovery results, engagement summary, proposal preview and a separate explicit Confirm action. Keep OAuth/tokens in the existing backend, render external text as text, and preserve proposal ID/hash/expiry and replay checks. Avoid a new remotely hosted backend or an independent ranking/write implementation. Build only after documentation review and final audit time are reserved. This is a recommendation, not an implemented UI or a change to the approved SRS.
