# Offline channel similarity baseline

Issue #21 covers FR-2.1 through FR-2.5. The application resolves the source, discovers candidates and builds each scoring document from public channel and upload metadata.

The scorer reuses the video TF-IDF and cosine implementation. It normalizes Unicode and case, scores each field independently, and combines the scores using title 0.15, description 0.25, topics 0.20, categories 0.15 and upload metadata 0.25. These initial weights are implementation choices for review, grounded in [[TF-IDF for metadata similarity]] and [[Cosine similarity and deterministic ranking]]. Scores describe relative metadata similarity within the supplied corpus.

The source is excluded. Duplicate IDs use the lexicographically smallest metadata signature, and ties sort by ID. Empty metadata yields zero contribution. Explanations use fixed labels rather than provider text.

## MCP discovery workflow

The existing `find_similar_channels` tool accepts a channel ID, @handle, or HTTPS YouTube /channel/ID or /@handle URL in `source_url`. It returns the canonical source and a ranked list with each channel’s ID, URL, title, score and explanation.

The application reads the source profile using channels.list, samples the uploads playlist with playlistItems.list and retrieves public video snippets in a single videos.list batch per channel. It searches for channels using the source topic names, falling back to its title or upload text, then batches candidate profile retrieval. Missing or inaccessible uploads leave the channel eligible on its profile evidence. Quota and permission errors propagate to the MCP client.

Before the first read the service estimates an upper bound of two profile requests, one search and up to two upload-related reads for the source and each candidate. A zero upload sample removes the latter reads. The integrated workflow reserves its bounded retry allowance and uses both per-invocation limits and the shared durable daily ledger with configured operation costs. The local estimate does not track the Google project's daily counters.

## Running the tool

The default stdio command uses deterministic fixtures. Call `find_similar_channels` with `{"source_url":"@SystemsLab","limit":2}` to exercise the complete workflow offline. For public YouTube data, supply a restricted YouTube Data API v3 key via the MCP host environment variable `YOUTUBE_API_KEY` and launch `youtube-intelligence-mcp --live-channels`. Configure the search bound with `--channel-candidates` (1–50, default 10), recent uploads per channel with `--channel-upload-sample` (0–50, default 3), and the per-call budget with `--read-budget` (default 100). Sampling and ranking use public metadata only.

Channel discovery reserves the worst-case call sequence for up to three attempts per read. Only transient provider failures are retried. See the [offline provider audit](offline-provider-audit.md) for quota and retry evidence.
