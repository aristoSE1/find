---
name: local-check
description: Verify the local package and one read-only MCP workflow.
---

# local-check

## Inputs and procedure

From the project root, use uv 0.13.4 and Python 3.11. Run:

```text
uv sync --locked --python 3.11
uv run --locked --no-sync python scripts/quality.py
```

The quality runner validates the repository, lints, runs pytest, builds the package and starts the offline stdio harness. Verify that the harness lists the tools, returns a structured result from fixture-backed `find_similar_videos` and reports `read_only_success: true`. The harness manages and closes its own server process. Report each gate and keep live provider mode off.

## Failure behavior

Report unavailable server or harness steps as blocked. Redact sensitive diagnostics and preserve actual failure evidence.

## Evidence

[[MCP architecture and trust boundaries]]
