---
type: project-note
status: active
recorded: 2026-11-15
requirements: [FR-3.1, FR-6.4, NFR-SEC-1, NFR-SEC-2, NFR-PRIV-1, SE-6, TQ-5]
issue: 7
pull_request: 8
model: gpt-5.6-terra
reasoning_effort: medium
ai_session: s2-06-correction-2026-11-16
---

# OAuth credential and trusted identity boundary

Current design: ADR-0003 was explicitly accepted by Atharva on 3 December 2026 after independent implementation review. The concrete Desktop runtime uses the native OS vault, verified identity, fixed official endpoints and no plaintext fallback. Scoped live consent/restore/lifecycle results are in [[Linux release verification]]. The original interface sessions below remain historical evidence.

Issue #7 records the S2-06 decision to introduce a non-secret credential-store contract and an opaque trusted owner context. The implementation uses deterministic fakes only. It makes no OAuth requests, creates no tokens, and stores no credentials.

`AuthenticatedOwnerContext` is injected by the approved credential adapter. It must never derive from MCP input or provider metadata. The credential store exposes authorization state and granted scopes to application services while retaining OAuth material within the concrete adapter.

The selected minimum scopes are `youtube.readonly` for authorised-library reads and `youtube` for playlist writes. An active authorization missing a required scope maps to `permission_denied`; absence, expiry, local clearing, or invalid callback state maps to reauthorization. The adapter owns synthetic-state generation, trusted-session binding, expiry, and one-time consumption. A future concrete adapter validates that state and uses an operating-system credential store, with an initially considered protected-file fallback. The accepted desktop design supersedes that fallback and fails closed without a native secure backend.

The 2026-11-16 S2-06 correction session addressed PR #8 review findings with deterministic fakes only: active missing-scope mapping; state lifecycle coverage for missing, unbound, expired, and replayed state; and remote-grant revocation that clears local authorization only after confirmed success. Failed remote revocation preserves local authorization for retry. Live OAuth remains deferred; no Google endpoint, credential, token, authorization code, or account data was used.

See [[Google OAuth for installed applications]], [[Security and privacy]], and [ADR-0003](../../docs/adr/0003-oauth-credential-and-trusted-identity-boundary.md).
