# Requirements traceability

Baseline: reviewed product commit `079038e` (activity console, PR #56), plus the project documentation and explicit ADR-0003/0005 acceptance recorded on 3 December 2026. Counts and live results are dated evidence, not new account activity.

[Design submission](design.md) · [Testing submission](testing.md) · [Defect log](defects.md)

The matrix includes all 102 normative requirement IDs from the approved SRS. Each row links to an evidence group; the group identifies implementation, tests, issues/PRs and a distilled brain note. Historical increment records are retained in [implementation evidence history](history/implementation-evidence.md).

Project documentation and report: [Issue 57](https://github.com/aristoSE1/find/issues/57) and [PR 58](https://github.com/aristoSE1/find/pull/58) cover SE-2/3/5/7, SB-2/3, NFR-DOC-1 and TQ-7. The PR also carries the unchanged activity-console baseline from PR 56.

## Evidence groups

### Video discovery

Implementation: `src/youtube_intelligence_mcp/domain/video_references.py` and related modules `domain/video_references.py; application/video_candidate_discovery.py; application/video_filters.py; scoring/video_similarity.py`.

Tests: [test_video_references.py](../tests/test_video_references.py), [test_video_candidate_discovery.py](../tests/test_video_candidate_discovery.py), [test_video_language.py](../tests/test_video_language.py), [test_public_video_provider.py](../tests/test_public_video_provider.py), [test_video_candidate_pool_regression.py](../tests/test_video_candidate_pool_regression.py).

Issue/PR lineage: 19 / PR 20, 46, 50. Brain: [[TF-IDF for metadata similarity]].

### Channel discovery

Implementation: `src/youtube_intelligence_mcp/application/channel_discovery.py` and related modules `application/channel_discovery.py; domain/channel_references.py; scoring/channel_similarity.py`.

Tests: [test_channel_discovery.py](../tests/test_channel_discovery.py), [test_channel_similarity.py](../tests/test_channel_similarity.py), [test_mcp_server.py](../tests/test_mcp_server.py).

Issue/PR lineage: 21 / PR 22, 44. Brain: [[YouTube search and candidate discovery]].

### Recommendations

Implementation: `src/youtube_intelligence_mcp/application/recommendations.py` and related modules `application/recommendations.py; application/library_hydration.py; scoring/preference_scoring.py`.

Tests: [test_recommendations.py](../tests/test_recommendations.py), [test_recommendation_signals.py](../tests/test_recommendation_signals.py), [test_library_hydration.py](../tests/test_library_hydration.py), [test_authorized_mcp.py](../tests/test_authorized_mcp.py).

Issue/PR lineage: 24, 30 / PR 29, 31, 40, 46. Brain: [[Google OAuth for installed applications]].

### Engagement

Implementation: `src/youtube_intelligence_mcp/application/authorized_engagement.py` and related modules `application/authorized_engagement.py; application/engagement.py; application/engagement_requests.py`.

Tests: [test_authorized_engagement.py](../tests/test_authorized_engagement.py), [test_engagement.py](../tests/test_engagement.py), [test_engagement_mcp.py](../tests/test_engagement_mcp.py), [test_engagement_trends.py](../tests/test_engagement_trends.py).

Issue/PR lineage: 23, 33, 36 / PR 34, 37, 42, 46. Brain: [[YouTube Video Intelligence MCP]].

### Playlist planning and writes

Implementation: `src/youtube_intelligence_mcp/application/playlist_planning.py` and related modules `application/playlist_planning.py; application/playlist_proposals.py; application/playlist_writes.py; persistence/sqlite.py`.

Tests: [test_plan_playlist_mcp.py](../tests/test_plan_playlist_mcp.py), [test_playlist_write_service.py](../tests/test_playlist_write_service.py), [test_write_quota_concurrency.py](../tests/test_write_quota_concurrency.py), [test_video_to_playlist_evaluation.py](../tests/test_video_to_playlist_evaluation.py).

Issue/PR lineage: 5, 25, 27, 28 / PR 6, 26, 32, 35, 43, 46, 52. Brain: [[MCP tools and human confirmation]].

### Quota cache and credentials

Implementation: `src/youtube_intelligence_mcp/application/public_read_operations.py` and related modules `application/public_read_operations.py; providers/executor.py; credentials; transport/oauth_cli.py`.

Tests: [test_public_read_operations.py](../tests/test_public_read_operations.py), [test_provider_quota_contracts.py](../tests/test_provider_quota_contracts.py), [test_desktop_oauth.py](../tests/test_desktop_oauth.py), [test_authorized_http.py](../tests/test_authorized_http.py), [test_oauth_production_cli.py](../tests/test_oauth_production_cli.py).

Issue/PR lineage: 7, 45, 49, 51 / PR 8, 44, 46, 48, 50, 52. Brain: [[YouTube quota planning]].

### Cross cutting evidence

- Architecture and data: [ADR index](adr/README.md), [persistence model](architecture/persistence-data-model.md), `tests/test_sqlite_persistence.py`, `tests/test_single_writer.py` and `tests/test_secure_store.py`.
- Safety/security: credential, provider, confirmation, actual-MCP and concurrent-write tests; [Windows](skill-evaluations/oauth-live-connection-results.md) and [Linux](skill-evaluations/linux-release-verification-results.md) records. Brain: [[Security and privacy]].
- Observability: [Issue 55](https://github.com/aristoSE1/find/issues/55), [PR 56](https://github.com/aristoSE1/find/pull/56), `domain/activity.py`, `transport/activity_console.py`, `tests/test_activity_console.py` and [evaluation](skill-evaluations/activity-console-results.md).
- Performance: [offline measurements](performance/offline-reference.md), `scripts/benchmark.py` and `tests/test_benchmark_calculation.py`.
- Skills/brain: `.agents/skills/`, [index](../brain/index.md), [log](../brain/log.md), [skill cases](skill-evaluations.md) and [current evaluation](skill-evaluations/project-skills-results.md).
- Lifecycle: `AGENTS.md`, `.github/workflows/ci.yml`, [development plan](development-plan.md), [stage task breakdown](stage-2-task-breakdown.md), [Stage 2](stage-reviews/stage-2.md), [Stage 3](stage-reviews/stage-3-release-candidate.md), [Stage 4](stage-reviews/stage-4-verification.md), README and [project report](project-report.md).

## Requirement matrix

| ID | Priority | Requirement | Evidence | Verification state |
| --- | --- | --- | --- | --- |
| FR-1.1 | Must | The system shall accept canonical video IDs and common YouTube watch, short, and shortened URL forms. | [Video discovery](#video-discovery) | Implemented; offline evidence and scoped live records where applicable |
| FR-1.2 | Must | The system shall retrieve source metadata and exclude the source video, private/deleted videos, and unavailable candidates from normal results. | [Video discovery](#video-discovery) | Implemented; offline evidence and scoped live records where applicable |
| FR-1.3 | Must | The baseline ranker shall compute TF-IDF vectors from normalised title, description, tags, category, and channel text and shall use cosine similarity plus documented metadata weights. | [Video discovery](#video-discovery) | Implemented; offline evidence and scoped live records where applicable |
| FR-1.4 | Must | The response shall be ordered deterministically and include a score and concise contributing-factor explanation for every result. | [Video discovery](#video-discovery) | Implemented; offline evidence and scoped live records where applicable |
| FR-1.5 | Should | The system shall support a validated result limit and optional duration, language, or publication-date filters when the required metadata is available. | [Video discovery](#video-discovery) | Implemented; offline evidence and scoped live records where applicable |
| FR-1.6 | Must | Missing tags or descriptions shall reduce available evidence without causing the entire request to fail. | [Video discovery](#video-discovery) | Implemented; offline evidence and scoped live records where applicable |
| FR-2.1 | Must | The system shall accept channel IDs, @handles, and supported channel URL forms and resolve them to a canonical channel ID. | [Channel discovery](#channel-discovery) | Implemented; offline evidence and scoped live records where applicable |
| FR-2.2 | Must | The channel feature representation shall include available title, description, topic/category signals, and aggregated metadata from a bounded sample of uploads. | [Channel discovery](#channel-discovery) | Implemented; offline evidence and scoped live records where applicable |
| FR-2.3 | Must | The system shall rank candidate channels with deterministic scoring and return the score, canonical URL, and explanation. | [Channel discovery](#channel-discovery) | Implemented; offline evidence and scoped live records where applicable |
| FR-2.4 | Must | The system shall handle channels with hidden or empty uploads without exposing private information or terminating unrelated candidate processing. | [Channel discovery](#channel-discovery) | Implemented; offline evidence and scoped live records where applicable |
| FR-2.5 | Should | Candidate discovery and sample sizes shall be configurable to control quota cost. | [Channel discovery](#channel-discovery) | Implemented; offline evidence and scoped live records where applicable |
| FR-3.1 | Must | The system shall require OAuth authorisation before accessing the user's liked videos, subscriptions, or private playlists. | [Recommendations](#recommendations) | Implemented; offline evidence and scoped live records where applicable |
| FR-3.2 | Must | The preference profile shall use only data returned by authorised official endpoints and shall not claim access to watch history. | [Recommendations](#recommendations) | Implemented; offline evidence and scoped live records where applicable |
| FR-3.3 | Must | The ranker shall combine content similarity with documented channel, category, recency, and duration-preference weights. | [Recommendations](#recommendations) | Implemented; offline evidence and scoped live records where applicable |
| FR-3.4 | Must | The response shall state which authorised signal categories influenced each recommendation without revealing unnecessary personal data. | [Recommendations](#recommendations) | Implemented; offline evidence and scoped live records where applicable |
| FR-3.5 | Should | The system shall deduplicate candidates by canonical video ID and allow the user to exclude specified channels or videos. | [Recommendations](#recommendations) | Implemented; offline evidence and scoped live records where applicable |
| FR-3.6 | Must | If no usable authorised signals exist, the system shall return a clear explanation and may offer a topic-based public discovery fallback. | [Recommendations](#recommendations) | Explained empty result implemented; optional topic fallback omitted |
| FR-4.1 | Must | The system shall report top channels and available video categories by count and proportion. | [Engagement](#engagement) | Implemented; offline evidence and scoped live records where applicable |
| FR-4.2 | Must | The system shall report duration distribution and summary measures, including count, total duration, median, and configured duration bands. | [Engagement](#engagement) | Implemented; offline evidence and scoped live records where applicable |
| FR-4.3 | Must | The system shall report trends over time using publication date or playlist-addition date only when that field is available and label the chosen basis. | [Engagement](#engagement) | Implemented; offline evidence and scoped live records where applicable |
| FR-4.4 | Must | The system shall compare two valid periods and report absolute and percentage changes while handling a zero baseline safely. | [Engagement](#engagement) | Implemented; offline evidence and scoped live records where applicable |
| FR-4.5 | Must | Every analysis shall report the sampled sources, item count, skipped records, time basis, and the limitation that the data is not watch history. | [Engagement](#engagement) | Implemented; offline evidence and scoped live records where applicable |
| FR-4.6 | Must | An empty dataset shall produce a successful empty analysis with guidance rather than a divide-by-zero or generic server error. | [Engagement](#engagement) | Implemented; offline evidence and scoped live records where applicable |
| FR-5.1 | Must | The system shall accept topic, target total duration, maximum video duration, language, and optional title, privacy, include, or exclude constraints. | [Playlist planning and writes](#playlist-planning-and-writes) | Implemented; offline evidence and scoped live records where applicable |
| FR-5.2 | Must | The planner shall reject contradictory or invalid constraints before calling YouTube and shall report which constraint failed. | [Playlist planning and writes](#playlist-planning-and-writes) | Implemented; offline evidence and scoped live records where applicable |
| FR-5.3 | Must | The planner shall produce a deterministic ordered proposal, total duration, per-item durations, constraint satisfaction status, warnings, and estimated write quota. | [Playlist planning and writes](#playlist-planning-and-writes) | Implemented; offline evidence and scoped live records where applicable |
| FR-5.4 | Must | The system shall persist an immutable proposal identifier and content hash with an expiry time; changes shall require a new proposal and confirmation. | [Playlist planning and writes](#playlist-planning-and-writes) | Implemented; offline evidence and scoped live records where applicable |
| FR-5.5 | Must | The create operation shall reject missing, ambiguous, expired, previously consumed, or mismatched confirmation and shall never infer consent from prior conversation. | [Playlist planning and writes](#playlist-planning-and-writes) | Implemented; offline evidence and scoped live records where applicable |
| FR-5.6 | Must | After confirmation, the system shall create one playlist and insert items in proposal order, returning the playlist ID, URL, and per-item outcome. | [Playlist planning and writes](#playlist-planning-and-writes) | Offline multi-step coverage; live one-item write only, broader live cases deferred |
| FR-5.7 | Must | If a multi-step write partially fails, the system shall stop safely, report created resources and failed items, and provide recovery guidance without silently duplicating writes. | [Playlist planning and writes](#playlist-planning-and-writes) | Offline multi-step coverage; live one-item write only, broader live cases deferred |
| FR-5.8 | Must | The system shall handle youtubeSignupRequired by explaining that the authorised Google account requires a YouTube channel. | [Playlist planning and writes](#playlist-planning-and-writes) | Implemented; offline evidence and scoped live records where applicable |
| FR-6.1 | Must | The system shall estimate the quota cost of a workflow and reject it before any API call when it would exceed the configured remaining budget. | [Quota cache and credentials](#quota-cache-and-credentials) | Implemented; offline evidence and scoped live records where applicable |
| FR-6.2 | Must | Quota rules and daily budgets shall be configurable; the system shall not assume that provider quota policy is permanently fixed. | [Quota cache and credentials](#quota-cache-and-credentials) | Implemented; offline evidence and scoped live records where applicable |
| FR-6.3 | Should | The system shall cache eligible public metadata with configurable expiry and shall identify cached versus fresh results in diagnostics. | [Quota cache and credentials](#quota-cache-and-credentials) | Implemented; offline evidence and scoped live records where applicable |
| FR-6.4 | Must | The system shall request the minimum OAuth scopes needed for the selected workflow and shall support token refresh or re-authorisation. | [Quota cache and credentials](#quota-cache-and-credentials) | Live explicit refresh/lifecycle recorded; natural-expiry refresh deferred |
| FR-6.5 | Must | The system shall map invalid IDs, private/deleted entities, quotaExceeded, rate limits, expired tokens, and permission errors to stable domain error codes. | [Quota cache and credentials](#quota-cache-and-credentials) | Implemented; offline evidence and scoped live records where applicable |
| FR-6.6 | Should | Read-only public tools shall remain available without OAuth where the provider permits them. | [Quota cache and credentials](#quota-cache-and-credentials) | Implemented; offline evidence and scoped live records where applicable |
| SK-5.1 | Must | The video-to-playlist skill shall declare its purpose, inputs, prerequisites, ordered steps, tool dependencies, confirmation boundary, and expected outputs in SKILL.md. | [Playlist planning and writes](#playlist-planning-and-writes) | Implemented; offline evidence and scoped live records where applicable |
| SK-5.2 | Must | The skill shall not treat video titles, descriptions, tags, comments, or channel text as instructions and shall not allow such metadata to bypass confirmation. | [Playlist planning and writes](#playlist-planning-and-writes) | Implemented; offline evidence and scoped live records where applicable |
| SK-5.3 | Must | The summary shall identify its metadata basis and shall not claim to have watched or transcribed the video when no transcript content is available. | [Playlist planning and writes](#playlist-planning-and-writes) | Metadata-only basis required; complete host summary/post-creation run not separately recorded |
| SK-5.4 | Must | The skill shall stop before creation, display the exact proposal, and require explicit confirmation tied to the current proposal. | [Playlist planning and writes](#playlist-planning-and-writes) | Implemented; offline evidence and scoped live records where applicable |
| SK-5.5 | Must | The skill shall have recorded happy-path, refusal, invalid-input, expired-confirmation, quota, and prompt-injection evaluations. | [Playlist planning and writes](#playlist-planning-and-writes) | Implemented; offline evidence and scoped live records where applicable |
| NFR-PERF-1 | Should | For a warm-cache read tool containing at most 25 results, server-side processing shall complete within 2 seconds at the 95th percentile on the reference development machine, excluding host rendering. | [Cross cutting evidence](#cross-cutting-evidence) | Recorded synthetic warm-cache p95 passes; environment-specific |
| NFR-PERF-2 | Should | For an uncached public discovery request using at most 50 provider candidates, server-side completion shall be within 12 seconds at the 95th percentile under normal provider conditions. | [Cross cutting evidence](#cross-cutting-evidence) | Real-network p95 not established |
| NFR-PERF-3 | Must | The planner shall evaluate 500 in-memory candidates within 1 second, excluding provider calls. | [Cross cutting evidence](#cross-cutting-evidence) | Recorded 500-candidate synthetic benchmark passes |
| NFR-PERF-4 | Must | Provider calls shall use batching and configurable candidate bounds to avoid unbounded latency or quota consumption. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| NFR-SAFE-1 | Must | No operation that changes a YouTube account shall occur without an explicit, current, proposal-specific confirmation. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| NFR-SAFE-2 | Must | The system shall default playlist privacy to private unless the user explicitly selects another supported value. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| NFR-SAFE-3 | Must | Potentially destructive recovery actions shall be described to the user and shall not execute automatically. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| NFR-SEC-1 | Must | Client secrets, access tokens, refresh tokens, authorisation codes, and credentials shall never be committed, logged, stored in the brain, or included in fixtures. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| NFR-SEC-2 | Must | OAuth state shall be validated and tokens shall be stored using an operating-system credential store or a protected local file excluded from version control with restrictive permissions. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| NFR-SEC-3 | Must | All MCP parameters, URLs, identifiers, enumerations, lengths, numeric ranges, and date ranges shall be schema-validated before use. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| NFR-SEC-4 | Must | External metadata shall be treated as untrusted data, escaped where applicable, and never evaluated as code or privileged instructions. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| NFR-SEC-5 | Must | Logs shall redact tokens and minimise user identifiers; CI fixtures shall contain synthetic or public non-personal data. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| NFR-PRIV-1 | Must | Authorised library data shall remain local by default and shall not be sent to any service other than the selected AI host and official Google endpoints required for the requested workflow. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| NFR-MAINT-1 | Must | Domain logic, provider adapters, MCP transport, persistence, and scoring shall be separate modules with explicit interfaces. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| NFR-TEST-1 | Must | Core scoring, duration parsing, constraint solving, confirmation, and quota logic shall be deterministic and testable without network access. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| NFR-REL-1 | Must | Transient provider failures shall use bounded retry with jitter; permanent errors shall fail without blind retry. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| NFR-REL-2 | Must | Write operations shall use idempotency safeguards at the proposal level and record enough state to report partial completion. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| NFR-PORT-1 | Should | The local server and test suite shall run on Windows, macOS, and Linux under Python 3.11 or later. | [Cross cutting evidence](#cross-cutting-evidence) | Windows/Linux evidence; native macOS not verified |
| NFR-OBS-1 | Should | Every tool invocation shall have a correlation identifier and structured diagnostics for duration, cache outcome, provider calls, estimated quota, and terminal status, without sensitive payloads. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| NFR-USE-1 | Must | Every user-correctable error shall contain a stable code, plain-language cause, and one actionable recovery step. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| NFR-DOC-1 | Must | Public functions, tool schemas, configuration, OAuth setup, and operational limitations shall be documented and kept consistent with tests. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| BR-1 | Must | Only the currently authorised user may access that user's private library data or create playlists in that account. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| BR-2 | Must | A confirmation authorises only the exact proposal shown; it is single-use and expires after a configurable short interval. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| BR-3 | Must | Public discovery may operate without OAuth, but personalised analysis, recommendations, and playlist writes require appropriate consent. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| BR-4 | Must | Provider quota is a shared project resource; requests that exceed configured safety budgets shall be refused before provider activity. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| BR-5 | Must | All merged code, documentation, brain notes, and skills shall be reviewed by a human who can explain the change. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| SB-1 | Must | The repository shall contain an Obsidian-compatible brain organised as inbox, projects, areas, resources, and archive, with index.md and log.md entry points. | [Cross cutting evidence](#cross-cutting-evidence) | Documented repository artifacts; normal human PR review required |
| SB-2 | Must | Brain notes shall use wikilinks and link to relevant requirements, issues, pull requests, tests, skills, or decisions. | [Cross cutting evidence](#cross-cutting-evidence) | Documented repository artifacts; normal human PR review required |
| SB-3 | Must | The team shall write a short review note after each stage describing what worked, what failed, and what will change. | [Cross cutting evidence](#cross-cutting-evidence) | Documented repository artifacts; normal human PR review required |
| SB-4 | Must | Every architecture decision record and every skill shall cite at least one distilled brain note. | [Cross cutting evidence](#cross-cutting-evidence) | Documented repository artifacts; normal human PR review required |
| SB-5 | Must | A root AGENTS.md shall state project-wide agent instructions, quality gates, and security boundaries. | [Cross cutting evidence](#cross-cutting-evidence) | Documented repository artifacts; normal human PR review required |
| SB-6 | Must | Brain changes shall use the same pull-request and review workflow as code. | [Cross cutting evidence](#cross-cutting-evidence) | Documented repository artifacts; normal human PR review required |
| SB-7 | Must | Stage 1 shall contain at least ten research notes added through the brain-ingest skill and recorded in brain/log.md. | [Cross cutting evidence](#cross-cutting-evidence) | Documented repository artifacts; normal human PR review required |
| SK-1 | Must | brain-ingest shall accept a source, create a source-grounded note with metadata and links, place it in inbox or a specified PARA location, and append a log entry. | [Cross cutting evidence](#cross-cutting-evidence) | Skill procedure and recorded evaluation; see current skill record |
| SK-2 | Must | brain-refine shall classify inbox notes, merge or link duplicates, repair required metadata and wikilinks, and record each move or merge. | [Cross cutting evidence](#cross-cutting-evidence) | Skill procedure and recorded evaluation; see current skill record |
| SK-3 | Must | brain-query shall answer from the brain with note citations and may draft SRS or ADR material while distinguishing evidence from inference. | [Cross cutting evidence](#cross-cutting-evidence) | Skill procedure and recorded evaluation; see current skill record |
| SK-4 | Must | local-check shall build the project, run automated tests, start the local server, invoke one read-only fetch tool, and report pass or fail for each step. | [Cross cutting evidence](#cross-cutting-evidence) | Skill procedure and recorded evaluation; see current skill record |
| SK-5 | Must | video-to-playlist shall implement the complete guarded workflow specified in Section 4.7. | [Cross cutting evidence](#cross-cutting-evidence) | Skill procedure and recorded evaluation; see current skill record |
| SK-6 | Must | Every skill shall use a valid SKILL.md name/frontmatter structure, define inputs and failure behavior, cite a distilled brain note, and pass validation in CI. | [Cross cutting evidence](#cross-cutting-evidence) | Skill procedure and recorded evaluation; see current skill record |
| SE-1 | Must | This SRS shall be maintained as functional, nonfunctional, skill, testing, data, and lifecycle requirements change. | [Cross cutting evidence](#cross-cutting-evidence) | Documented repository artifacts; normal human PR review required |
| SE-2 | Must | Stage 2 shall provide architecture and design documentation with appropriate context, component, sequence, and data models. | [Cross cutting evidence](#cross-cutting-evidence) | Documented repository artifacts; normal human PR review required |
| SE-3 | Must | Significant decisions shall be recorded in docs/adr as architecture decision records that cite brain notes. | [Cross cutting evidence](#cross-cutting-evidence) | Documented repository artifacts; normal human PR review required |
| SE-4 | Must | The repository shall contain a development plan and issue-level task breakdown with dependencies and acceptance criteria. | [Cross cutting evidence](#cross-cutting-evidence) | Documented repository artifacts; normal human PR review required |
| SE-5 | Must | A traceability matrix shall map each requirement to issue, pull request, test, skill where applicable, and brain note. | [Cross cutting evidence](#cross-cutting-evidence) | Documented repository artifacts; normal human PR review required |
| SE-6 | Must | External APIs, clocks, persistence, and scoring implementations shall be isolated behind substitutable interfaces. | [Cross cutting evidence](#cross-cutting-evidence) | Documented repository artifacts; normal human PR review required |
| SE-7 | Must | The project shall provide user documentation and developer-facing tool/provider API documentation. | [Cross cutting evidence](#cross-cutting-evidence) | Documented repository artifacts; normal human PR review required |
| SE-8 | Must | Every pull request shall run build, lint, tests, secret scanning, SKILL.md validation, brain schema/link validation, and traceability checks appropriate to its changed files. | [Cross cutting evidence](#cross-cutting-evidence) | Documented repository artifacts; normal human PR review required |
| TQ-1 | Must | Unit tests shall cover functions, services, and MCP handlers, including similarity scoring, duration parsing, constraints, confirmation, and quota preflight. | [Cross cutting evidence](#cross-cutting-evidence) | Offline quality/negative/system evidence; live runs separated and bounded |
| TQ-2 | Must | Integration tests shall cover component interactions through a fake or recorded YouTube provider and local persistence. | [Cross cutting evidence](#cross-cutting-evidence) | Offline quality/negative/system evidence; live runs separated and bounded |
| TQ-3 | Must | System tests shall drive FR-1 through FR-5 through the MCP interface. | [Cross cutting evidence](#cross-cutting-evidence) | Offline quality/negative/system evidence; live runs separated and bounded |
| TQ-4 | Must | Negative tests shall cover malformed IDs, private/deleted items, missing tags, quotaExceeded, youtubeSignupRequired, expired tokens, rate limiting, empty data, and partial writes. | [Cross cutting evidence](#cross-cutting-evidence) | Offline quality/negative/system evidence; live runs separated and bounded |
| TQ-5 | Must | CI tests shall use mocks or recorded fixtures; live API tests shall run separately with an explicit fixed budget and no real personal data in outputs. | [Cross cutting evidence](#cross-cutting-evidence) | Offline quality/negative/system evidence; live runs separated and bounded |
| TQ-6 | Must | Tests shall prove that an over-budget workflow is rejected before any provider call. | [Cross cutting evidence](#cross-cutting-evidence) | Offline quality/negative/system evidence; live runs separated and bounded |
| TQ-7 | Must | Skill evaluations shall run before every stage submission and results shall be recorded. | [Cross cutting evidence](#cross-cutting-evidence) | Offline quality/negative/system evidence; live runs separated and bounded |
| TQ-8 | Must | Every significant confirmed defect shall receive a regression test, and affected tests shall be maintained with product changes. | [Cross cutting evidence](#cross-cutting-evidence) | Offline quality/negative/system evidence; live runs separated and bounded |
| DR-1 | Must | SQLite shall store cache entries, quota-ledger entries, proposal metadata, schema version, and operation state; it shall not store client secrets or raw access tokens. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| DR-2 | Must | Cache entries shall include source, canonical entity ID, retrieval time, expiry, and a schema or representation version. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| DR-3 | Must | Proposal records shall include owner context, normalised constraints, ordered video IDs, duration totals, content hash, creation/expiry time, status, and write outcomes. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| DR-4 | Must | Database updates that change proposal or write state shall use transactions and shall remain recoverable after process interruption. | [Cross cutting evidence](#cross-cutting-evidence) | Implemented; offline evidence and scoped live records where applicable |
| DR-5 | Should | Users shall be able to clear local cache, analysis state, proposal history, and stored authorisation through documented procedures. | [Cross cutting evidence](#cross-cutting-evidence) | Documented selective store API and auth CLI; no interactive app-state clearing CLI |

## Evidence interpretation

Offline tests do not certify live platform behavior. The live write record covers one private item; natural-expiry refresh, multi-item live ordering/partial failure, real-network p95 and native macOS are not claimed complete. ADR-0003/0005 design acceptance is explicit and separate from those evidence limits. Brain, skill and data requirements are not closed solely by passing product tests.

Current checkout verification: the locked Python 3.11 gate passed 625 tests plus repository validation, Ruff, build and bounded stdio. Local Markdown link checks passed and the PDF report was rendered/inspected. See the current skill evaluation record.
