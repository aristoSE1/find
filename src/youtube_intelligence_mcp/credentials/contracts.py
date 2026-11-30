"""Non-secret contracts for OAuth credentials and trusted owner identity.

Only an approved credential adapter may construct ``AuthenticatedOwnerContext``.
MCP handlers receive it by dependency injection and must never derive it from a
tool parameter, provider response, or other untrusted data.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum
from typing import Protocol

from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode
from youtube_intelligence_mcp.domain.owner import AuthenticatedOwnerContext


class OAuthScope(StrEnum):
    """Official Google OAuth scopes used by the planned YouTube workflows."""

    YOUTUBE_READONLY = "https://www.googleapis.com/auth/youtube.readonly"
    YOUTUBE = "https://www.googleapis.com/auth/youtube"


class WorkflowCapability(StrEnum):
    """Product capabilities that require an authorised Google account."""

    AUTHORIZED_LIBRARY_READ = "authorized_library_read"
    PLAYLIST_WRITE = "playlist_write"


class AuthorizedFailureKind(StrEnum):
    """Non-sensitive categories consumed by provider adapters."""

    AUTH_REQUIRED = "auth_required"
    PERMISSION_DENIED = "permission_denied"
    QUOTA_EXCEEDED = "quota_exceeded"
    RATE_LIMITED = "rate_limited"
    YOUTUBE_SIGNUP_REQUIRED = "youtube_signup_required"
    TRANSIENT = "transient"
    AMBIGUOUS_WRITE = "ambiguous_write"


class AuthorizedRequestFailure(Exception):
    """A classified failure whose text cannot contain provider details."""

    def __init__(self, kind: AuthorizedFailureKind) -> None:
        if not isinstance(kind, AuthorizedFailureKind):
            raise TypeError("A safe failure category is required.")
        self.kind = kind
        super().__init__(kind.value)


class AmbiguousWriteFailure(AuthorizedRequestFailure):
    """A dispatched write may have taken effect; callers must not retry it."""

    def __init__(self) -> None:
        super().__init__(AuthorizedFailureKind.AMBIGUOUS_WRITE)


class AuthorizedRequest(Protocol):
    """Owner-bound request; implementations must enforce the official API allowlist."""

    def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, str] | None = None,
        body: Mapping[str, object] | None = None,
    ) -> Mapping[str, object]: ...


class AuthorizationState(StrEnum):
    """Safe authorization outcomes returned to application services."""

    ACTIVE = "active"
    MISSING = "missing"
    EXPIRED = "expired"
    INSUFFICIENT_SCOPE = "insufficient_scope"


class OAuthStateStatus(StrEnum):
    """Safe outcomes for an adapter-owned OAuth callback state."""

    VALID = "valid"
    MISSING = "missing"
    UNBOUND = "unbound"
    EXPIRED = "expired"
    CONSUMED = "consumed"


def required_scopes_for(capability: WorkflowCapability) -> frozenset[OAuthScope]:
    """Return the least Google scope set needed for one product capability."""

    if capability is WorkflowCapability.AUTHORIZED_LIBRARY_READ:
        return frozenset({OAuthScope.YOUTUBE_READONLY})
    if capability is WorkflowCapability.PLAYLIST_WRITE:
        return frozenset({OAuthScope.YOUTUBE})
    raise ValueError(f"Unsupported workflow capability: {capability}")


def scopes_cover(granted: frozenset[OAuthScope], required: frozenset[OAuthScope]) -> bool:
    """The full YouTube management scope covers read-only account operations."""
    effective = granted | (
        {OAuthScope.YOUTUBE_READONLY} if OAuthScope.YOUTUBE in granted else set()
    )
    return required.issubset(effective)


@dataclass(frozen=True, slots=True)
class CredentialAuthorization:
    """Credential-store outcome without OAuth material or personal account data."""

    state: AuthorizationState
    granted_scopes: frozenset[OAuthScope] = frozenset()

    def supports(self, required_scopes: frozenset[OAuthScope]) -> bool:
        """Report whether this active authorization covers a workflow request."""

        return self.state is AuthorizationState.ACTIVE and scopes_cover(
            self.granted_scopes, required_scopes
        )


class CredentialStore(Protocol):
    """Protected store boundary for OAuth lifecycle state and credential material.

    The application receives only ``CredentialAuthorization``. Concrete stores
    retain OAuth state and token material internally and may expose a narrowly
    scoped provider-facing operation in their implementation.
    """

    def authorization_for(
        self,
        owner: AuthenticatedOwnerContext,
        required_scopes: frozenset[OAuthScope],
    ) -> CredentialAuthorization:
        """Return a non-secret authorization status for the trusted owner."""

    def clear_local_authorization(self, owner: AuthenticatedOwnerContext) -> None:
        """Remove local credential material without revoking the remote grant."""

    def revoke_remote_grant(self, owner: AuthenticatedOwnerContext) -> bool:
        """Revoke a remote grant and atomically invalidate local authorization.

        Return ``True`` only after remote revocation is confirmed and local
        credential material is cleared. Return ``False`` when remote revocation
        fails, preserving the local record so the user can retry safely.
        """


class OAuthStateManager(Protocol):
    """Adapter-local generator and consumer for OAuth callback state.

    The adapter binds every generated opaque value to its own trusted session
    owner, expiry, and one-time consumption record. Neither the state value nor
    its validation result becomes an MCP parameter or log value.
    """

    def issue_callback_state(
        self,
        session_owner: AuthenticatedOwnerContext,
        now: datetime,
    ) -> str:
        """Generate a new opaque callback state bound to one trusted session."""

    def consume_callback_state(
        self,
        callback_state: str | None,
        session_owner: AuthenticatedOwnerContext | None,
        now: datetime,
    ) -> OAuthStateStatus:
        """Consume a matching state once and report a non-secret outcome."""


def require_valid_callback_state(status: OAuthStateStatus) -> None:
    """Map invalid callback state outcomes to the stable reauthorization error."""

    if status is OAuthStateStatus.VALID:
        return
    raise DomainError(
        ErrorCode.AUTHORIZATION_REQUIRED,
        "The sign-in session is no longer valid.",
        "Restart sign-in and complete authorization in the same session.",
    )


def require_authorization(
    credential_store: CredentialStore,
    owner: AuthenticatedOwnerContext,
    capability: WorkflowCapability,
) -> CredentialAuthorization:
    """Require authorization for one capability without exposing credentials."""

    required_scopes = required_scopes_for(capability)
    authorization = credential_store.authorization_for(owner, required_scopes)
    if authorization.supports(required_scopes):
        return authorization
    if authorization.state is AuthorizationState.INSUFFICIENT_SCOPE or (
        authorization.state is AuthorizationState.ACTIVE
        and not authorization.supports(required_scopes)
    ):
        raise DomainError(
            ErrorCode.PERMISSION_DENIED,
            "The current authorization does not grant the required YouTube scope.",
            "Grant the required scope and try the request again.",
        )
    raise DomainError(
        ErrorCode.AUTHORIZATION_REQUIRED,
        "A current YouTube authorization is required for this operation.",
        "Sign in again and grant the requested scope.",
    )
