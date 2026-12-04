# Activity console local verification — 3 December 2026

Task: Issue #55. Requirements: NFR-OBS-1, NFR-SEC-5, NFR-PRIV-1, SE-6/7, TQ-2/3/6.
Owner: Control. Human review pending.

Locked Python 3.11.9 gate passed: repository validator, Ruff, **625 tests**, package build and offline stdio harness. No skipped/expected-failure results were accepted. Existing setuptools license-format deprecation remains informational.

`tests/test_activity_console.py`: six tests pass, including actual production stdio traffic with a separate JSONL sink. Fresh discovery records a reservation and two synthetic provider attempts; repeat discovery records cache hit and zero attempts. Invalid input and decline emit fixed errors without private input. Planning records awaiting confirmation. Explicit Boolean confirmation produces a completed fake write, not another awaiting-confirmation event. Quota refusal emits no provider attempt. Tests also cover log-size refusal, failing sink isolation, secret/control-text removal and malformed/oversized viewer lines.

`python scripts/activity_demo.py --open-console` completed with offline_demo=passed and real_account_writes=0. It launched the separate Windows viewer process and generated discovery/cache/proposal events from actual MCP calls. This is synthetic adapter behavior, not proof of a new Google request, real account write or AI reasoning visibility.

Initial targeted runs caught an incorrectly invoked private test helper; it was corrected to supply the real filter/correlation arguments. Intermediate syntax/lint issues were corrected before the final green gate. The optional feed does not replace the persistent quota/proposal state or change safeguards.

Independent exact-head review at bd53f2a found no scoped blocker; 15 focused console/authorized-MCP tests passed. A minor legacy engagement request-label gap was then fixed with a regression for both refusal branches. The final locked gate passed 625 tests and all remaining steps after that correction.
