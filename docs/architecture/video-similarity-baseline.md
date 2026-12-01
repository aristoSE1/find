# S3-03 offline video-similarity baseline

Discovery requests the configured bounded candidate pool independently of the requested result
limit. Source and unavailable records are excluded and eligible candidates ranked before the MCP
response applies its output limit. Hydration remains a single batch of at most 50 canonical IDs.

Issue [#17](https://github.com/aristoSE1/find/issues/17) implements the deterministic, offline core of FR-1.3, FR-1.4, and FR-1.6. It deliberately does not add candidate discovery, provider calls, caching, OAuth, persistence, or an MCP handler.

## Boundary

`application/video_similarity.py` maps the typed `VideoMetadata` projection from S3-02 into a provider-free `VideoSimilarityDocument`. `scoring/video_similarity.py` owns normalization, corpus construction, TF-IDF, cosine scoring, ordering, duplicate exclusion, and fixed-label explanations. The scoring module has no provider, OAuth, persistence, transport, or network dependency.

The application mapper revalidates every video ID as a canonical `VideoReference` before it reaches the scorer. It handles malformed optional metadata defensively, and it passes only title, description, tags, category ID, and channel title into the core. It neither exposes nor uses raw provider payloads.

## Deterministic algorithm

For the source and eligible candidates, the ranker performs the following steps:

1. Remove the source ID and collapse duplicates by canonical ID. When duplicate IDs have different metadata, select the lexicographically smallest normalized five-field signature, so input order cannot alter the result.
2. Normalize each field with Unicode NFKC and case folding, then tokenize it with the same standard-library tokenizer.
3. Build a fixed in-memory corpus from the source plus selected candidates. Calculate one TF-IDF vector space per metadata field, using `log((N + 1) / (df + 1)) + 1` IDF.
4. Calculate cosine similarity separately for title, description, tags, category, and channel. Combine them as a weighted mean.
5. Sort descending by score and then ascending canonical video ID. Every result has two fixed labels for its largest positive contributions, or `no_shared_metadata` when no field overlaps. Labels never echo untrusted metadata.

The default validated weights are:

| Field | Weight |
| --- | ---: |
| Title | 0.35 |
| Description | 0.25 |
| Tags | 0.20 |
| Category | 0.10 |
| Channel | 0.10 |

Custom weights must be finite, non-negative numbers with at least one positive value. The weighted mean keeps the score within `[0, 1]`, even when a caller supplies a different positive scale.

Empty or missing descriptions and tags become empty evidence, producing zero contribution for those fields rather than an error. This keeps ranking deterministic while allowing incomplete public metadata.

## Evidence and next integration

The approach follows [[TF-IDF for metadata similarity]] and [[Cosine similarity and deterministic ranking]]. Unit tests cover field use, normalization, deterministic score ties, source and duplicate exclusion, empty optional metadata, fixed explanations, invalid weights, and canonical metadata IDs.

Candidate discovery and the `find_similar_videos` MCP response remain separate future work. Their integration must pass a candidate set to `VideoSimilarityService`; this baseline must not trigger provider activity itself.
