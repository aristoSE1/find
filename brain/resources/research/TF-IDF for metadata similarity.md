---
type: research
status: distilled
ingested_by: brain-ingest
ingested: 2026-11-11
source: https://scikit-learn.org/stable/modules/feature_extraction.html#text-feature-extraction
requirements: [FR-1.3, NFR-TEST-1]
---

# TF-IDF for metadata similarity

TF-IDF converts a document collection into weighted token features, reducing the influence of terms common across the collection. A fitted vocabulary and transformation policy determine the resulting feature space.

## Project implication

Video and channel metadata should be normalised into explicit fields before vectorisation. Tests need fixed corpora and deterministic preprocessing so ranking changes are reviewable. Missing fields should contribute empty text rather than invalidate the entity. See [[Cosine similarity and deterministic ranking]].

