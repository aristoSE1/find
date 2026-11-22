# Public-read cache, quota ledger, and diagnostics

S3-04 implements the Control-approved ADR-0004 decision for the FR-1 and FR-2
public-read paths. The decision record is pending on this implementation base;
this document records its executable boundary without creating a substitute ADR.

`PublicReadCoordinator` is application-owned. It receives an injected UTC clock,
quota policy, SQLite persistence boundary, monotonic duration clock, and
allowlisted diagnostic sink. It is independent of MCP transport and provider
adapters.

Fresh projections are cached locally under a bounded operation namespace,
canonical entity identifier, and representation version. The default expiry is
15 minutes. A valid hit returns the normalized projection without a provider
call or daily-ledger mutation. Expired lookup is read-only; maintenance performs
explicit cache cleanup.

On a miss, the coordinator estimates the bounded operation set and atomically
reserves its full estimate in a UTC daily SQLite ledger before provider activity.
The default local budget is 100 units. The reservation is also conservative
settlement: retries, partial work, failures, and unknown outcomes are not
refunded. An over-budget request has no provider call, retry, cache write, or
ledger mutation.

Diagnostics expose only cache outcome, duration, estimated units, provider-call
count, and terminal status. They exclude request parameters, identifiers,
provider payloads, credentials, and error text. The `youtube://quota/status`
resource returns only safe daily aggregates and the latest allowlisted event.

This implementation follows [[YouTube quota planning]], [[SQLite transaction
boundaries]], [[MCP architecture and trust boundaries]], and [[Security and
privacy]].
