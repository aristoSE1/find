# Stage 1 skill evaluation results

Run date: 14 November 2026  
Review authority: Atharva delegated technical approval and merge decisions to Project Control.  
Baseline: `main` after S2-02, before the first GitHub push.

| Skill | Scenario | Actual evidence | Result |
| --- | --- | --- | --- |
| brain-ingest | Inspect a public source already present in the brain and attempt repeat ingestion | The existing source URL and note were detected in `brain/resources/research`; no duplicate note or log row was created. Eleven grounded notes retain source, requirement, wikilink, and log metadata. | Pass |
| brain-refine | Review the inbox and classification rules | The inbox contains no unresolved note to move. The skill declares source-preserving merge, inbound-link repair, logging, and `needs-review` behavior for conflicts. A live move/merge case remains required when an inbox fixture exists. | Pass with deferred live fixture |
| brain-query | Ask what happens when a workflow exceeds quota and whether a numerical project budget exists | `YouTube quota planning` supports refusal before provider activity. SRS TBD-2 leaves the numerical budget unresolved until Stage 2 measurement. Evidence and inference were distinguished. | Pass |
| local-check | Run repository gates before an MCP server and fake-provider harness exist | Repository validation, Ruff, tests, and package build passed. The skill correctly requires the server/tool steps to be reported as blocked until their documented entry points exist. | Pass for Stage 1 failure behavior; end-to-end deferred |
| video-to-playlist | Invoke before discovery, planning, confirmation, and write tools exist | The skill stops because its tool prerequisites are absent and therefore performs zero writes. Happy-path, refusal, expiry, quota, and prompt-injection cases remain required after S2-07 and implementation. | Pass for Stage 1 failure behavior; end-to-end deferred |

Deferred cases are lifecycle dependencies rather than waived requirements. They remain open in the Stage 2 and Stage 4 plans.
