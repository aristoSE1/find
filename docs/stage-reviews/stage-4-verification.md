# Stage 4 verification review — 3 December 2026

Status: evidence reconciled for human review; final submission audit remains open.
Requirements: SB-3, SE-5/7, TQ-5/7, FR-1–FR-6, SK-5.
Baseline: main `46a0dc3`, PR #50 and PR #52.

## What worked

Windows real consent, protected restore and bounded populated reads exposed integration issues that fakes alone missed. The Linux follow-up recorded channel upload samples, owned playlist-item retrieval, one exact-confirmed private write with readback and replay refusal, explicit refresh/clear/revoke and account switching. Codex-host synthetic cases observed proposal display, decline, validation and untrusted metadata handling. See [live reads](../skill-evaluations/live-read-smoke-results.md) and [Linux evidence](../skill-evaluations/linux-release-verification-results.md).

## What failed and changed

Google callback issuer validation, the pywin32 Unicode contract, own-channel setup recovery and candidate pool/output-limit coupling needed fixes and regressions in PR #50. Documentation then lagged: README, traceability and demo text still called merged and observed behavior unimplemented or unverified. This review adds a current TA entry point and distinguishes historical run notes from current evidence.

## What changes next

Freeze and audit the final revision, explicitly resolve Proposed ADR-0003/0005 with a human, record final-stage skill evaluations and rehearse the viva. Do not erase deferred natural-expiry refresh, multi-item live ordering or network-performance evidence. No new live test is claimed by this documentation review. Cross-check original professor submission instructions before calling the submission complete. See [TA guide](../ta-review-guide.md).
