# S2-07 skill-evaluation results

Issue #9 evaluation covers the local MCP contract and stdio composition root.

| Case | Expected evidence | Result |
| --- | --- | --- |
| Enumerate capabilities | Six tools and two resources are registered | Covered by `tests/test_mcp_server.py` and `scripts/mcp_harness.py` |
| Read-only success | Deterministic discovery call returns structured data and correlation ID | Covered offline |
| Resource read | Quota status is JSON-safe and read-only | Covered offline |
| Stable error | Invalid URL and confirmation mismatch return stable error code and correlation ID | Covered offline |
| No live provider | Fake provider records calls; no Google/OAuth/network dependency | Covered by composition and tests |
| Clean stdio shutdown | Harness exits after initialize, calls, and close | Passed in captured normal-CMD Python 3.11 evidence |

The project explicitly selects Trio for the in-memory MCP tests, the stdio harness, and the stdio composition root, and declares Trio as a runtime dependency. Captured normal-CMD Python 3.11 evidence records 69 passing pytest tests, a successful normal `python -m build` (with only a future deprecation warning), and a successful stdio harness run. The managed sandbox can block socket creation while starting both asyncio and Trio event loops; bounded watchdogs remain diagnostic protection and are not treated as proof of failure in a supported normal environment. The PEP 621 license-field configuration was corrected before the successful normal build. No `uv.lock` was added because CI and packaging remain pip/setuptools based.
