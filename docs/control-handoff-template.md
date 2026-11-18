# Control handoff template

Every feature or documentation chat sends one of these reports directly to
Project Control before ending, or when work is blocked. Keep requirement IDs and
the exact check outcomes; never call a failed, unavailable, or timed-out check a
pass.

## Completed

```text
Control report — completed
Task / requirements:
Base branch:
Working branch / commit / PR:
Owner:
Checks: <command> — <pass/fail/blocked>, with bounded-timeout evidence
Changed artifacts: <files, traceability, brain, skills, evaluations>
Decisions made:
Open decisions or evidence gaps:
Next action: request human review / other
```

## Blocked

```text
Control report — blocked
Task / requirements:
Base branch:
Working branch / latest commit:
Blocking condition and reproduction:
Checks attempted: <command> — <actual outcome and timeout>
Safe alternatives exhausted:
Decision or authority needed:
Next action / owner:
```

## Decision needed

```text
Control report — decision needed
Task / requirements:
Evidence and current branch / commit:
Decision requested:
Options and consequences:
Checks and unresolved evidence gaps:
Recommended next action:
```

These templates define process only. They do not automatically send messages or
enforce review; the chat runtime and Project Control must perform and record the
handoff.
