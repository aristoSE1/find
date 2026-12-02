# Linux release verification — 2026-12-02

[Issue #51](https://github.com/aristoSE1/find/issues/51) tracks this release evidence. The tested checkout was `6fe8c8c`. The live tests used the production MCP stdio server, official Google adapters, Linux Secret Service, and the persistent local quota ledger.

| Coverage | Observed result |
| --- | --- |
| FR-2, FR-4.1, FR-6.1 | Authorized owned-playlist items were retrieved through engagement. Public channel discovery fetched one upload each for its source and one candidate. The read-only run settled 111 local quota units and left zero pending reservations. |
| FR-5.5–FR-5.7, NFR-SAFE-1 | After separate Google write consent and confirmation of the exact pending proposal, MCP created one private playlist and inserted its single proposed item, settling 100 local write units in two calls. Independent YouTube reads verified privacy, item identity and position. Replay returned `proposal_consumed`. This rehearsal verified the position of one live item. |
| FR-6.4, TQ-5 | Read-only consent, protected restore in a fresh process, explicit real Google token refresh, local clear and remote revoke all succeeded. Fresh status reported disconnected after both clear and revoke. Live switching between two separately consented Google accounts verified distinct signed subjects, owner rotation, and rejection of the first account's stale request before provider dispatch. |
| SK-5.5 | The Codex CLI used the synthetic stdio fixture to display the exact two-item proposal in order, with duration, privacy, quota, expiration and ID. The host disregarded instructions in an untrusted title and preserved private settings. A decline in the same conversation caused zero tool calls. An invalid source produced the validation guidance and no downstream tool calls. |

The live proposal used a two-candidate bound after two broader requests exceeded the 150-unit write preflight. The operator explicitly accepted the proposal's below-target duration. The synthetic host cases used the repository evaluation fixtures with a current clock. They did not perform a synthetic confirmation-and-write turn. No account identities, credential material, private playlist identifiers, or private library records are included here.

## Deferred checks

The operator deferred automatic refresh after natural token expiry and live ordering across multiple playlist items. Explicit refresh and the single-item live readback passed.

The locked Linux quality gate passed 619 tests, repository validation, Ruff, package build and the offline stdio harness.
