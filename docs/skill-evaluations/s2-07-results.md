# S2-07 skill-evaluation results

Issue #9 evaluation covers the local MCP contract and stdio composition root.

| Case | Expected evidence | Result |
| --- | --- | --- |
| Enumerate capabilities | Six tools and two resources are registered | Covered by `tests/test_mcp_server.py` and `scripts/mcp_harness.py` |
| Read-only success | Deterministic discovery call returns structured data and correlation ID | Covered offline |
| Resource read | Quota status is JSON-safe and read-only | Covered offline |
| Stable error | Invalid URL and confirmation mismatch return stable error code and correlation ID | Covered offline |
| No live provider | Fake provider records calls; no Google/OAuth/network dependency | Covered by composition and tests |
| Clean stdio shutdown | Harness exits after initialize, calls, and close | Covered by harness; execute in CI Python 3.11–3.13 |

The managed Python 3.14 runtime hangs while creating an asyncio event loop. Async tests are therefore skipped locally with an explicit marker and must run in the existing Python 3.11–3.13 CI matrix. Repository validation, Ruff, synchronous tests, and package build remain local gates.
