# Control checkpoint: 2026-11-30

## Latest resumed update

The user restored usage and requested completion. Metadata and topic-only planning
changes below have now passed the full locked gate: **470 tests**, validation, Ruff,
package build and stdio harness. The earlier usage block is resolved. These changes
are being committed for independent review; the older "pending" notes below describe
the prior interruption, not the current verification state. Main remains `dac7c82`.
Vansh is taking Google Cloud/Desktop OAuth client setup; no credential values should
be shared in chats. OAuth chat 03 is finishing remaining security/runtime/CLI work.

This is a factual resume checkpoint, not approval to merge or a replacement for
the approved SRS, AGENTS, ADRs, gates or human review.

## Verified integration

- Main is `dac7c82`, containing merged public integration PR #44.
- Branch `codex/authorized-mcp-integration`, worktree
  `C:/Users/athar/Desktop/find/.worktrees/authorized-mcp-integration`.
- HEAD `2ef611701cb51cf093c7ababf6dbd0cc12b5fc04`; first merge commit `e9151b6`.
- Actual MCP authorized recommendation/engagement paths, source grouping,
  partial indicators, batch hydration, no synthetic authorized success in live
  mode, bound proposal ownership and guarded writes are integrated.
- Shared daily quota includes every authorized/public read attempt, retries,
  zero-effect refusal and no authorized cache. Proposed ADR-0005 records policy.
- Proposal IDs are injectable UUID-based values; SQLite restart regression passes.
- Locked Python 3.11 full gate passed with 456 tests, validation, Ruff, build and
  stdio. Reviewer 02 independently ran 46 targeted tests on this exact commit and
  found no remaining blocker in the prior four integration findings.
- This feature branch has not been pushed or merged to main.

## Prepared changes after HEAD: gate still pending

- Applied authored public-result metadata patch `3101862` without committing:
  canonical links, bounded public titles/channels/durations, untrusted-data marker.
  Added discovery output and a representation-specific cache namespace, mapping-ID
  validation, channel-ID fallback and legacy-cache regression.
- Last full attempt before the final injection-test revision: 459 passed, one
  failed because the old test required hostile titles never to be displayed.
  The SRS requires titles; the revised regression permits marked display data while
  preserving tests that constraints, action fields, confirmations and writes cannot
  be changed by metadata. Server instructions reinforce that boundary. NOT rerun.
- Prepared topic-only planning integration from independently authored/tested
  service `76efebe`: optional source, bounded search/hydration, daily preflight,
  local deterministic relevance, no topic caching, service and MCP regressions.
  These combined MCP changes have NOT been run or reviewed yet.
- A subsequent quality command was rejected before execution because automatic
  approval review could not complete under the exhausted usage allowance. The
  stated retry time was 10:40 PM. This was not an unsafe-command determination.
  Do not bypass review or claim these pending changes passed.
- Next: run formatter/linter, focused metadata/injection/topic/planner/MCP tests,
  then the complete locked quality gate; address findings and commit coherent
  metadata/topic increments. Update evidence with actual results, request independent
  review, then push/open a reviewable PR. Keep human approval before main merge.

## Other existing chats and branches

- OAuth 03: `codex/desktop-oauth` at `02006cf`, in
  `C:/Users/athar/.codex/worktrees/ea82/find/.worktrees/desktop-oauth`.
  Offline review draft; further uncommitted fixes in progress. Security review
  requires accepted-socket/absolute callback deadlines, secure active-owner restore,
  switch/clear cleanup, deterministic lifetime lock, safe API reason classification,
  correct refresh handling and actual CLI/context adaptation. No real credentials.
- Adapter 05: `codex/authorized-youtube-adapters-local` at `182bb1b`.
  Fixed official-host transport `c7921d0`; safe quota/rate/signup categories added.
  OAuth chat was told the exact interface/commits. Standalone offline gates passed
  on old bases with a confirmation xfail; integration must retain the fixed strict
  Boolean path already in main, never accept that xfail as release evidence.
- Similarity 04: `codex/fr4-authorized-engagement`; hydration `2111449`, public
  presentation `3101862`. Root integrated those patches manually. No server ownership.
- Testing 06: `codex/topic-candidate-discovery` at `76efebe`, standalone 417-test
  gate passed. Root prepared production integration; 06 reviewing OAuth read-only.
- Demo 08: `codex/demo-documentation` at `5b3f591`, based on main `dac7c82`;
  docs/clearing guidance ready for review. Reconcile root contract edits carefully.
- Secure vault root: `codex/secure-oauth-store` at `72ed6ce`, independently reviewed;
  incorporated into OAuth draft. No real vault accessed.

## User-facing dependencies

The viva is less than 4–5 days away; exact date is unknown. The user has NOT created
a Google Cloud Desktop OAuth client. Explain official setup without asking for or
printing credential values. Previously pasted API key has not been saved or used
by Control. Public live checks, actual consent/account writes and host-observed
skill evaluations are still separate pending evidence. Leave a final audit window.

Use existing chats only, gpt-6.1-terra medium as explicitly requested. No new chats.
Brave is the signed-in GitHub browser. Preserve dirty root main and task worktrees.
