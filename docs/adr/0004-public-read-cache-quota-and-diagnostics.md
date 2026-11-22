# ADR-0004: Public-read cache, daily quota ledger, and safe diagnostics

- Status: Accepted
- Date: 2026-11-23
- Requirements: FR-6.1, FR-6.2, FR-6.3, DR-1, DR-2, NFR-OBS-1, NFR-SEC-5, NFR-MAINT-1, NFR-TEST-1, TQ-1, TQ-2, TQ-6, TQ-8, SE-6

## Context

FR-1 and FR-2 make bounded public reads, but their configurable preflight has no durable daily window, cache coordination, or safe per-tool diagnostic contract. SQLite already has cache and quota-observation tables, but an expired-cache lookup deletes the record while reading it. That mutation is incompatible with a refusal path that must make no cache or ledger change. The current resource reports a static configured budget rather than observed safe local state.

Public provider metadata is untrusted. Cache keys, persisted values, diagnostics, and resource views must consequently exclude raw provider payloads, user-provided URLs, unbounded query text, authorization data, secrets, and exception representations. The design must remain deterministic with an injected clock and fakes, and must not introduce Google or OAuth work.

## Decision

Introduce an application-owned `PublicReadCoordinator` for the existing FR-1 video and FR-2 channel read workflows. It owns cache lookup, whole-workflow estimation, local daily reservation and settlement, and an immutable allowlisted diagnostic. Transport projects that result; provider adapters only perform normalized reads; persistence implements repositories; scoring remains unchanged.

### Cache identity and expiry

Cache each normalized public projection by `(namespace, canonical_entity_id, representation_version)`. In the existing SQLite table, `source` becomes the documented logical namespace. The namespace identifies the public operation and a bounded, canonical request-shape variant when result contents depend on a limit or sample size. `representation_version` identifies only the projection or serialization contract and starts at `v1`; it changes when that contract changes.

The default public-read TTL is 15 minutes. Configuration may set a per-namespace TTL from one second through 24 hours, or explicitly disable that namespace's cache. This is a conservative local default, not a claim about YouTube policy; final production values remain reviewable under SRS TBD-2. A `UtcClock` protocol supplies `now()`. An entry is fresh only when `expires_at > now`; equality is expired.

Cache lookup is read-only and returns `hit`, `miss`, `expired`, or `bypass`. Expired records may be purged only by explicit maintenance or a permitted post-workflow cleanup, never while deciding an over-budget request. Persist only application-owned, typed public projections—not raw provider responses or untrusted text beyond the fields already required by the projection.

### Daily quota ledger

Use an injected UTC clock to derive the non-sensitive daily window key `public-read:YYYY-MM-DD`. The initial local composition default is a configurable 100-unit daily public-read budget. It does not encode an external project allocation.

For a cache miss or expiry, the coordinator estimates every planned provider operation before the first provider call. A short SQLite transaction checks the current window and atomically creates an estimated reservation only when the conservative remaining budget permits it. A rejected reservation performs no provider or retry call and no cache, cleanup, or ledger mutation. A cache hit performs no provider or quota-ledger mutation.

After an allowed reservation, an injected provider-attempt recorder records every provider invocation, including each retry. Settlement records actual attempted operation costs rather than assuming that a failed invocation cost zero. A row has a terminal state of `succeeded`, `partial`, `failed`, or `unknown`; a process interruption or ambiguous provider result remains `pending` or `unknown` and continues to reserve its estimated amount. This prevents an interruption from silently releasing budget. A result is `partial` only where a future workflow explicitly supports a useful partial response; it is not inferred from a generic provider failure.

The schema migration is non-destructive. It preserves v1 cache and quota observations, labels pre-existing ledger observations as legacy rather than fabricating correlation or completion information, and adds the fields or companion normalized records needed for reservation, attempted cost, and settlement. Retain closed, settled windows for 30 UTC days. Never prune a current, pending, or unknown reservation. Existing explicit `CACHE` and `QUOTA` local clearing scopes remain the clearing mechanism.

### Diagnostics and resource

Each public-read outcome has an immutable, application-owned diagnostic with only:

- correlation ID;
- duration in milliseconds;
- cache outcome;
- provider-call count;
- estimated quota units;
- completed quota units (or `null` when no provider call began); and
- terminal status.

The log serializer and transport response use this same allowlist. They must not emit request arguments, identifiers beyond the correlation ID, provider records, titles, descriptions, tags, comments, OAuth material, raw exception text, or token-like values.

`youtube://quota/status` remains read-only and reports only current-window aggregates: window key, configured budget, pending/reserved units, settled attempted units, conservative remaining units, and aggregate state counts. It exposes neither entry history nor provider payloads.

## Consequences

The existing static `read_budget_units` input must become a configuration source for the ledger-derived remaining budget on public reads. The FR-2 raw reader must be adapted behind the same preflight/reservation/attempt seam as FR-1 before it is eligible for caching. A separate UTC clock protocol avoids changing retry timing semantics. SQLite transaction boundaries become responsible for concurrent reservation safety, while application code remains responsible for workflow composition and safe result projection.

This ADR deliberately excludes OAuth, live Google integration, authorized-library data, playlist work, and changes to candidate scoring. The S3-04 implementation issue will provide deterministic fake-based tests for cache, expiry, UTC rollover, concurrent reservation, refusal zero-effects, retries, failure and unknown settlement, migration, redaction, resource summaries, and both public discovery paths.

## Alternatives considered

1. **Put cache and ledger behavior in MCP handlers.** Rejected because it couples transport to persistence and allows non-MCP callers to bypass safety policy.
2. **Store raw provider responses.** Rejected because it crosses the provider normalization boundary and retains unnecessary untrusted data.
3. **Delete expired records during lookup.** Rejected because a denied request would mutate local state.
4. **Record only successful final consumption.** Rejected because retries and partial or failed calls would disappear from observability and quota conservation.
5. **Treat failed or interrupted calls as zero cost.** Rejected because remote charging is uncertain; conservative reservation is safer.
6. **Use local time or an external-project identifier in the window key.** Rejected because the result would be non-deterministic or expose configuration details.

## Evidence

- [[YouTube quota planning]] supports configurable, preflighted workflow costs and a counting fake that proves refusal makes zero calls.
- [[SQLite transaction boundaries]] supports atomically recording related local state before and after external activity.
- [[MCP resources and stable URIs]] supports bounded, structured, read-only quota views.
- [[Security and privacy]] requires untrusted provider metadata, credential exclusion, and minimal retained data.
- [[YouTube video metadata retrieval]] supports bounded normalized public metadata requests.
