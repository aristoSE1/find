# Budgeted live stdio read verification — 2026-12-02

Requirements: FR-1, FR-2, FR-3.1/3.3, FR-4.1/4.2, FR-6.1/6.4/6.5,
NFR-SEC-1/2, NFR-PRIV-1, TQ-3/5 and SE-8.

The account owner explicitly completed read-only consent, created the missing
YouTube channel and added public liked videos for a populated rehearsal. Credential
values and library records were not printed or written to evidence. Public-key
entry used a hidden local prompt and the native Windows vault. The server received
the key only in its process environment; no key was committed or put in a URL.

## Environment and limits

Windows, Python 3.11.9, real production MCP client/server over stdio, official
Google public and authorized adapters. The server used its persistent live SQLite
state, a 1000-unit local daily/workflow policy, zero write budget, one channel
candidate and zero sampled uploads. These are conservative local units, not a
claim about the Google project's actual quota buckets. No quota history was reset.

## Observed cases

| Case | Result | Limit of the evidence |
| --- | --- | --- |
| Public channel discovery from `@NASA` | One ranked channel returned | Upload sampling was disabled for this small run |
| Authorized liked/subscription/own-playlist reads | Official endpoints returned HTTP 200 after channel setup | No owned playlist item page was requested (`max_playlists=0`) |
| Empty library | Engagement and recommendation calls returned successful empty results | Establishes empty-state behavior only |
| Populated engagement | Two usable liked-video observations were analyzed with publication-date basis | No private rows, titles, identifiers or account details retained |
| Space recommendations | Three ranked results returned with partial disclosure | Bounded sample, not an exhaustive recommendation evaluation |
| Machine-learning recommendations | Three ranked results returned with partial disclosure | Same bound and privacy limits |
| Video discovery with output limit one | After `280ba17`, one result returned; cold call recorded three provider operations | Earlier source-first empty result was reproduced and fixed |
| Identical video request | One result from cache; zero further provider calls | Same process/configuration and fresh cache entry |

The daily ledger retained 536 settled local attempted units and zero pending units,
leaving 464 of the agreed 1000-unit policy after these checks. This includes earlier
failed diagnostic reads; failures were not silently treated as free or removed.
No playlist creation, insertion, deletion or update was invoked.

## Corrected account prerequisite

Before channel setup, own-playlist listing returned 404 `channelNotFound`, while
other authorized reads succeeded. The application previously misclassified this as
permission denial. `59334da` narrowly maps the own-channel case to explicit channel
setup guidance; synthetic negative cases keep unrelated reads/writes unchanged.
After the owner created a channel, the same bounded source reads succeeded without
another consent flow.

## Remaining work

The combined offline gate passed **619 tests**, repository validation, Ruff,
package build and the bounded stdio demonstration. The additional oversized-search
regression verifies that an untrusted provider response cannot expand hydration
beyond the configured pool and that truncation is disclosed as partial.

The separate guarded-write rehearsal needs explicit write consent, a newly created
owner-bound proposal, exact displayed confirmation and a fixed budget. Token refresh,
account switch/clear/revoke, owned playlist-item reads, channel upload sampling and
host-observed skill behavior are not established by this record. Human review and
the reviewed merge remain required; this record does not mark the entire release
or Stage 4 complete.
