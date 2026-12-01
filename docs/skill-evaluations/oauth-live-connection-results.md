# Desktop OAuth live connection verification — 2026-12-02

Requirements: FR-6.4, NFR-SEC-1/2, NFR-PRIV-1, TQ-5 and SE-8.

Implementation: `7b9b4ac9c7b4a731a847c1bb5aa02c6a2f6a101e`, including
callback issuer correction `41fc42c`. Operator completed explicit read-only
Google consent in Brave on Windows/Python 3.11.9. This evidence contains no
account identity, client-file contents, callback URL, code or credential value.

## Observed results

- Official Google HTTPS endpoints were reachable with normal network access;
  the preceding restricted probe failed DNS resolution.
- The callback contained the exact accepted Google issuer and no unknown fields.
- Authorization-code exchange completed against the official token endpoint.
- Signing keys were retrieved and signed identity validation completed, including
  the existing issuer/audience/expiry/nonce/access-token binding checks.
- Required read scope and grant shape validation completed.
- One protected active credential record was saved successfully to Windows
  Credential Manager. The CLI exited zero with `state=authorized`.
- Two separately started CLI status processes each exited zero with
  `state=connected`, establishing native-store restoration after process exit
  without new consent. Status performs no provider request.
- No playlist was created or modified by these operations.

## Defects reproduced and corrected

The earlier callback allowlist rejected Google's documented `iss` parameter.
Synthetic regressions first failed and then passed after exact issuer validation.
The native pywin32 binding also rejected pre-encoded bytes passed to `CredWrite`;
Unicode input fixes its contract without adding a plaintext fallback. A separate
native synthetic probe verified adapter roundtrip, oversized-update failure
preserving the original, and removal of its own temporary target.

The final code gate passed 610 offline tests, validation, Ruff, build and stdio.
Independent scoped review passed 25 callback tests and 17 store tests. These test
counts describe separate runs with overlapping coverage, not an additive total.

## Still unverified

This run does not establish live YouTube library/search behavior, token refresh,
account switching, clear/revoke, playlist writes or host-observed skill behavior.
The public API key and fixed live-workflow budget must be configured locally
before the complete MCP rehearsal. No extra capability or write consent was
requested by this verification. The fixes remain on a review branch, not main.
