---
type: research
status: distilled
ingested_by: brain-ingest
ingested: 2026-11-11
source:
  - https://developers.google.com/youtube/data/reference/rest/v3/playlists/insert
  - https://developers.google.com/youtube/data/reference/rest/v3/playlistItems/insert
requirements: [FR-5.3, FR-5.6, FR-5.7, NFR-SAFE-1]
---

# YouTube playlist writes

The official `playlists.insert` method creates a playlist and `playlistItems.insert` adds an item. Google documents a quota cost of 50 units for each method and requires an authorised OAuth scope.

## Project implication

A proposal can estimate the write cost from one playlist creation plus one insertion per item using configurable rules. Creation must persist each outcome because a later insertion can fail after the playlist already exists. See [[MCP tools and human confirmation]], [[YouTube quota planning]], and [[SQLite transaction boundaries]].

