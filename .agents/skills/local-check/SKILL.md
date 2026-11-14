---
name: local-check
description: Verify the local package and one read-only MCP workflow.
---

# local-check

## Inputs and procedure

Use the checkout and deterministic fake provider. Run the four gates in AGENTS.md. Launch the documented stdio server, list tools with the client harness, invoke find_similar_videos on a fixture and verify its structured response. Close the process you started and report each outcome.

## Failure behavior

Report unavailable server or harness steps as blocked. Redact sensitive diagnostics and preserve actual failure evidence.

## Evidence

[[MCP architecture and trust boundaries]]
