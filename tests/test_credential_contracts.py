"""Offline tests for S2-06 OAuth credential and trusted-identity contracts."""

from __future__ import annotations

import pytest

from youtube_intelligence_mcp.application import AuthenticatedOwnerContext as PlaylistOwnerContext
from youtube_intelligence_mcp.credentials import (
    AuthenticatedOwnerContext,
    AuthorizationState,
    CredentialAuthorization,
    FakeCredentialStore,
    FakeOAuthStateValidator,
    OAuthScope,
    WorkflowCapability,
    require_authorization,
    required_scopes_for,
)
from youtube_intelligence_mcp.domain.errors import DomainError, ErrorCode


def test_minimum_scope_policy_is_specific_to_each_authorized_workflow() -> None:
    assert required_scopes_for(WorkflowCapability.AUTHORIZED_LIBRARY_READ) == frozenset(
        {OAuthScope.YOUTUBE_READONLY}
    )
    assert required_scopes_for(WorkflowCapability.PLAYLIST_WRITE) == frozenset(
        {OAuthScope.YOUTUBE}
    )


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

    store.clear_authorization(owner)

    assert store.cleared_owners == [owner]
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


def test_authorization_guard_rejects_missing_required_scope() -> None:
    owner = AuthenticatedOwnerContext("owner_local_42")
    store = FakeCredentialStore(
        authorizations={
            owner.value: CredentialAuthorization(
                AuthorizationState.INSUFFICIENT_SCOPE,
                frozenset({OAuthScope.YOUTUBE_READONLY}),
            )
        },
    )

    with pytest.raises(DomainError) as captured:
        require_authorization(store, owner, WorkflowCapability.PLAYLIST_WRITE)

    assert captured.value.code is ErrorCode.PERMISSION_DENIED


def test_fake_oauth_state_validator_accepts_only_the_expected_state() -> None:
    validator = FakeOAuthStateValidator(expected_state="synthetic-expected-state")

    assert validator.validate_callback_state("synthetic-other-state") is False
    assert validator.validate_callback_state("synthetic-expected-state") is True
    assert validator.validated_states == ["synthetic-other-state", "synthetic-expected-state"]
