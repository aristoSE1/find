# ADR-0003 OAuth credential and trusted identity boundary

- Status: Accepted
- Original date: 2026-11-15
- Acceptance: Atharva explicitly approved this design on 2026-12-03 after independent implementation review.
- Requirements: FR-3.1, FR-6.4, NFR-SEC-1/2, NFR-PRIV-1, BR-1/3, SE-6, TQ-5

## Context

Authorized library reads and account writes need verified authorization while application services must never receive raw tokens or an identity supplied in MCP arguments. SQLite is an application-state store, not a credential store. The design follows [[Google OAuth for installed applications]], [[OAuth credential and trusted identity boundary]] and [[Security and privacy]].

## Decision

Keep OAuth in the `credentials` boundary. Application services receive an opaque authenticated owner and non-secret authorization state. The concrete runtime constructs this owner from a verified Google identity and explicitly adapts its components into the transport's authorized context. Provider data and MCP arguments cannot select the owner.

Use the installed Desktop application flow with a loopback-only ephemeral listener, per-attempt state, S256 PKCE and nonce. Bind before opening Brave. Validate the exact Google authorization-response issuer and reject malformed, duplicate, expired, canceled or replayed callbacks. Bound accepted socket reads and the complete listener lifetime. Verify ID-token signature, issuer, audience, expiry, nonce and access-token hash through fixed official Google endpoints. Callback values never enter output or logs.

Request `youtube.readonly` for library reads and `youtube` only for explicit write consent. Management scope covers reads; read-only scope never covers writes. The Google adapter validates scope coverage before dispatch. Consent is separate from the exact proposal confirmation required for playlist creation.

Store one atomically replaceable active credential record in an approved native OS backend with no plaintext fallback. Its verified subject and granted scopes remain inside the credential boundary. A native-account-derived single-writer lock coordinates refresh, switch and clear operations independently of process-controlled environment paths. Restore and account changes rotate the opaque local owner so old requests and proposals cannot be reused.

Refresh is lazy behind workflow authorization/quota checks. Preserve an omitted replacement refresh token only for the same verified subject and proven prior scope coverage. Fail closed on invalid grants; transient failures preserve recoverable state. Local clearing does not claim remote revocation. A revoke command clears local state only after confirmed remote revocation; failure preserves the record for a controlled retry.

Bind authorized requests to fixed HTTPS Google hosts and method/path allowlists. Reject arbitrary destinations and redirects; inject bearer values internally. Return only typed safe failures. A dispatched write with uncertain outcome is ambiguous and never automatically retried.

## Consequences

Native vault availability and exclusive runtime ownership are startup prerequisites. There is no plaintext token export. Reauthorization, account switching or process restoration may require a new proposal. Scope escalation cannot silently reuse an old, narrower refresh grant. The earlier protected-file fallback is superseded by the native-store-only implementation.

Application scoring, analysis and persistence remain independently testable with fake credentials, clocks, identity verification, vaults and HTTP transports. Tests establish deterministic boundaries; native platform and real account behavior require separate bounded evidence.

## Implementation and evidence

`credentials/desktop.py`, `google_identity.py`, `loopback.py`, `sessions.py`, `active_store.py`, `secure_store.py`, `single_writer.py`, `authorized_http.py`, `youtube_http.py` and `runtime.py` implement the boundary. `transport/oauth_setup.py` and `oauth_cli.py` supply explicit production composition and consent commands.

See [secure store design](../architecture/secure-oauth-store.md), [Windows connection](../skill-evaluations/oauth-live-connection-results.md), [Linux lifecycle evidence](../skill-evaluations/linux-release-verification-results.md) and the corresponding offline credential/HTTP/MCP tests. Acceptance does not convert deferred natural-expiry refresh or untested platforms into observed results.
