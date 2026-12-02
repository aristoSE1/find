# Persistence data model

S2-04 adds a local, versioned SQLite schema for cache entries, authorized-library data, quota-ledger observations, immutable proposals, and recoverable operation state. It contains no credential, token, OAuth, client-secret, or provider-request table. The current schema version is 2; transactional migration adds durable public-read reservations while retaining legacy quota observations.

```mermaid
erDiagram
    SCHEMA_MIGRATIONS { int version PK }
    CACHE_ENTRIES { text source PK text canonical_entity_id PK text representation_version PK text expires_at }
    AUTHORIZED_LIBRARY_ENTRIES { text owner_context PK text source PK text canonical_entity_id PK }
    QUOTA_LEDGER_ENTRIES { int entry_id PK text window_key text operation int estimated_units }
    PLAYLIST_PROPOSALS { text proposal_id PK text content_hash text expires_at text status }
    OPERATION_STATE { text operation_id PK text kind text state }
```

`SqliteStore.transaction()` opens `BEGIN IMMEDIATE` and commits or rolls back every related change. Cache expiry deletion, proposal consumption, terminal outcomes, operation state, and selective or full clearing use that boundary. `begin_proposal_operation` atomically changes only an unexpired pending proposal to `in_progress`, preventing replay. A missing, expired, or already-consumed proposal returns the stable `DomainError` code `proposal_missing`, `proposal_expired`, or `proposal_consumed`; an expiry transition commits before the error is raised. It performs no confirmation or provider write.

`cleanup_expired_cache(now)` removes expired cache records. `clear_local_data` clears cache, authorized-library, quota, proposal, operation, or all local application records. Authorization clearing belongs to the native credential adapter and explicit authorization CLI because this schema deliberately excludes credentials.

This design implements DR-1 through DR-5, FR-5.4, and NFR-REL-2. [[SQLite transaction boundaries]] supports the transaction design. [[YouTube playlist writes]] supports outcome persistence for partial failures. [[YouTube quota planning]] supports local quota observations. ADR-0001 requires substitutable persistence behind a transport-independent boundary.
