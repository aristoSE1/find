---
type: research
status: distilled
ingested_by: brain-ingest
ingested: 2026-11-11
source: https://developers.google.com/youtube/data/reference/rest/v3/search/list
requirements: [FR-1.2, FR-2.5, FR-6.1]
---

# YouTube search and candidate discovery

The official `search.list` method can return videos, channels, and playlists matching a query, and its parameters can restrict the resource type and result set. Search results are identifiers and summaries, so candidate discovery must be followed by bounded metadata retrieval.

## Project implication

Search is a quota-sensitive candidate generator rather than the similarity engine. The server should bound calls, request a single resource type, preflight cost, and rank locally. See [[YouTube quota planning]] and [[YouTube video metadata retrieval]].

