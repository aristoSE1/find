# YouTube Video Intelligence MCP Server

A local-first Model Context Protocol server for explainable YouTube discovery, analysis, recommendations, and guarded playlist creation through the official YouTube Data API v3.

## Project status

Stage 1 establishes requirements, project knowledge, repository structure, engineering rules, traceability, and continuous integration. Product features begin in later stages.

## Core constraints

- Use only official YouTube Data API v3 and Google OAuth endpoints.
- Compute similarity locally from metadata using a TF-IDF, cosine-similarity, and weighted-feature baseline.
- Keep provider access behind replaceable interfaces.
- Estimate quota before provider calls.
- Require explicit, proposal-specific confirmation before playlist creation.
- Never commit credentials, tokens, or private account data.

## Repository map

- `output/documents/` contains the approved Stage 1 SRS.
- `brain/` contains the Obsidian-compatible PARA knowledge base.
- `docs/` contains planning, decisions, and traceability records.
- `.agents/skills/` contains reusable project skills.
- `src/youtube_intelligence_mcp/` defines the future package boundaries.
- `tests/` contains offline automated checks.

## Local validation

Use Python 3.11 or later.

```powershell
python -m pip install -e ".[dev]"
python scripts/validate_repository.py
ruff check .
pytest
python -m build
```

The Stage 1 validation suite is offline and does not contact YouTube or Google.

## Team

Atharva, Vansh, and Dev.

