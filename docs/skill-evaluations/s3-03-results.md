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

Locked Python 3.11 evidence: `uv sync --locked --python 3.11` completed, then `uv run --locked --no-sync python scripts/quality.py` passed repository validation, Ruff, 130 pytest tests, the package build, and the stdio harness. The quality runner's Windows timeout cleanup was repaired after its existing descendant-process regression test reproduced a live child process; the focused regression and full locked quality run now pass. The build emitted the existing setuptools `project.license` deprecation warning only.
