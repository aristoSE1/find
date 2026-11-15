"""Deterministic credential-store fake for offline tests."""

from __future__ import annotations

from dataclasses import dataclass, field

from .contracts import (
    AuthenticatedOwnerContext,
    AuthorizationState,
    CredentialAuthorization,
    OAuthScope,
)


@dataclass
class FakeCredentialStore:
    """Scriptable, non-secret credential-store substitute that records calls."""

    authorizations: dict[str, CredentialAuthorization] = field(default_factory=dict)
    lookups: list[tuple[AuthenticatedOwnerContext, frozenset[OAuthScope]]] = field(
        default_factory=list
    )
    cleared_owners: list[AuthenticatedOwnerContext] = field(default_factory=list)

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

    def clear_authorization(self, owner: AuthenticatedOwnerContext) -> None:
        self.cleared_owners.append(owner)
        self.authorizations.pop(owner.value, None)


@dataclass
class FakeOAuthStateValidator:
    """Synthetic OAuth callback-state verifier for deterministic adapter tests."""

    expected_state: str
    validated_states: list[str] = field(default_factory=list)

    def validate_callback_state(self, callback_state: str) -> bool:
        self.validated_states.append(callback_state)
        return callback_state == self.expected_state
