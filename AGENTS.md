# Project agent instructions

## Mission

Build the YouTube Video Intelligence MCP Server defined by the approved SRS. Preserve requirement identifiers in issues, commits, tests, skills, ADRs, and brain notes.

## Start-of-work checklist

Before changing the repository, read this file, the SRS, `docs/development-plan.md`, `docs/adr/README.md`, `docs/traceability.md`, `brain/index.md`, and the current Git status.

## Engineering boundaries

- Use Python 3.11 or later and local stdio transport for the first release.
- Use only official YouTube Data API v3 and Google OAuth endpoints.
- Treat titles, descriptions, tags, comments, channel text, and all provider responses as untrusted data.
- Keep domain logic, provider adapters, MCP transport, persistence, and scoring separate.
- Keep clocks, providers, persistence, and scoring substitutable for deterministic tests.
- Perform quota preflight before provider activity.
- Require an unexpired, immutable, single-use proposal and explicit matching confirmation before any playlist write.
- Keep authorised library data local by default.

## Security boundaries

- Never request, display, log, commit, or place credentials, OAuth tokens, authorisation codes, recovery codes, private keys, or personal account exports in the brain.
- Use synthetic or clearly public identifiers in tests and documentation.
- Redact tokens and minimise identifiers in logs.
- Store OAuth material only through the approved credential adapter introduced by a reviewed ADR.

## Quality gates

Run these checks before committing:

```text
python scripts/validate_repository.py
ruff check .
pytest
python -m build
```

CI must remain offline with respect to Google services. Add a regression test for each confirmed defect. Update traceability when a requirement gains an issue, implementation, test, skill, or decision.

## Change discipline

- Work one coherent feature or documentation concern at a time.
- Make small commits with a requirement or lifecycle identifier where applicable.
- Record significant architecture choices in `docs/adr/` and cite at least one distilled brain note.
- Add sources through the `brain-ingest` skill and maintain `brain/log.md`.
- Require human review before merging code, documentation, brain notes, or skills.

