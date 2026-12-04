# Project guide

The YouTube Video Intelligence MCP Server exposes six local tools for discovery, recommendations, metadata analysis and guarded playlist creation. The [README](../README.md) is the setup entry point; the [project report](project-report.md) explains the implementation and results.

## Architecture and requirements

The [approved SRS](../output/documents/YouTube_Video_Intelligence_MCP_SRS.docx), [development plan](development-plan.md), [architecture decisions](adr/README.md) and [traceability matrix](traceability.md) connect product behavior to implementation and verification. The [brain](../brain/index.md) preserves research and design rationale. Architecture documents describe [MCP](architecture/mcp-server-boundary.md), [SQLite](architecture/persistence-data-model.md), [provider/quota contracts](architecture/provider-and-quota-contracts.md), [confirmation](architecture/playlist-confirmation-and-write-design.md) and [activity events](architecture/activity-console.md).

## Verification

| Area | Recorded evidence | Limits |
| --- | --- | --- |
| Video and channel discovery | Bounded live searches, metadata hydration, channel upload sampling and a zero-provider cache repeat. | Samples are incomplete and rankings depend on available metadata. |
| Recommendations and engagement | Populated liked-video profiles, two recommendation topics and owned playlist-item reads. | Available signals are proxies, never watch history. |
| OAuth | Windows consent and fresh-process restoration; Linux explicit refresh, clear, revoke and verified account switching. | Natural-expiry automatic refresh and native macOS behavior are not recorded live. |
| Playlist creation | One explicitly confirmed private playlist with independent item/privacy readback and replay refusal. | One item; multi-item live ordering and forced partial-write failure remain unverified live. |
| AI host | Codex host displayed a synthetic proposal, honored decline, relayed validation and resisted hostile metadata. | Host observations and real-account writes are separate runs. |
| Activity console | Production stdio tests and offline launcher, cache/refusal behavior, redaction and confirmation states. | Provider events are attempts; SDK pre-handler schema rejections and LLM reasoning are outside the feed. |

Detailed records: [Windows connection](skill-evaluations/oauth-live-connection-results.md), [live reads](skill-evaluations/live-read-smoke-results.md), [Linux release verification](skill-evaluations/linux-release-verification-results.md), [activity console](skill-evaluations/activity-console-results.md) and [offline performance](performance/offline-reference.md).

Personalized requests default to liked videos only when `max_playlists` is omitted. Supplying `max_playlists=0` also reads subscriptions and the own-playlist listing; a positive value (up to 10) permits bounded playlist-item pages. Results disclose capped or incomplete sources.

## Lifecycle and release

Read the [stage reviews](stage-reviews/stage-4-verification.md), [skill cases](skill-evaluations.md) and [project report](project-report.md). ADR-0003 and ADR-0005 were explicitly accepted by Atharva on 3 December 2026 after implementation review. The Stage 2 retrospective is reconstructed from retained design artifacts and clearly dated as such.

The regular checkout and distributable source archive require no worktree-specific path. Credentials, databases, caches, developer environments and local monitor feeds do not belong in the source archive. Final code/documentation merges and any release tag remain subject to human review.
