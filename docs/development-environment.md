# Development environment

The project supports Python 3.11 through 3.13. Python 3.14 is rejected by the package policy. Each worktree owns its own `.venv` through uv.

## Clean bootstrap

Install uv 0.13.4, then run these commands from the worktree in a normal Windows Command Prompt, PowerShell session, or CI runner.

```text
uv sync --locked --python 3.11
uv run --locked --no-sync python scripts/quality.py
```

The same locked sync can use Python 3.12 or 3.13. The committed `uv.lock` is universal and must be regenerated with uv 0.13.4 when dependency metadata changes.

## Quality command

`scripts/quality.py` runs five bounded steps in order.

| Step | Command | Timeout |
| --- | --- | ---: |
| Repository validation | `scripts/validate_repository.py` | 60 seconds |
| Ruff | `python -m ruff check .` | 60 seconds |
| Tests | `python -m pytest` | 120 seconds |
| Build | `python -m build --no-isolation` | 120 seconds |
| Stdio harness | `scripts/mcp_harness.py` | 30 seconds |

The runner reports elapsed time and the result for every step. A nonzero exit, timeout, or unavailable child fails the command. On Windows, timed-out children are terminated with their process tree where the operating system permits it.

## Evidence policy

Normal Command Prompt or CI runs are the authoritative proof for environment and integration behavior. A managed-agent socket or process-launch failure may be recorded only as a bounded blocked diagnostic with its exact command, timeout, and observed error. It is never a pass and never justifies skipping a step.
