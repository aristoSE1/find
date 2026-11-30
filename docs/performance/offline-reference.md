# Offline performance reference

On 2026-11-30, `uv run --locked --no-sync python scripts/benchmark.py` ran on
Windows 10 (build 26300), Intel64 family 6 model 186 stepping 2, Python 3.11.9.
The 500-candidate synthetic planner completed in 0.001207 seconds and selected
50 items (limit: under 1 second). Twenty-five warm in-process MCP cache calls,
each returning 25 results, had a nearest-rank p95 of 0.001332 seconds (limit:
under 2 seconds), with zero extra
provider calls and zero ledger entries. The command exited successfully.

These measurements use synthetic local data and an in-memory SQLite store. They
are environment-specific references, not production guarantees. They do not
measure real Google network latency or the external 12-second objective.

Control reran the same script after the authorized/public MCP integration: the
500-candidate planner completed in 0.000855 seconds; warm 25-result calls had
0.001281-second p95, zero extra provider calls and zero ledger writes. The
integrated complete locked quality gate passed with 518 tests, validation, Ruff,
build and stdio harness. This remains offline synthetic evidence only.
