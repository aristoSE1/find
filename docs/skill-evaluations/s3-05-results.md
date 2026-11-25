# S3-05 evaluation results

The offline authorised-preference workflow uses only synthetic credential states and fake provider records. Tests cover successful bounded recommendations, empty and malformed history, exact expired/missing/insufficient authorization errors with zero provider calls, combined over-budget rejection with zero provider calls, canonical-ID deduplication, tie ordering, limits, and normalized provider failure with rate-limit retry-after propagation. The locked quality workflow verifies the local stdio MCP fixture without OAuth, Google, credentials, or network access.
