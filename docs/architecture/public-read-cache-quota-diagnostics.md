# Public-read cache, quota, and diagnostics design

This document realizes ADR-0004 for the existing public FR-1 and FR-2 read paths. It specifies seams and acceptance behavior only; it does not implement a provider, OAuth, Google API calls, playlist work, or ranking changes.

## Components

```mermaid
flowchart LR
    T[MCP transport] --> A[FR-1 / FR-2 application service]
    A --> C[PublicReadCoordinator]
    C --> K[CacheRepository]
    C --> L[QuotaLedgerRepository]
    C --> X[ProviderAttemptRecorder]
    C --> D[Safe diagnostic projection]
    X --> P[Normalized provider adapter]
    K --> S[(SQLite)]
    L --> S
    D --> T
    T --> R[youtube://quota/status]
```

`PublicReadCoordinator` is the sole public-read policy owner. The application service supplies a fully validated workflow plan and receives typed cached or fresh data plus its diagnostic. Transport neither calculates quota nor opens SQLite. The provider adapter does not know cache, SQLite, daily budgets, or MCP response shape. Scorers consume typed data only.

## Cache contract

`CacheKey(namespace, canonical_entity_id, representation_version)` is an application-owned value. Namespace represents an operation and a bounded canonical request shape; it is not a raw URL or a user search string. Example namespaces may distinguish a metadata projection from a candidate query and encode a validated candidate limit. The representation version is independent of the request shape and changes only for projection/serialization semantics.

`CacheRepository.lookup(key, now)` is read-only and produces one of `hit`, `miss`, `expired`, or `bypass`. Fresh means `expires_at > now`. `CacheRepository.put(...)` is available only after a permitted fresh workflow. `cleanup_expired(now)` is an explicit maintenance action and is not part of quota rejection. The default TTL is 15 minutes; per-namespace values must be one second through 24 hours unless the cache is explicitly disabled.

## Quota sequence

```mermaid
sequenceDiagram
    participant App as Application workflow
    participant Coord as PublicReadCoordinator
    participant Cache as Cache repository
    participant Ledger as Quota ledger
    participant Provider as Provider / retry seam

    App->>Coord: validated public-read plan
    Coord->>Cache: lookup(key, utc_now) [read-only]
    alt fresh hit
        Cache-->>Coord: typed projection
        Coord-->>App: cached result + safe diagnostic
    else miss, expired, or bypass
        Coord->>Ledger: reserve(UTC window, complete estimate)
        alt reservation rejected
            Ledger-->>Coord: quota_exceeded
            Coord-->>App: stable error; no further effect
        else reservation accepted
            loop each invocation, including retry
                Coord->>Provider: normalized read
                Provider-->>Coord: response or normalized failure
                Coord->>Ledger: record attempted configured cost
            end
            Coord->>Ledger: settle(succeeded, partial, failed, or unknown)
            opt fresh typed result
                Coord->>Cache: put typed projection
            end
            Coord-->>App: result/error + safe diagnostic
        end
    end
```

`reserve` runs in a short transaction. Its conservative remaining calculation includes pending and unknown reservations at their estimated values and settled work at its attempted value. It therefore protects concurrent callers and a process interruption. A rejection has zero provider calls, retry calls, cache writes, cache cleanup, and ledger writes. Cache hits also have zero provider and ledger effects.

The initial public-read daily budget is 100 configured units, keyed in UTC as `public-read:YYYY-MM-DD`. This is a local default, not a statement about Google allocation. Closed settled records have a 30-day retention period; current, pending, and unknown records are not pruned.

## Persistence and migration

SQLite retains the existing cache key columns and makes their namespace meaning explicit. The quota migration must preserve existing v1 rows as legacy observations. It must not invent an outcome, a correlation ID, or a charge amount that was never recorded. The new ledger representation needs at least a window key, workflow identifier, estimated reservation, attempted cost, provider-call count, state, creation/settlement timestamps, and a non-sensitive correlation ID. Repository interfaces keep this schema out of domain and transport code.

## Safe diagnostic contract

The application can return or log only this structure:

| Field | Meaning |
| --- | --- |
| `correlation_id` | Generated opaque request correlation value |
| `duration_ms` | Bounded elapsed time |
| `cache_outcome` | `hit`, `miss`, `expired`, or `bypass` |
| `provider_call_count` | Number of attempted provider invocations, including retries |
| `estimated_quota_units` | Whole-workflow estimate |
| `completed_quota_units` | Attempted configured units, or `null` before the first call |
| `terminal_status` | Stable terminal classification |

The resource returns current-window aggregates only: `window_key`, `configured_budget_units`, `pending_or_reserved_units`, `settled_attempted_units`, `conservative_remaining_units`, and aggregate state counts. No diagnostic or resource serializer may emit provider payloads, raw input, URLs, titles, descriptions, tags, comments, authorization data, token-shaped strings, exception representations, or per-entry identifiers.

## Verification matrix

| Behavior | Deterministic evidence |
| --- | --- |
| Cache identity, TTL, exact expiry | Fake UTC clock and cache repository unit tests |
| Fresh-hit no-effects | Counting provider and ledger fake prove zero calls and writes |
| Whole-workflow preflight | FR-1 and FR-2 integration tests inspect a planned operation list before first read |
| Budget refusal | Counting provider/retry/cache/ledger fakes prove all counts remain zero |
| Reservation safety | Two SQLite connections and controlled transactions prove no oversubscription |
| Failures and retries | Attempt recorder tests cover source failure, candidate/upload failure, retry, and unknown interruption |
| Migration and retention | v1 fixture migration, legacy preservation, UTC-day pruning tests |
| Safe output | Diagnostic/resource redaction tests use untrusted text and token-shaped fixtures |

## Requirement mapping

FR-6.1 through FR-6.3 govern preflight, configurable daily budgets, cache freshness, and diagnostics. DR-1 and DR-2 govern SQLite and cache fields. NFR-OBS-1 and NFR-SEC-5 govern the allowlisted observability boundary. NFR-MAINT-1, NFR-TEST-1, TQ-1, TQ-2, TQ-6, TQ-8, and SE-6 govern the substitutable seams and offline verification strategy. See ADR-0004 and [[YouTube quota planning]], [[SQLite transaction boundaries]], [[MCP resources and stable URIs]], and [[Security and privacy]].
