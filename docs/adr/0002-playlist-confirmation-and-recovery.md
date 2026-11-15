# ADR-0002: Playlist confirmation and recovery state

- Status: Accepted
- Date: 2026-11-15
- Requirements: FR-5.1, FR-5.2, FR-5.3, FR-5.4, FR-5.5, FR-5.6, FR-5.7, FR-5.8, NFR-SAFE-1, NFR-SAFE-2, NFR-SAFE-3, NFR-REL-2, BR-1, BR-2, BR-3, BR-4, SE-2, SE-3, SE-5, TQ-2, TQ-4, TQ-6

## Context

Playlist creation is a high-impact, multi-step write. The SRS requires each write to be tied to the exact proposal the user has currently and explicitly confirmed. It also requires safe recovery from failures after a playlist or individual items may already have been created.

## Decision

Persist a complete immutable proposal with a content hash and short configurable expiry. A public create command contains only the proposal ID, content hash, and explicit Boolean confirmation. The write service receives `AuthenticatedOwnerContext` from the authenticated session and credential boundary; S2-06 must construct it from active authorization rather than MCP input. The service checks the confirmation, trusted owner, expiry, pending state, and quota estimate before its first provider call. The persistence adapter atomically moves the proposal from `pending` to `in_progress` immediately before the first write, making it single-use across concurrent requests.

The provider boundary has separate normalized commands for playlist creation and item insertion. The service preflights one configured playlist-create operation plus one configured item-insert operation for every ordered video. It does not retry writes. Immediately after each successful remote response it checkpoints the structured outcome, so a process interruption preserves known playlist and item identifiers while the proposal remains consumed. A stopped operation becomes `partial_failed` when its failure is observed; an interruption remains `in_progress` with its checkpoint, and both states prohibit replay. The service defaults an omitted privacy setting to `private`.

## Consequences

The confirmation check is independent of MCP host presentation. Host visibility remains important, while server enforcement remains the authority. A network or transient provider error can leave a remote write in an unknown state, so automatic replay would risk duplicates and is prohibited. The future Google adapter must map `youtubeSignupRequired` to the dedicated domain failure and must never pass raw responses beyond the provider boundary.

## Evidence

- [[MCP tools and human confirmation]] supports a narrow confirmation contract enforced by the server.
- [[YouTube playlist writes]] supports separate playlist and item writes with persisted per-item outcomes.
- [[YouTube quota planning]] supports complete workflow preflight before provider activity.
- [[SQLite transaction boundaries]] supports atomic state transitions around external-write recovery.
