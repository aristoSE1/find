# ADR-0003: OAuth credential and trusted identity boundary

- Status: Proposed
- Date: 2026-11-15
- Requirements: FR-3.1, FR-6.4, NFR-SEC-1, NFR-SEC-2, NFR-PRIV-1, SE-6, TQ-5

## Context

Authorised-library reads and playlist writes require a current Google authorization. The application must request the minimum scope for the selected workflow, validate OAuth state, keep credential material out of SQLite, logs, fixtures, and the brain, and ensure that an account identity cannot be supplied through MCP arguments. The S2-04 SQLite schema intentionally excludes credentials.

## Decision

Introduce a `credentials` package with two adapter-owned boundaries.

- `AuthenticatedOwnerContext` is the S2-05 application value containing one opaque local owner reference. An approved credential adapter constructs it from the active authorization and injects it into authorised services. MCP handlers, MCP schemas, and provider responses never construct it from their input.
- `CredentialStore` returns a non-secret `CredentialAuthorization` for a trusted owner and requested scopes. Application code observes only `active`, `missing`, `expired`, or `insufficient_scope` state plus granted scopes. `OAuthStateValidator` keeps callback-state verification inside the adapter. Token material and OAuth state remain inside the concrete adapter.

The minimum-scope policy requests `youtube.readonly` for authorised-library reads and `youtube` only for playlist writes. A future Google adapter validates OAuth state before exchanging a code, persists material through an operating-system credential store, and may use a protected local file with restrictive permissions only where the operating-system store is unavailable. It provides revocation and clearing through `CredentialStore.clear_authorization`.

No OAuth client, consent flow, credential file, token, Google request, or provider implementation belongs in this task. `FakeCredentialStore` supplies deterministic offline outcomes.

## Consequences

The application can distinguish authorization absence, expiry, and missing scope without receiving credential material. Authorised-cache and proposal records use the injected opaque owner reference for isolation. The future Google provider must use the approved credential adapter and keep state validation and token refresh inside it.

S2-05 must require an injected `AuthenticatedOwnerContext` at the service boundary for a playlist write. The write confirmation remains tied to the same opaque owner reference and cannot be matched against a caller-provided identity.

## Evidence

- [[Google OAuth for installed applications]] supports minimum scopes, OAuth state validation, and keeping tokens behind a credential interface.
- [[Security and privacy]] supports local authorised data, minimum scope selection, and exclusion of OAuth material from project records.
