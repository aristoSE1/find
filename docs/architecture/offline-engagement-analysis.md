# Offline engagement analysis

[Issue #33](https://github.com/aristoSE1/find/issues/33) covers FR-4.1, FR-4.2, FR-4.6 and the source and count reporting in FR-4.5. The application function `analyze_engagement` accepts metadata that the caller has already obtained and is authorized to provide. It performs no I/O.

## Input and counts

Pass a mapping from source labels to iterables of records. Use non-sensitive labels such as `liked` or `playlist`. Each record is a mapping that may supply `channel_id`, `category_id`, and `duration_seconds`. IDs are trimmed nonempty strings. Durations are whole seconds from 0 to 2⁶³−1. Boolean values and numeric strings are treated as missing duration evidence.

Each row represents one observation. If a video occurs in multiple source samples, it contributes once per occurrence. A record contributes to each metric for which it provides a usable field. A non-mapping row or a record without any usable fields counts once as skipped. `item_count` counts the remaining rows. `sampled_sources` lists all supplied source labels in sorted order, including sources with no rows.

## Results

- Channel and category distributions list all available groups by descending count, then ascending ID. Each proportion is between 0 and 1 and uses the number of records with a known value for that field as its denominator.
- Durations report the count, total seconds, median seconds, and band counts. The default cutoffs are 240 and 1200 seconds. Supply strictly increasing positive integer cutoffs to configure the bands. Each band includes its lower endpoint and excludes its upper endpoint. An empty cutoff iterable produces one unbounded band.
- An empty analysis returns empty distributions, zero totals and band counts, an absent median, and guidance. Every result explains that the analysis describes supplied library metadata and cannot measure watch history.

## Trends and period comparisons

[Issue #36](https://github.com/aristoSE1/find/issues/36) covers FR-4.3–4.5. Set `time_basis` to `published_at` or `playlist_added_at` to return a `trends` block with that basis. Omitting the basis leaves date analysis off. Dates accept `YYYY-MM-DD` or an ISO 8601 timestamp with a UTC offset. Timestamps are converted to UTC before grouping. Months containing observations appear in chronological order.

Coverage counts valid, missing and invalid dates across all supplied rows. Null, blank, absent and non-mapping observations count as missing. Invalid dates count separately. Only the selected field is used. Date-only records can contribute to trends while remaining skipped in the Phase 1 counts. Monthly totals describe sampled records, including repeat observations, and cannot measure watch history.

Optionally supply both `baseline_period` and `comparison_period` as `DateRange` values. Each range includes both endpoints. Ranges are counted independently, including when they overlap. The result reports each count, comparison minus baseline, and percentage change relative to the baseline. A zero baseline gives an undefined percentage and guidance, including when both counts are zero.

The `analyze_engagement` MCP tool exposes this engine for supplied samples; see [the MCP tool contract](mcp-tool-resource-contract.md#engagement-analysis-fr-4). Live authorized library reads are tracked separately. See [[YouTube Video Intelligence MCP]].
