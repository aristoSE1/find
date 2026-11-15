"""Offline tests for S2-06 OAuth credential and trusted-identity contracts."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest

from youtube_intelligence_mcp.application import AuthenticatedOwnerContext as PlaylistOwnerContext
from youtube_intelligence_mcp.credentials import (
    AuthenticatedOwnerContext,
    AuthorizationState,
    CredentialAuthorization,
    FakeCredentialStore,
    FakeOAuthStateManager,
    OAuthScope,
    OAuthStateStatus,
    WorkflowCapability,
    require_authorization,
    require_valid_callback_state,
    required_scopes_for,
)
from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode


def test_minimum_scope_policy_is_specific_to_each_authorized_workflow() -> None:
    assert required_scopes_for(WorkflowCapability.AUTHORIZED_LIBRARY_READ) == frozenset(
        {OAuthScope.YOUTUBE_READONLY}
    )
    assert required_scopes_for(WorkflowCapability.PLAYLIST_WRITE) == frozenset({OAuthScope.YOUTUBE})


def test_credential_boundary_reuses_s2_05_trusted_owner_context() -> None:
    owner = AuthenticatedOwnerContext("owner_local_42")

    assert AuthenticatedOwnerContext is PlaylistOwnerContext
    assert owner.value == "owner_local_42"

    with pytest.raises(ValueError):
        AuthenticatedOwnerContext("person@example.com")


def test_authorization_status_contains_no_credential_material() -> None:
    authorization = CredentialAuthorization(
        AuthorizationState.ACTIVE,
        frozenset({OAuthScope.YOUTUBE_READONLY}),
    )

    assert authorization.supports(required_scopes_for(WorkflowCapability.AUTHORIZED_LIBRARY_READ))
    assert not authorization.supports(required_scopes_for(WorkflowCapability.PLAYLIST_WRITE))
    assert not hasattr(authorization, "access_token")
    assert not hasattr(authorization, "refresh_token")


def test_fake_credential_store_is_deterministic_and_records_only_safe_values() -> None:
    owner = AuthenticatedOwnerContext("owner_local_42")
    required = required_scopes_for(WorkflowCapability.AUTHORIZED_LIBRARY_READ)
    store = FakeCredentialStore(
        authorizations={
            owner.value: CredentialAuthorization(AuthorizationState.EXPIRED),
        }
    )

    assert store.authorization_for(owner, required).state is AuthorizationState.EXPIRED
    assert store.lookups == [(owner, required)]

    store.clear_local_authorization(owner)

    assert store.locally_cleared_owners == [owner]
    assert store.authorization_for(owner, required).state is AuthorizationState.MISSING


@pytest.mark.parametrize(
    "state",
    [AuthorizationState.MISSING, AuthorizationState.EXPIRED],
)
def test_authorization_guard_requires_current_authorization(state: AuthorizationState) -> None:
    owner = AuthenticatedOwnerContext("owner_local_42")
    store = FakeCredentialStore(
        authorizations={owner.value: CredentialAuthorization(state)},
    )

    with pytest.raises(DomainError) as captured:
        require_authorization(store, owner, WorkflowCapability.AUTHORIZED_LIBRARY_READ)

    assert captured.value.code is ErrorCode.AUTHORIZATION_REQUIRED


@pytest.mark.parametrize(
    "state", [AuthorizationState.ACTIVE, AuthorizationState.INSUFFICIENT_SCOPE]
)
def test_authorization_guard_rejects_missing_required_scope(state: AuthorizationState) -> None:
    owner = AuthenticatedOwnerContext("owner_local_42")
    store = FakeCredentialStore(
        authorizations={
            owner.value: CredentialAuthorization(
                state,
                frozenset({OAuthScope.YOUTUBE_READONLY}),
            )
        },
    )

    with pytest.raises(DomainError) as captured:
        require_authorization(store, owner, WorkflowCapability.PLAYLIST_WRITE)

    assert captured.value.code is ErrorCode.PERMISSION_DENIED


def test_confirmed_remote_grant_revocation_atomically_clears_local_authorization() -> None:
    owner = AuthenticatedOwnerContext("owner_local_42")
    store = FakeCredentialStore(
        authorizations={owner.value: CredentialAuthorization(AuthorizationState.ACTIVE)},
        remote_revocation_results={owner.value: True},
    )

    assert store.revoke_remote_grant(owner) is True
    assert store.remotely_revoked_owners == [owner]
    assert store.locally_cleared_owners == [owner]
    assert store.authorization_for(owner, frozenset()).state is AuthorizationState.MISSING


def test_failed_remote_grant_revocation_preserves_local_authorization() -> None:
    owner = AuthenticatedOwnerContext("owner_local_42")
    store = FakeCredentialStore(
        authorizations={owner.value: CredentialAuthorization(AuthorizationState.ACTIVE)},
        remote_revocation_results={owner.value: False},
    )

    assert store.revoke_remote_grant(owner) is False
    assert store.remotely_revoked_owners == [owner]
    assert store.locally_cleared_owners == []
    assert store.authorization_for(owner, frozenset()).state is AuthorizationState.ACTIVE


def test_oauth_state_is_session_bound_expiring_and_single_use() -> None:
    now = datetime(2026, 11, 16, tzinfo=UTC)
    owner = AuthenticatedOwnerContext("owner_local_42")
    other_owner = AuthenticatedOwnerContext("owner_local_99")
    manager = FakeOAuthStateManager(ttl=timedelta(minutes=5))
    state = manager.issue_callback_state(owner, now)

    assert manager.consume_callback_state(None, owner, now) is OAuthStateStatus.MISSING
    assert manager.consume_callback_state("unknown", owner, now) is OAuthStateStatus.UNBOUND
    assert manager.consume_callback_state(state, None, now) is OAuthStateStatus.UNBOUND
    assert manager.consume_callback_state(state, other_owner, now) is OAuthStateStatus.UNBOUND
    assert manager.consume_callback_state(state, owner, now) is OAuthStateStatus.VALID
    assert manager.consume_callback_state(state, owner, now) is OAuthStateStatus.CONSUMED

    expiring_state = manager.issue_callback_state(owner, now)
    assert (
        manager.consume_callback_state(expiring_state, owner, now + timedelta(minutes=5))
        is OAuthStateStatus.EXPIRED
    )


@pytest.mark.parametrize(
    "status",
    [
        OAuthStateStatus.MISSING,
        OAuthStateStatus.UNBOUND,
        OAuthStateStatus.EXPIRED,
        OAuthStateStatus.CONSUMED,
    ],
)
def test_invalid_oauth_state_maps_to_reauthorization(status: OAuthStateStatus) -> None:
    with pytest.raises(DomainError) as captured:
        require_valid_callback_state(status)

    assert captured.value.code is ErrorCode.AUTHORIZATION_REQUIRED
    assert "Restart sign-in" in captured.value.payload.recovery
