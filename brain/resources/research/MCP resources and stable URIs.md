---
type: research
status: distilled
ingested_by: brain-ingest
ingested: 2026-11-11
source: https://modelcontextprotocol.io/specification/2025-06-18/server/resources
requirements: [FR-6.1, FR-5.4]
---

# MCP resources and stable URIs

MCP resources expose contextual data through unique URIs and are application-driven. Clients can list, select, or incorporate resources according to host behavior.

## Project implication

Quota status and proposal inspection fit read-only resources with stable URI templates. Resource handlers should return structured, bounded views without exposing provider payloads or credentials. See [[MCP architecture and trust boundaries]].

