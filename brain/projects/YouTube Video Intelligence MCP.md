---
type: project
status: active
owners: [Atharva, Vansh, Dev]
created: 2026-11-11
---

# YouTube Video Intelligence MCP

The project provides explainable YouTube discovery, recommendation, analysis, and guarded playlist creation through an MCP server and the official YouTube Data API.

## Stage 1

The active work establishes the SRS, PARA brain, research baseline, agent rules, repository skeleton, lifecycle documents, and CI skeleton. See [[Research index]], [[Security and privacy]], and [[Stage 1 review]].

## Requirement focus

SB-1 through SB-7, SE-1, SE-4, SE-5, SE-8, SK-1, and SK-6.

## S2-05 design session

Issue #5 implements the confirmation and playlist-write design for FR-5.1 through FR-5.8, NFR-SAFE-1 through NFR-SAFE-3, and BR-1 through BR-4. It combines immutable proposals, exact current confirmation, quota preflight, single-use persistence, and per-operation recovery state. See [[MCP tools and human confirmation]], [[YouTube playlist writes]], [[YouTube quota planning]], and [[SQLite transaction boundaries]].

