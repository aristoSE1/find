"""Deterministic credential-store fake for offline tests."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timedelta

from .contracts import (
    AuthenticatedOwnerContext,
    AuthorizationState,
    CredentialAuthorization,
    OAuthScope,
    OAuthStateStatus,
)


@dataclass
class FakeCredentialStore:
    """Scriptable, non-secret credential-store substitute that records calls."""

    authorizations: dict[str, CredentialAuthorization] = field(default_factory=dict)
    lookups: list[tuple[AuthenticatedOwnerContext, frozenset[OAuthScope]]] = field(
        default_factory=list
    )
    locally_cleared_owners: list[AuthenticatedOwnerContext] = field(default_factory=list)
    remote_revocation_results: dict[str, bool] = field(default_factory=dict)
    remotely_revoked_owners: list[AuthenticatedOwnerContext] = field(default_factory=list)

    def authorization_for(
        self,
        owner: AuthenticatedOwnerContext,
        required_scopes: frozenset[OAuthScope],
    ) -> CredentialAuthorization:
        self.lookups.append((owner, required_scopes))
        return self.authorizations.get(
            owner.value,
            CredentialAuthorization(AuthorizationState.MISSING),
        )

    def clear_local_authorization(self, owner: AuthenticatedOwnerContext) -> None:
        self.locally_cleared_owners.append(owner)
        self.authorizations.pop(owner.value, None)

    def revoke_remote_grant(self, owner: AuthenticatedOwnerContext) -> bool:
        self.remotely_revoked_owners.append(owner)
        if not self.remote_revocation_results.get(owner.value, True):
            return False
        self.clear_local_authorization(owner)
        return True


@dataclass
class _IssuedState:
    session_owner: AuthenticatedOwnerContext
    expires_at: datetime
    consumed: bool = False


@dataclass
class FakeOAuthStateManager:
    """Deterministic state lifecycle fake; generated values are synthetic only."""

    ttl: timedelta = timedelta(minutes=10)
    issued_states: dict[str, _IssuedState] = field(default_factory=dict)
    issued_for: list[AuthenticatedOwnerContext] = field(default_factory=list)
    consumed_states: list[str | None] = field(default_factory=list)

    def issue_callback_state(self, session_owner: AuthenticatedOwnerContext, now: datetime) -> str:
        state = f"synthetic-state-{len(self.issued_states) + 1}"
        self.issued_states[state] = _IssuedState(session_owner, now + self.ttl)
        self.issued_for.append(session_owner)
        return state

    def consume_callback_state(
        self,
        callback_state: str | None,
        session_owner: AuthenticatedOwnerContext | None,
        now: datetime,
    ) -> OAuthStateStatus:
        self.consumed_states.append(callback_state)
        if not callback_state:
            return OAuthStateStatus.MISSING
        issued = self.issued_states.get(callback_state)
        if issued is None or session_owner is None or issued.session_owner != session_owner:
            return OAuthStateStatus.UNBOUND
        if issued.consumed:
            return OAuthStateStatus.CONSUMED
        if issued.expires_at <= now:
            return OAuthStateStatus.EXPIRED
        issued.consumed = True
        return OAuthStateStatus.VALID
