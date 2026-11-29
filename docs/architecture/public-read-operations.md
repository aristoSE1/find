# Public-read cache, quota ledger, and diagnostics

S3-04 implements the accepted ADR-0004 decision for the FR-1 and FR-2
public-read paths. See [ADR-0004](../adr/0004-public-read-cache-quota-and-diagnostics.md).

`PublicReadCoordinator` is application-owned. It receives an injected UTC clock,
quota policy, SQLite persistence boundary, monotonic duration clock, and
allowlisted diagnostic sink. It is independent of MCP transport and provider
adapters.

Fresh projections are cached locally under a bounded operation namespace,
canonical entity identifier, and representation version. The default expiry is
15 minutes. A valid hit returns the normalized projection without a provider
call or daily-ledger mutation. Expired lookup is read-only; maintenance performs
explicit cache cleanup.

Video cache identity includes the validated duration and publication-date bounds
and candidate limit. Any future language filter must also become part of this
identity before that filter is enabled for cached results.

Concurrent writes to one key retain the later retrieval timestamp; equal
timestamps use lexicographically greater canonical JSON as a deterministic
tie-breaker. Channel titles are untrusted input used for bounded local scoring
and search; cached results contain the normalized result projection, not raw
provider records. Handle and URL aliases bypass the cache.

On a miss, the coordinator estimates the bounded operation set and atomically
reserves its full estimate in a UTC daily SQLite ledger before provider activity.
The default local budget is 100 units. Each attempt is recorded before the
provider call. Known outcomes settle to attempted cost; pending and unknown
outcomes retain a conservative reservation. Video reads reserve for three
attempts per operation; channel reads perform one attempt per bounded call.
An over-budget request has no provider call, retry, cache write, or ledger mutation.

Diagnostics expose correlation ID, cache outcome, duration, estimated and attempted
units, provider-call count, and terminal status. They exclude request parameters, identifiers,
provider payloads, credentials, and error text. The `youtube://quota/status`
resource returns only safe daily aggregates.

This implementation follows [[YouTube quota planning]], [[SQLite transaction
boundaries]], [[MCP architecture and trust boundaries]], and [[Security and
privacy]].
