# S3-03b evaluation results

The source-first regression in `tests/test_video_candidate_pool_regression.py` uses the production
MCP client and public adapter with fake responses. It failed on the old limit-one search and passes
with a bounded pool, one hydration batch, one ranked output and an isolated cache namespace.

Issue [#19](https://github.com/aristoSE1/find/issues/19) connects bounded, public video-candidate discovery to the S3-03 offline ranker. It uses deterministic fakes only; it does not add live Google access, OAuth, credentials, caching, playlist work, or channel similarity.

| Case | Expected evidence | Result |
| --- | --- | --- |
| Valid public discovery | Source metadata and a bounded search are preflighted, projected, and ranked | Covered by `tests/test_video_candidate_discovery.py` and `tests/test_mcp_server.py` |
| Empty candidates | A valid source with no eligible candidates returns an empty deterministic result | Covered offline |
| Rejected budget | Combined metadata and search estimate rejects before either provider call | Covered offline with zero fake calls |
| Provider failures | Normalized provider failures produce stable errors and stop later activity | Covered offline |
| Untrusted metadata | Missing optional fields are safe; malformed, private, deleted, unavailable, and invalid candidates are omitted | Covered offline |
| Local MCP workflow | The stdio harness invokes the ranked public fixture without network access | Run through `scripts/mcp_harness.py` in the locked quality workflow |

Locked Python 3.11 evidence is recorded by `uv run --locked --no-sync python scripts/quality.py` before review. The result output contains canonical IDs, scores, and fixed explanation labels only; it does not copy provider text into explanations.
