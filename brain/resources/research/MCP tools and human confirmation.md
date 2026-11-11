---
type: research
status: distilled
ingested_by: brain-ingest
ingested: 2026-11-11
source: https://modelcontextprotocol.io/specification/2025-06-18/server/tools
requirements: [FR-5.5, NFR-SAFE-1, BR-2]
---

# MCP tools and human confirmation

MCP tools are model-controlled capabilities with unique names and declared input schemas. The specification recommends visible tool invocation and a human ability to deny operations, especially for consequential actions.

## Project implication

`create_playlist` needs a narrow schema and server-side confirmation enforcement. Host prompts improve visibility, while the immutable proposal check remains authoritative even if a host omits presentation safeguards. See [[YouTube playlist writes]] and [[Security and privacy]].

