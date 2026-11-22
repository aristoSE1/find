# Offline channel similarity baseline

Issue #21 implements a provider-free scoring core for FR-2.2 and part of FR-2.3. The caller supplies channel IDs, titles, descriptions, topic and category signals, and aggregated text from a bounded sample of uploads. Collecting and bounding that sample remains the caller's responsibility.

The scorer reuses the video TF-IDF and cosine implementation. It normalizes Unicode and case, scores each field independently, and combines the scores using title 0.15, description 0.25, topics 0.20, categories 0.15 and upload metadata 0.25. These initial weights are implementation choices for review, grounded in [[TF-IDF for metadata similarity]] and [[Cosine similarity and deterministic ranking]]. Scores describe relative metadata similarity within the supplied corpus.

The source is excluded. Duplicate IDs use the lexicographically smallest metadata signature, and ties sort by ID. Empty metadata yields zero contribution. Explanations use fixed labels rather than provider text. This core does not validate canonical YouTube channel IDs or produce URLs. Resolution, retrieval, sample bounds and MCP integration remain future work.
