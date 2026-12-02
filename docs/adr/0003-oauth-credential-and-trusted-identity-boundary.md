> Review checkpoint (3 December 2026): implementation and scoped live verification are merged in PR #48/#50/#52. Status remains Proposed until explicit human ratification; implementation evidence is not silently treated as design approval. See [TA review guide](../ta-review-guide.md).

# ADR-0003: OAuth credential and trusted identity boundary

- Status: Proposed
- Date: 2026-11-15
- Requirements: FR-3.1, FR-6.4, NFR-SEC-1, NFR-SEC-2, NFR-PRIV-1, SE-6, TQ-5

## Context

Authorised-library reads and playlist writes require a current Google authorization. The application must request the minimum scope for the selected workflow, validate OAuth state, keep credential material out of SQLite, logs, fixtures, and the brain, and ensure that an account identity cannot be supplied through MCP arguments. The S2-04 SQLite schema intentionally excludes credentials.

## Decision

Introduce a `credentials` package with two adapter-owned boundaries.

- `AuthenticatedOwnerContext` is the S2-05 application value containing one opaque local owner reference. An approved credential adapter constructs it from the active authorization and injects it into authorised services. MCP handlers, MCP schemas, and provider responses never construct it from their input.
- `CredentialStore` returns a non-secret `CredentialAuthorization` for a trusted owner and requested scopes. Application code observes only `active`, `missing`, `expired`, or `insufficient_scope` state plus granted scopes. An active authorization missing required scopes is a stable `permission_denied` result that directs the user to grant the required scope.
- `OAuthStateManager` generates an opaque state for one adapter-owned trusted session owner, records its expiry, and consumes it exactly once. Missing, unbound, expired, and replayed state each map to `authorization_required` with the recovery `Restart sign-in and complete authorization in the same session.` Token material and state values remain inside the concrete adapter.

The minimum-scope policy requests `youtube.readonly` for authorised-library reads and `youtube` only for playlist writes. A future Google adapter validates OAuth state before exchanging a code and persists material through an operating-system credential store. The proposed desktop refinement below supersedes the earlier protected-file fallback: storage fails closed if a secure OS backend is unavailable. `clear_local_authorization` remains a local-only operation. `CredentialStore.revoke_remote_grant` returns success only after Google confirms revocation and the adapter atomically invalidates local credential material; a remote-revocation failure preserves the local record for a safe retry. After either local clearing or confirmed revocation, the next authorised operation maps to `authorization_required` and instructs the user to sign in again.

No OAuth client, consent flow, credential file, token, Google request, or provider implementation belongs in this task. `FakeCredentialStore` supplies deterministic offline outcomes.

## Consequences

### Proposed desktop integration refinement (review required)

For the desktop flow, bind a listener only to a loopback address with an ephemeral
port. Generate a fresh high-entropy state and PKCE verifier for each authorization;
consume the state once, reject expired or mismatched callbacks before token exchange,
and use the S256 challenge. Request only the scope for the selected capability.
Keep authorization codes, PKCE verifiers, access and refresh tokens out of output,
logs, URLs returned to MCP, SQLite, and the project brain. Use the operating system's
credential store with no plaintext fallback. A missing or unavailable secure backend
fails closed. A provider-facing adapter should accept an injected authorized request
operation bound to the trusted local owner, rather than accept tokens or owner IDs from
MCP arguments. Refresh and revocation use official Google endpoints; local clearing
must not imply remote revocation. Preserve local credentials when remote revocation
fails. This refinement remains proposed and requires human review before real
credential storage or live authorization.

The application can distinguish authorization absence, expiry, and missing scope without receiving credential material. Authorised-cache and proposal records use the injected opaque owner reference for isolation. The future Google provider must use the approved credential adapter and keep state validation and token refresh inside it.

S2-05 must require an injected `AuthenticatedOwnerContext` at the service boundary for a playlist write. The write confirmation remains tied to the same opaque owner reference and cannot be matched against a caller-provided identity.

## Evidence

- [[Google OAuth for installed applications]] supports minimum scopes, OAuth state validation, and keeping tokens behind a credential interface.
- [[Security and privacy]] supports local authorised data, minimum scope selection, and exclusion of OAuth material from project records.
