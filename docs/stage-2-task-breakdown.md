# Stage 2 task breakdown

Each task is an issue-sized unit. Owners are assigned when the authorised project identities are available.

| Task | Requirements | Dependencies | Acceptance criteria |
| --- | --- | --- | --- |
| S2-01 MCP server boundary | SE-2, SE-3, SE-5, SE-6, NFR-MAINT-1, NFR-TEST-1 | Stage 1 baseline | ADR-0001 and architecture boundary are reviewed, cite brain notes, define stdio, SDK policy, contracts, and fake strategy. |
| S2-02 Domain contracts and errors | FR-6.5, NFR-SEC-3, NFR-USE-1, TQ-1, TQ-4 | S2-01 | Command/result schemas and stable error catalog define validation, redaction, and recovery behavior. |
| S2-03 Provider and quota contracts | FR-6.1, FR-6.2, FR-6.6, NFR-REL-1, SE-6, TQ-2, TQ-6 | S2-01, S2-02 | Provider, quota, retry, and fake-provider interfaces are reviewed. Preflight call ordering is specified. |
| S2-04 Persistence data model | DR-1 through DR-5, FR-5.4, NFR-REL-2 | S2-02 | SQLite entities, migrations, transaction boundaries, expiry, and clearing procedures are documented. |
| S2-05 Confirmation and playlist write design | FR-5.1 through FR-5.8, NFR-SAFE-1 through NFR-SAFE-3, BR-1 through BR-4 | S2-02, S2-03, S2-04 | Immutable proposal lifecycle, matching confirmation, idempotency, partial-write recovery, and sequence diagrams are reviewed. |
| S2-06 OAuth and credential boundary | FR-3.1, FR-6.4, NFR-SEC-1, NFR-SEC-2, NFR-PRIV-1 | S2-03 | ADR selects protected credential adapter and minimum-scope policy without storing credentials in the repository. |
| S2-07 Tool and resource contract | FR-1 through FR-6, NFR-DOC-1, TQ-3 | S2-02 through S2-06 | Complete tool/resource schemas, response examples, error mappings, and MCP integration test plan are reviewed. |

S2-07 closes the Stage 2 architecture package after the prerequisite documents are reviewed. No task may configure Google OAuth or call YouTube from CI.
