---
type: research
status: distilled
ingested_by: brain-ingest
ingested: 2026-11-11
source: https://scikit-learn.org/stable/modules/metrics.html#cosine-similarity
requirements: [FR-1.3, FR-1.4, FR-2.3]
---

# Cosine similarity and deterministic ranking

Cosine similarity compares vectors by their normalised dot product. It measures orientation rather than raw magnitude and works naturally with sparse TF-IDF features.

## Project implication

The ranker can combine cosine similarity with documented metadata weights, then apply a stable secondary key such as canonical identifier to break equal scores. Explanations should report influential evidence without presenting the score as a probability. See [[TF-IDF for metadata similarity]].

