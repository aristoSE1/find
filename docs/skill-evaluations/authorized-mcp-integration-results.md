# Authorized MCP integration evidence

Requirements: FR-3, FR-4, FR-5.5–5.7, FR-6.1/6.4, NFR-PRIV-1,
NFR-SEC-1/2/3, NFR-SAFE-1, TQ-1/2/3/4/6 and SE-6/8.

The production MCP server composes the reviewed authorized services and adapters.
`AuthorizedReadContext` supplies one trusted owner's authorization and bound read/write
providers without accepting an owner or token in tool arguments. Factory construction
must perform no HTTP; services validate, authorize and preflight before provider activity.
An API-key-only live server cannot silently fall back to synthetic personalized reads
or playlist writes. Default offline fixtures remain deterministic.

## Offline evidence

- `tests/test_authorized_mcp.py`: actual MCP-client invocation through real authorized
  and public adapters with synthetic HTTP; authorization/quota rejection with zero
  HTTP; bounded source groups; subscription-only denominator; publication/addition date
  distinction; partial disclosure without page tokens; search plus one hydration batch;
  incompatible-mode rejection; trusted-owner mismatch; matching confirmation; replay.
  Follow-up regressions cover zero/near-limit daily refusals without provider or ledger
  mutation, per-attempt retry consumption, no authorized caching, pre-read session
  binding for planning and matching correlation IDs. Both readonly and write-only
  trusted sessions can plan public candidates; actual creation requires write scope.
- `tests/test_plan_playlist_mcp.py`: reopening the same SQLite database in another
  composition preserves both proposals without ID collision.
- `tests/test_recommendations.py`: one bounded distinct-ID hydration batch, foreign
  hydrated-ID exclusion and preservation of search truncation.
- Existing supplied-sample engagement, strict Boolean confirmation, public discovery,
  planner, cache and ledger suites remain passing.

Locked Python 3.11 quality gate on 2026-11-30: repository validation, Ruff,
**452 tests passed**, package build and offline stdio harness passed. No expected
failures or skipped checks were accepted. The existing setuptools license-format
deprecation warning remains informational.

The follow-up shared-ledger/proposal changes are recorded in proposed ADR-0005.
After the review fixes, the complete locked gate passed with **456 tests**,
repository validation, Ruff, package build and stdio harness. Earlier runs exposed
stale quota-resource expectations; those assertions were updated to include the
new authorized ledger rows and the full gate rerun successfully.

## Evidence limits

## Result presentation and topic planning follow-up

After usage was restored, the complete locked gate passed with **470 tests**,
validation, Ruff, package build and stdio harness. Public display fields use bounded
untrusted text and canonical links; the revised injection evaluation verifies those
display values never enter action fields or confirm a write. Topic-only planning is
covered by service tests and production MCP tests with daily quota accounting.
The topic MCP regression initially used an invalid maximum-duration constraint;
correcting the fixture restored the intended valid-input scenario before the full run.

## Remaining evidence limits

All HTTP and credential responses are synthetic. No Google account, OAuth consent,
real vault or real playlist write was used. Concrete reviewed OAuth/session factory,
host-observed proposal display/decline/injection behavior and separately authorized
live verification remain release dependencies. This report does not close those cases.
