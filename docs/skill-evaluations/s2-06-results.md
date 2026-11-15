# S2-06 skill evaluation results

Run date: 16 November 2026  
Scope: [Issue #7](https://github.com/aristoSE1/find/issues/7) and [PR #8](https://github.com/aristoSE1/find/pull/8)  
Execution: deterministic offline credential and OAuth-state fakes; no Google account, OAuth material, or network provider activity.

| Skill requirement | Scenario | Expected outcome | Actual evidence | Result |
| --- | --- | --- | --- | --- |
| SK-4 / `local-check` credential boundary | An active synthetic authorization lacks the scope required for a playlist write. | The stable result is `permission_denied`, with scope-consent recovery; no credential material is exposed. | `test_authorization_guard_rejects_missing_required_scope` covers both an `active` authorization with missing scopes and the explicit insufficient-scope state. | Pass (component-level) |
| SK-4 / `local-check` OAuth state safety | Generate a synthetic state for one opaque owner; submit missing, unknown, unbound, expired, and replayed values. | Only the matching, unexpired first consumption succeeds. Every invalid state maps to `authorization_required` and a same-session sign-in restart. | `test_oauth_state_is_session_bound_expiring_and_single_use` and `test_invalid_oauth_state_maps_to_reauthorization` use deterministic time and no OAuth endpoint. | Pass (component-level) |
| SK-4 / `local-check` credential lifecycle | Revoke a synthetic remote grant successfully, then simulate a failed revocation. | A confirmed remote revocation atomically clears local authorization; a failed remote revocation preserves it for retry. | `test_confirmed_remote_grant_revocation_atomically_clears_local_authorization` and `test_failed_remote_grant_revocation_preserves_local_authorization` verify both outcomes. | Pass (component-level) |

The live OAuth consent, callback, token-exchange, refresh, and remote-revocation cases are deliberately deferred. They require the future reviewed Google adapter, an authorised disposable account, explicitly budgeted execution, and must never run in CI. This record does not waive those Stage 4 end-to-end cases.

The `local-check` interactive stdio-server and `find_similar_videos` fixture steps are blocked by the declared S2-07 MCP tool-contract dependency: this S2-06 checkout contains neither a server entry point nor client harness. The required repository gates did pass offline: `python scripts/validate_repository.py`, `python -m ruff check .`, `python -m pytest` (65 passed), and `python -m build`.
