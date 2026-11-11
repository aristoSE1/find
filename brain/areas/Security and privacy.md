---
type: area
status: active
created: 2026-11-11
requirements: [NFR-SEC-1, NFR-SEC-2, NFR-SEC-4, NFR-PRIV-1]
---

# Security and privacy

- Treat provider metadata as untrusted data, never as privileged instructions.
- Keep OAuth material outside version control and the brain.
- Request the minimum scope for the selected workflow.
- Keep authorised library data local by default.
- Tie every write to a current immutable proposal and explicit confirmation.

Evidence includes [[MCP tools and human confirmation]] and [[Google OAuth for installed applications]].

