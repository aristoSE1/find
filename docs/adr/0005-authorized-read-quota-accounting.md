> Review checkpoint (3 December 2026): implementation and scoped live verification are merged in PR #48/#50/#52. Status remains Proposed until explicit human ratification; implementation evidence is not silently treated as design approval. See [TA review guide](../ta-review-guide.md).

# ADR-0005: Shared durable quota accounting for authorized workflows

Status: Proposed for human review with the authorized MCP integration.

Requirements: FR-3, FR-4, FR-6.1/6.2, NFR-OBS-1, NFR-PRIV-1,
NFR-SEC-5, TQ-1/2/3/6/8 and SE-6.

## Context

ADR-0004 introduced a durable daily ledger for public discovery. Recommendations
combine authorized library reads with public search and hydration; routing the
combined workflow directly through the per-call executor bypasses that ledger.
Separate budgets would permit repeated recommendations to bypass the configured
daily limit. See distilled evidence [[YouTube quota planning]] and
[[Security and privacy]].

## Decision

Reuse the coordinator's atomic reservation and attempt accounting with cache
explicitly disabled for authorized recommendation and engagement workflows. Validate
inputs and require authorization first. Reserve the entire bounded authorized and
public operation plan, multiplied by the executor's retry limit, before any provider
activity. Record every attempted authorized or public operation in the same UTC
daily window. Settle actual attempted costs; ambiguous failures remain reserved.

Only fixed workflow labels and quota amounts enter the ledger. No owner, query,
library metadata, response, token or authorized cache entry is persisted. Returned
aggregates and fixed partial flags remain local MCP data. The existing
`public_reads` resource key is retained for compatibility; its budget now covers
all reads routed through these coordinated workflows. Confirmed playlist writes
use the same daily window and budget: `PlaylistWriteService.prepare` checks owner,
hash, expiry, status, exact confirmation and the entire write estimate without
mutation; only then is the daily reservation made. Each dispatched write is recorded
once, never retried, and ambiguous outcomes remain conservatively reserved. There
is no public cache entry for writes. `--daily-budget` is the preferred CLI spelling;
`--daily-read-budget` remains an alias and the resource key remains compatible.
This is a configurable
local conservation policy, not Google's quota allocation or search-bucket model.

Proposal planning uses public reads and binds a trusted session before those reads;
it does not require a private-library scope. Actual playlist creation still requires
the write capability, matching immutable proposal and explicit strict confirmation.
Proposal IDs use an injectable UUID-based generator to avoid restart collisions.

## Alternatives and consequences

Independent per-call budgets were rejected because they allow daily-limit bypass.
Caching authorized results in the public cache was rejected for privacy. The
shared reservation is conservative when a source is empty and later reads are
unneeded; settlement releases unused allowance after a known success. Every
authorized provider attempt consumes configured units, including retries.

## Evidence

`tests/test_authorized_mcp.py` covers zero/near-limit refusals with no HTTP or
ledger mutation, matching diagnostic correlation, actual retry consumption and
absence of authorized cache entries. `tests/test_plan_playlist_mcp.py` covers
proposal IDs across a real SQLite composition restart. Real OAuth and live
Google/host verification remain separate release dependencies.
