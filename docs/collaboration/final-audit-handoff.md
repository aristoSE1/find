> Historical audit handoff. Current implementation/evidence is summarized in [project guide](../project-guide.md); ADR-0003/0005 were accepted on 3 December 2026.

# Final review handoff

Use an existing review chat with the model Atharva selects. This handoff requests
a read-only audit, not consent, a live write or merge approval.

## Audit prompt

Review the current head of https://github.com/aristoSE1/find/pull/48 against its
current main base in an isolated checkout. Read AGENTS, approved SRS, development
plan, ADRs 0001–0005, traceability and the skill evaluations first. Code was fully
tested at 8a19c12; c68aa47 is an identical-tree main reconciliation. Later documentation
commits must not be mistaken for untested feature changes. Check the actual head.

Trace public discovery, authorized recommendations, authorized engagement,
source/topic playlist planning and confirmation-gated writes through production
composition. Verify bounds, identity binding, safe display data, date/source
semantics, complete preflight, actual per-attempt quota, concurrent replay and
unknown-write retention. Inspect the Desktop OAuth client loader, fixed hosts,
callback/state/PKCE/nonce/identity checks, account restore/switch, refresh scope
coverage, native store, process locking and clear/revoke behavior.

Run locked offline quality and meaningful focused checks. Do not access a real
vault, Google account or credentials; use fakes. Report blocking findings first,
with verified file/line, affected requirement, concrete reproduction and a fix
direction. Distinguish confirmed defects from missing live/host evidence and
optional improvements. No blocker does not mean the live demo was verified.
Wait for human decision before submitting a GitHub approval or merging.

## Evidence boundaries

- Full locked gate: 604 passed, no skips/xfails; validation, Ruff, build and six-tool
  synthetic stdio workflow passed. Independent exact-tree suite: 125 passed.
- Benchmarks are local synthetic reference measurements; they do not establish
  real Google network p95.
- Native vault ACL/atomicity, real consent and live provider behavior need separate
  approved host evidence. Skill host display/decline/injection behavior remains an
  observed evaluation, not something server tests alone prove.
- Human review of proposed ADR-0003/0005 is still required.
- Vansh's setup instructions are in the adjacent Google Cloud handoff. Never place
  keys, client JSON contents, tokens, codes or personal exports in review records.
