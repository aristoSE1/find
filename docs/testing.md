# Project Submission 3 · Testing

The [test suite](../tests/) covers unit, integration and MCP system behavior for FR-1 through FR-5, with FR-6 checks for authorization, quota, cache and provider errors. GitHub CI uses synthetic fixtures, mocked HTTP, injected clocks, fake authorization and disposable SQLite. The separate live records retain only scoped observations. [Traceability matrix](traceability.md)

## Plan and test cases

| Level | Case and expected result | Automated coverage |
| --- | --- | --- |
| Unit | Parse supported durations and canonical video references, reject invalid forms, and rank and plan deterministically under valid constraints. | [Durations](../tests/test_durations.py) · [References](../tests/test_video_references.py) · [Playlist constraints](../tests/test_playlist_planning.py) |
| Integration | Normalize fake Google responses, hydrate bounded metadata, settle actual attempts, and serve eligible cached results within TTL. | [Public adapter](../tests/test_public_video_provider.py) · [Authorized adapter](../tests/test_authorized_youtube.py) · [Cache and ledger](../tests/test_public_read_operations.py) |
| System · FR-1 | Discover, rank and filter similar videos through MCP. Assert eligible results are selected before the output limit. | [Video MCP and fake HTTP](../tests/test_public_video_provider.py) · [Candidate pool regression](../tests/test_video_candidate_pool_regression.py) |
| System · FR-2 | Invoke channel similarity through MCP and check ranked output from bounded fixtures. | [MCP tool tests](../tests/test_mcp_server.py) · [Offline stdio harness](../scripts/mcp_harness.py) |
| System · FR-3 | Invoke recommendations through MCP with fake authorized data and verify quota and safe result projections. | [Authorized MCP tests](../tests/test_authorized_mcp.py) · [Offline stdio harness](../scripts/mcp_harness.py) |
| System · FR-4 | Analyze supplied and authorized library samples through MCP. Check aggregation, comparison periods, and bounds. | [Engagement MCP](../tests/test_engagement_mcp.py) · [Authorized MCP tests](../tests/test_authorized_mcp.py) |
| System · FR-5 | Present the exact private proposal, confirm once, insert fixture items in order, reject replay, and preserve failure outcomes. | [Playlist MCP planning](../tests/test_plan_playlist_mcp.py) · [Product skill cases](../tests/test_video_to_playlist_evaluation.py) · [Write service](../tests/test_playlist_write_service.py) |
| Negative | Refuse malformed IDs and insufficient quota before I/O. Map signup-required and rate-limit failures safely. | [Public adapter](../tests/test_public_video_provider.py) · [Provider policy](../tests/test_provider_quota_contracts.py) · [Authorized MCP](../tests/test_authorized_mcp.py) |
| Security | Reject wrong callback issuers, stale owners, unauthorized requests, malformed confirmation types and untrusted text that tries to authorize a write. | [OAuth callbacks](../tests/test_oauth_loopback.py) · [Credential sessions](../tests/test_credential_sessions.py) · [Product skill cases](../tests/test_video_to_playlist_evaluation.py) |

## Execution results

Using uv 0.13.4 and Python 3.11, run from the repository root:

```text
uv sync --locked --python 3.11
uv run --locked --no-sync python scripts/quality.py
```

The locked Linux run at `8e0dd24` passed 625 tests, repository validation, Ruff, package build and the six-tool offline stdio harness. [Project skill and execution evidence](skill-evaluations/project-skills-results.md)

## Skill evaluations and defect log

- [Video-to-playlist skill](../skills/video-to-playlist/SKILL.md) and [synthetic test outcomes](skill-evaluations/sk-5-5-video-to-playlist-results.md) cover confirmation, refusal, invalid input, expiry, quota and untrusted metadata. The [Linux evidence](skill-evaluations/linux-release-verification-results.md) records the synthetic host observations and one separate confirmed live write. Natural-expiry refresh and multi-item live order were deferred.
- [Brain and local-check evaluation results](skill-evaluations/project-skills-results.md) record the fixture runs for ingestion, refinement, grounded queries and the locked offline gate.
- [Defect log and regression tests](defects.md), [requirements traceability](traceability.md), [Obsidian vault](../brain/index.md) and [Stage 3 review note](../brain/projects/Stage%203%20Testing%20Review.md).
