"""OAuth credential and trusted-owner boundary contracts."""

from .contracts import (
    AuthenticatedOwnerContext,
    AuthorizationState,
    CredentialAuthorization,
    CredentialStore,
    OAuthScope,
    OAuthStateValidator,
    WorkflowCapability,
    require_authorization,
    required_scopes_for,
)
from .fakes import FakeCredentialStore, FakeOAuthStateValidator

__all__ = [
    "AuthenticatedOwnerContext",
    "AuthorizationState",
    "CredentialAuthorization",
    "CredentialStore",
    "FakeCredentialStore",
    "FakeOAuthStateValidator",
    "OAuthScope",
    "OAuthStateValidator",
    "WorkflowCapability",
    "require_authorization",
    "required_scopes_for",
]
