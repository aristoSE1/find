# Defect log

| Defect and impact | Repair | Regression |
| --- | --- | --- |
| Padded exclusion IDs could pass playlist validation without matching their canonical candidate IDs. | Normalize IDs before checking overlap and applying exclusions. [Issue #28](https://github.com/aristoSE1/find/issues/28) · [PR #32](https://github.com/aristoSE1/find/pull/32) | [Planner validation and exclusions](../tests/test_playlist_planning.py) |
| Retries could exceed a budget calculated for only first attempts. | Reserve the full permitted attempt plan before dispatch. [PR #41](https://github.com/aristoSE1/find/pull/41) · [Provider audit](architecture/offline-provider-audit.md) | [MCP retry-budget refusals](../tests/test_mcp_server.py) · [Provider quota contract](../tests/test_provider_quota_contracts.py) |
| String or numeric confirmation could be coerced to a Boolean before the write handler. | Require a strict JSON Boolean at the MCP boundary. [PR #43](https://github.com/aristoSE1/find/pull/43) | [Strict confirmation and zero-write cases](../tests/test_video_to_playlist_evaluation.py) |
| A valid Google loopback callback was rejected because issuer handling did not match the real response. | Accept the expected Google issuer and reject missing, duplicate and foreign issuers. [PR #50](https://github.com/aristoSE1/find/pull/50) | [Loopback issuer cases](../tests/test_oauth_loopback.py) |
| Windows credential storage rejected a pre-encoded payload. | Pass Unicode text to the native write API and decode the returned bytes. [PR #50](https://github.com/aristoSE1/find/pull/50) | [Secure-store cases](../tests/test_secure_store.py) |
| Own-playlist reads on an account without a YouTube channel gave misleading permission guidance. | Map the own-channel error to channel setup guidance. [PR #50](https://github.com/aristoSE1/find/pull/50) | [Authorized MCP error and redaction checks](../tests/test_authorized_mcp.py) · [Authorized adapter cases](../tests/test_authorized_youtube.py) |
| A result limit of one could leave no similar videos when the source occupied the first provider slot. | Scan the bounded discovery pool before excluding and ranking candidates and applying the limit. [PR #50](https://github.com/aristoSE1/find/pull/50) | [Candidate pool regression](../tests/test_video_candidate_pool_regression.py) |

[GitHub issue history](https://github.com/aristoSE1/find/issues?q=is%3Aissue) and the [traceability matrix](traceability.md) link the wider implementation and review history.
