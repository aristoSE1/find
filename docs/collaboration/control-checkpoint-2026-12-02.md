# Control checkpoint — 2026-12-02

Main `aec4cc4` includes merged PR #48. Preserve the dirty root main checkout.
The active local review branch is `codex/live-verification-fixes` in
`C:/Users/athar/Desktop/find/.worktrees/fix-google-oauth-callback-issuer`.

## Completed since the previous checkpoint

- Google callback issuer validation: `41fc42c`.
- Native Windows credential input type: `7b9b4ac` (Unicode to pywin32, no plaintext
  fallback). Actual synthetic native roundtrip/replacement-preservation verified.
- Operator read-only consent, signed identity validation and protected credential
  save succeeded; two fresh processes restored the connection.
- The public key was entered locally and saved in the native vault. It is not a
  persistent Windows environment variable; the operator helper injects it only into
  the child server's environment. The documented server still consumes
  `YOUTUBE_API_KEY`. Never retrieve a key from chat or print its value.
- Own-playlist missing-channel recovery: `59334da`. The operator created a channel;
  official authorized liked/subscription/playlist-list reads then succeeded.
- Populated live engagement and space/machine-learning recommendations succeeded
  over actual stdio. Only safe aggregates were reported; no private rows retained.
- Bounded video candidate pool: `280ba17` (cherry-pick of reviewed task `6ae1f05`).
  Actual limit-one discovery now returns one item; repeat hits cache with zero reads.
- Combined locked gate: 619 tests, validation, Ruff, package build and stdio passed.
  No skipped/expected-failure check counted as passing. Independent focused reviews
  found no scoped blockers; final exact-head confirmation follows the evidence commit.

## Immediate next actions

1. Finish human review and merge the combined fixes; no agent approval substitutes
   for it. [Issue #49](https://github.com/aristoSE1/find/issues/49) tracks the fixes.
   The operator explicitly approved GitHub browsing after an origin permission
   denial. A GitHub-only Always allow browsing exception was saved under the app's
   Settings → Browser → Website permissions; default rules and upload/download
   approvals were retained. GitHub opened successfully in Brave; prepare the PR.
2. Run a separately approved private guarded-write rehearsal: explicit write consent,
   then a new owner-bound proposal in the active server session, exact proposal
   display and explicit matching confirmation. No real write has occurred so far.
3. Complete remaining refresh/lifecycle, playlist-item/upload-sample and AI-host
   skill evidence. Keep unsupported cases visibly unverified.
4. Reserve the higher-model audit and viva/submission rehearsal window. Do not change
   to Astra without the operator's explicit request.

See [live read evidence](../skill-evaluations/live-read-smoke-results.md) and
[OAuth connection evidence](../skill-evaluations/oauth-live-connection-results.md).
The last observed shared local daily ledger was 536 settled units, 464 remaining,
zero pending under the 1000-unit policy; retain it rather than resetting history.

Use the existing project chats only, gpt-6.1-terra medium unless explicitly changed.
Brave is the requested browser. No credential contents, account identity, client
file path, callback value or library export belongs in this checkpoint.
