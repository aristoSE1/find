"""OAuth credential and trusted-owner boundary contracts."""

from .contracts import (
    AuthenticatedOwnerContext,
    AuthorizationState,
    CredentialAuthorization,
    CredentialStore,
    OAuthScope,
    OAuthStateManager,
    OAuthStateStatus,
    WorkflowCapability,
    require_authorization,
    require_valid_callback_state,
    required_scopes_for,
)
from .fakes import FakeCredentialStore, FakeOAuthStateManager

__all__ = [
    "AuthenticatedOwnerContext",
    "AuthorizationState",
    "CredentialAuthorization",
    "CredentialStore",
    "FakeCredentialStore",
    "FakeOAuthStateManager",
    "OAuthScope",
    "OAuthStateManager",
    "OAuthStateStatus",
    "WorkflowCapability",
    "require_authorization",
    "require_valid_callback_state",
    "required_scopes_for",
]
