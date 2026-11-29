# Offline provider audit

This FR-6 audit starts from main at `9ef1a14`. The table records the baseline before this change. Tests use synthetic providers. Google OAuth and live verification are separate work.

| MCP tool | Provider operations | Baseline quota and retries | Stable errors and existing evidence |
| --- | --- | --- | --- |
| `find_similar_videos` | Source video metadata, then one bounded public search | Both reads preflighted together. **Gap:** up to three attempts per operation were priced as one each. | Normalized failures map to domain errors. Discovery and MCP tests cover quota refusal, invalid inputs and provider errors. |
| `find_similar_channels` | Resolve source profile, channel search, batch candidate profiles, optional upload listing and video metadata for source and each candidate | Maximum call sequence preflighted. Each call had one attempt. **Gap:** transient read failures stopped the workflow. | Quota, rate limit, permission, missing entity and transient failures have normalized mappings. Hidden uploads fall back to channel metadata. Existing tests cover preflight, sampling and adapter mapping. |
| `recommend_videos` | Authorized library read, then a bounded public search if usable signals exist | Authorizes before reads. Reserves the maximum attempts for both operations. | Shared provider-error mapping. MCP and recommendation tests cover authorization, retry bounds, quota refusal and no search for empty signals. |
| `analyze_engagement` | Default legacy fixture makes no external I/O. The injected legacy capability can supply one metadata read. The FR-4 offline engine makes no provider calls. | Legacy callback has single-read preflight and one attempt. | Common MCP error envelope. Engagement engine tests use supplied rows. The FR-4 wiring owns the tool contract and its MCP tests. |
| `plan_playlist` | Source video metadata and bounded public search. Proposal persistence is local. A later write is estimated separately. | **Gap:** shares similarity discovery's under-reservation. Preflights eventual writes against the write budget before storing a nonempty proposal. | Discovery and quota failures map to stable errors. Playlist MCP tests cover invalid input, read and write quota refusal, and empty plans. |
| `create_playlist` | One create and one insertion per item in the confirmed proposal | Full write quota preflight before claiming the proposal. A failed or uncertain write is never retried. | Stable confirmation, expiry, consumed proposal and partial-write errors. Write service and skill-evaluation tests cover preflight, order, recovery and replay refusal. |

The quota and proposal resources perform no provider I/O. The accepted ADR-0002 write behavior remains the reference for confirmation and recovery. The [SK-5.5 evaluation record](../skill-evaluations/sk-5-5-video-to-playlist-results.md) documents the separate confirmation schema regression and its fix.

## Changes verified offline

The shared read executor now reserves every allowed attempt for each logical read. Similarity and playlist discovery reserve three attempts per operation in the MCP composition. Recommendations reserve the same budget as before because their caller no longer multiplies the operation list. A reservation is a worst-case estimate and can exceed the calls actually made.

Channel discovery uses the existing bounded retry executor for every read, including profile, upload, and batched video reads. It reserves the configured cost for every possible attempt before resolving the source. Permanent failures are never retried. The public video paths also preserve fractional retry guidance through stable domain errors.

The FR-4 wiring can proceed in parallel because this change leaves `transport/server.py` untouched. The legacy fixture path stays at one preflighted operation and one attempt. Live endpoint cost configuration, real authorization, and the related adapter behavior need separate verification.

## Public caching

FR-6.3 is a Should requirement. SQLite already has versioned cache entries keyed by source and canonical entity ID, expiry checks with a caller-supplied time, and an explicit cleanup operation. Persistence tests cover these behaviors. None of the audited MCP read paths consult that cache or report hit and miss diagnostics.

Use a separate integration PR to define the public cache boundary and quota accounting together. Start with canonical public video metadata and an injected TTL and clock. Keep search and channel sample keys separate from entity keys. Decide how a hit changes worst-case reservation before exposing savings in diagnostics. Add offline miss, hit, expiry, failure and authorization-isolation tests. Cache only projected public data. Authorized library records and credentials stay outside the public cache.
