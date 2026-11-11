# Development plan

## Delivery model

The team develops one traceable feature at a time. Each feature starts with its requirement identifiers and acceptance criteria, then proceeds through design, implementation, offline tests, review, and a small merge.

## Stage 1 — Requirements and foundation

**Objective:** establish the project baseline before feature implementation.

**Deliverables**

- Approved SRS under `output/documents/`.
- Root `AGENTS.md` with engineering, security, and quality rules.
- Obsidian-compatible PARA brain with index and activity log.
- At least ten source-grounded research notes ingested through `brain-ingest`.
- Repository and Python package skeleton.
- Development plan, ADR index, and initial traceability matrix.
- Offline CI skeleton for build, lint, tests, repository validation, and secret scanning.

**Exit criteria**

- `python scripts/validate_repository.py`, `ruff check .`, `pytest`, and `python -m build` pass.
- CI runs without Google credentials or live API calls.
- Temporary SRS renders and all credential-like files are excluded from version control.
- The SRS, brain, and lifecycle documents are committed and reviewable.

## Stage 2 — Architecture and interfaces

**Objective:** ratify the component, data, and interaction design.

**Planned work**

- Select the MCP SDK and primary demonstration client.
- Define provider, scoring, clock, persistence, and credential interfaces.
- Model SQLite schemas and migrations.
- Specify MCP tool/resource schemas and stable domain errors.
- Document OAuth scope selection, quota rules, caching, and confirmation state.
- Record context, component, sequence, and data models.

**Exit criteria:** approved ADRs and design documents trace to SE-2, SE-3, SE-5, and SE-6.

The issue-level ordering, dependencies, and acceptance criteria are maintained in [Stage 2 task breakdown](stage-2-task-breakdown.md). S2-01 establishes the MCP boundary before provider, persistence, OAuth, confirmation, and complete tool-contract decisions.

## Stage 3 — Offline implementation and verification

**Objective:** implement deterministic core behavior and fake-provider integration.

**Feature order**

1. Input parsing, configuration, and domain errors.
2. Quota preflight and provider abstraction.
3. Video similarity baseline.
4. Channel similarity.
5. Authorised preference profile and recommendations.
6. Engagement analysis.
7. Playlist constraint solver and immutable confirmation state.
8. MCP handlers, resources, and observability.

Each feature includes unit and integration coverage before the next begins.

## Stage 4 — Live integration and demonstration

**Objective:** verify the guarded workflows against an authorised test account and prepare submission evidence.

**Planned work**

- Configure Google Cloud and OAuth outside version control.
- Run explicitly budgeted live tests.
- Validate playlist proposal, confirmation, creation, and partial-failure reporting.
- Run skill evaluations and the demonstration script.
- Complete user, privacy, quota, troubleshooting, and developer documentation.
- Close the traceability matrix and write the stage review.

## Ownership

Feature ownership will be assigned in issues once the additional authorised GitHub identities are available. Until then, commits use the explicitly configured `aristoSE1` identity.

