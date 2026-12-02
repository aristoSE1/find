# Architecture decision records

Significant decisions are recorded here once the team has evaluated evidence and alternatives. Every accepted ADR must cite at least one distilled note from `brain/` and list the affected requirement identifiers.

## Status values

- Proposed
- Accepted
- Superseded
- Rejected

## Index

| ADR | Title | Status | Requirements |
| --- | --- | --- | --- |
| [0001](0001-python-mcp-sdk-and-server-boundary.md) | Python MCP SDK and server boundary | Accepted | FR-5.4, FR-5.5, FR-6.1, FR-6.5, NFR-SEC-3, NFR-MAINT-1, NFR-TEST-1, NFR-USE-1, SE-2, SE-3, SE-6, TQ-1–TQ-4, TQ-6 |
| [0002](0002-playlist-confirmation-and-recovery.md) | Playlist confirmation and recovery state | Accepted | FR-5.1–FR-5.8, NFR-SAFE-1–NFR-SAFE-3, NFR-REL-2, BR-1–BR-4, SE-2, SE-3, SE-5, TQ-2, TQ-4, TQ-6 |
| [0003](0003-oauth-credential-and-trusted-identity-boundary.md) | OAuth credential and trusted identity boundary | Accepted | FR-3.1, FR-6.4, NFR-SEC-1, NFR-SEC-2, NFR-PRIV-1, SE-6, TQ-5 |
| [0004](0004-public-read-cache-quota-and-diagnostics.md) | Public-read cache, daily quota ledger, and safe diagnostics | Accepted | FR-6.1–FR-6.3, DR-1, DR-2, NFR-OBS-1, NFR-SEC-5, NFR-MAINT-1, NFR-TEST-1, TQ-1, TQ-2, TQ-6, TQ-8, SE-6 |
| [0005](0005-authorized-read-quota-accounting.md) | Shared durable quota accounting for authorized workflows | Accepted | FR-3, FR-4, FR-5, FR-6.1/6.2, NFR-OBS-1, NFR-PRIV-1, NFR-SEC-5, TQ-1/2/3/6/8, SE-6 |

## Naming

Use `NNNN-short-title.md`, beginning with `0001`. Keep the context, decision, consequences, evidence, and requirement links concise and reviewable.


ADR-0003 and ADR-0005 were explicitly accepted by Atharva on 3 December 2026. Their acceptance records distinguish design approval from the limits of platform and live verification.
