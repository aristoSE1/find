# Preference recommendation scoring

This document covers FR-3.3 to FR-3.6 for `recommend_videos`. Scoring lives in `scoring/preference_scoring.py` and orchestration in `application/recommendations.py`. Preferences come only from metadata returned by the authorised library read: liked videos, subscriptions and playlist items. This is not watch history, and the service never claims it is.

## Workflow

1. Validate `topic`, `limit`, `exclude_video_ids` and `exclude_channel_ids`. Invalid input fails with `validation_error` before any authorisation or provider activity.
2. Require read-only authorisation, then preflight the complete library-plus-candidate workflow, including retry attempts, against the configured read budget.
3. Read up to 25 library records and build a local preference profile. If the profile has no usable content, channel or category evidence, return a successful empty result with `empty_reason: no_usable_library_signals`. No public candidate read happens in that case.
4. Read a fixed pool of 25 public candidates for the topic. Drop unavailable or malformed records, then drop excluded videos and channels. Exclusions apply before ranking and before the result `limit`.
5. Score, deduplicate by canonical video ID, order by score descending then video ID, and return up to `limit` items. If none qualify, return `empty_reason: no_matching_candidates`.

## Signals and weights

The score is a weighted sum of five signals, each between 0 and 1. The weights sum to 1, so the score is also between 0 and 1. Scores are rounded to six decimal places.

| Signal | Weight | Computation | Missing or malformed metadata |
| --- | ---: | --- | --- |
| Content similarity | 0.45 | TF-IDF cosine between the candidate's title, description, channel title and tags and the same fields pooled across the library. This uses the same smoothed IDF as the video-similarity baseline. | No text contributes 0 |
| Channel preference | 0.20 | Library records from the candidate's channel, divided by the count for the most frequent library channel | Missing or non-canonical channel ID contributes 0 |
| Category preference | 0.15 | Library records in the candidate's category, divided by the count for the most frequent library category | Missing or non-numeric category contributes 0 |
| Recency | 0.10 | `max(0, 1 − age_days / 365)`, measured against an injected reference date (the server clock). A future publication date counts as age 0. | Missing or unparseable `published_at` contributes 0 |
| Duration preference | 0.10 | `min(candidate, median) / max(candidate, median)`, where the median is taken over positive library durations | Missing, zero or non-integer duration on either side contributes 0 |

A candidate qualifies only with content, channel or category evidence. Recency and duration adjust the score of a qualifying candidate but never qualify one on their own. Duplicate records for one ID keep the highest score; ties then go to the record with the smallest explanation and source tuple, so the choice doesn't depend on input order. The weights are initial choices for review. `PreferenceWeights` makes them injectable and rejects sets that do not sum to 1.

## Explanations (FR-3.4)

Each item contains `video_id`, `score`, `explanation` and `library_sources`, plus bounded public candidate presentation fields (`title`, canonical URL, channel and available duration). Private library records are not copied to the result.

- `explanation` lists the contributing signals in this fixed order: `content_similarity`, `channel_preference`, `category_preference`, `recency`, `duration_preference`. It ends with `topic_match` when the candidate shares a term with the topic.
- `library_sources` lists which supplied library categories contributed content, channel or category evidence, from `liked_videos`, `playlists` and `subscriptions`. A library record's `source` value outside that set is never reported.

No library titles, tags, channel IDs, durations or individual records appear in the response.

## Exclusions (FR-3.5)

| Input | Rule |
| --- | --- |
| `exclude_video_ids` | Optional list of up to 200 canonical 11-character video IDs |
| `exclude_channel_ids` | Optional list of up to 50 canonical `UC…` channel IDs |

An invalid exclusion returns `validation_error` naming the field, with a recovery step and an example. Omitting both inputs keeps the earlier request shape.

## Empty results (FR-3.6)

The response always includes `empty_reason` and `message`. Both are `null` when items are returned. `no_usable_library_signals` means the authorised library produced no preference evidence; `no_matching_candidates` means nothing qualified after filtering. A topic-only public fallback is not implemented.
