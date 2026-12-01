# Authorized MCP integration evidence

## Missing own-channel recovery follow-up — 2026-12-02

FR-4.1, FR-6.4/6.5, NFR-USE-1, TQ-2/5 and SE-8: Google can return 404
`channelNotFound` for authorized `playlists.list(mine=true)` when the account has
no YouTube channel. This is now mapped to the existing channel-setup recovery,
not permission denial. The mapping does not cover explicit channel/playlist
filters, unrelated endpoints or writes. Read and write scope requirements remain
unchanged; there is no fallback to fabricated data.

Two regressions reproduced the prior incorrect classification before the fix;
five negative classification cases already passed. Thirty focused HTTP/MCP tests
then passed. The full locked gate passed **617 tests**, validation, Ruff, package
build and offline stdio. The production MCP regression verifies a safe fixed
recovery and one attempt per bounded source read, with no write or retry.

The test account's channel setup and a subsequent live multi-source rerun are
operator prerequisites; they are not established by this synthetic regression.

## Windows credential type follow-up — 2026-12-02

FR-6.4, NFR-SEC-1/2, TQ-2/5 and SE-8: a native synthetic probe reproduced
pywin32's rejection of a pre-encoded bytes `CredentialBlob`. Passing Unicode text
allows pywin32 to perform the conversion. The Windows mock now enforces this
binding contract and models UTF-16LE readback; the regression failed before the fix.
Single-write replacement, owner isolation and fixed redacted errors are retained.

The full locked gate passed **610 tests**, validation, Ruff, package build and
offline stdio. Independent focused review passed **17 synthetic store tests**.
A separate native Windows probe through the corrected adapter verified save/reopen,
oversized-update refusal preserving the original, and removal of its own temporary
synthetic credential. It never accessed the active account credential target.
This is host storage evidence with synthetic values, not completed personal-account
restoration or live YouTube workflow evidence.

## Google callback issuer follow-up — 2026-12-02

Requirements: FR-6.4, NFR-SEC-1/2, TQ-2/5 and SE-8.

The former callback allowlist rejected Google's documented authorization-response
`iss` parameter, leaving a valid Google-shaped response unconsumed until timeout.
Six synthetic issuer regressions failed before the fix. The listener now requires
one nonempty issuer exactly equal to `https://accounts.google.com` before returning
code/state; missing, duplicate, empty and foreign issuers fail closed without
consuming a later valid callback. Existing state, PKCE and signed identity checks
remain at their credential boundaries. Responses and logs expose no callback data.

The complete locked gate passed with **610 tests**, repository validation, Ruff,
package build and offline stdio harness. An independent focused review ran
**25 synthetic callback/desktop tests**, all passing without skips or account access.
These results establish the corrected callback contract, not completed real-account
consent, vault persistence or live API verification.

Sources: [Google response parameters](https://developers.google.com/identity/openid-connect/reference)
and [RFC 9207 section 2.4](https://www.rfc-editor.org/rfc/rfc9207.html#section-2.4).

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
real vault or real playlist write was used. Protected OAuth/runtime and production
CLI/MCP composition are now implemented. Host-observed proposal display/decline/injection
behavior, native-vault behavior and separately authorized live verification remain
release evidence dependencies. This report does not close those cases.

## Complete candidate verification

The final integrated code passed the locked Python 3.11 gate with **604 tests**, no
skips or expected failures, repository validation, Ruff, package build and the
all-six-tool stdio harness. The fixture harness includes a fake confirmed creation
and replay refusal under an explicit 1000-unit synthetic daily budget.

Additional regressions verify native-account lock identity across differing process
environments, verified identity and scope-safe refresh, callback deadlines and
cancellation, local-only context restore, explicit Brave consent command selection,
bounded installed-client JSON parsing, safe failures, authorized metadata batching,
shared daily write preflight and attempt accounting, ambiguous-write reservation,
and two simultaneous confirmations with no duplicate write or phantom pending charge.
Portable file-stat fixtures verify symlink/reparse rejection without requiring
privileged link creation; no claim of real Windows vault ACL/atomicity testing is made.
