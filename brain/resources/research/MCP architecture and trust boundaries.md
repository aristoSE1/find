---
type: research
status: distilled
ingested_by: brain-ingest
ingested: 2026-11-11
source: https://modelcontextprotocol.io/specification/2025-06-18/architecture
requirements: [NFR-MAINT-1, NFR-PRIV-1, SE-6]
---

# MCP architecture and trust boundaries

The MCP specification describes a host-client-server architecture built on JSON-RPC. The host coordinates clients, permissions, consent, and context aggregation. Each client maintains an isolated server connection, while servers expose focused capabilities.

## Project implication

The server should expose deterministic tools and resources while leaving conversation, presentation, and user consent to the host. Internal provider, domain, persistence, scoring, and transport boundaries support the same separation. See [[YouTube Video Intelligence MCP]] and [[Security and privacy]].

