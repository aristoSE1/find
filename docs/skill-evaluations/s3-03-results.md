# S3-03 evaluation results

Issue [#17](https://github.com/aristoSE1/find/issues/17) evaluation covers the offline, deterministic video-metadata similarity baseline. It does not claim candidate discovery, live YouTube access, OAuth, persistence, caching, or MCP-tool integration.

| Case | Expected evidence | Result |
| --- | --- | --- |
| Five-field baseline | TF-IDF and cosine combine title, description, tags, category, and channel with validated weights | Covered by `tests/test_video_similarity.py` |
| Deterministic ordering | Equal scores order by canonical video ID | Covered offline |
| Source and duplicates | Source is excluded and duplicate selection is input-order independent | Covered offline |
| Incomplete metadata | Empty tags and descriptions reduce evidence without failure | Covered offline |
| Safe explanations | Results expose fixed labels rather than untrusted provider text | Covered offline |
| Existing local MCP contract | Synthetic composition remains read-only and does not contact Google | Passed by `scripts/mcp_harness.py` |

Python 3.11 evidence: repository validation passed, Ruff passed, 130 pytest tests passed, and the package build completed. The isolated build emitted the existing setuptools `project.license` deprecation warning only. The managed restricted environment can block local socket startup and isolated-build dependency retrieval; bounded reruns with normal local access passed, so neither condition is treated as a product failure.
