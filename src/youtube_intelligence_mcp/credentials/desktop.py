"""Review-only desktop OAuth core; all secret storage and HTTP are injected."""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets
import threading
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from typing import Protocol
from urllib.parse import urlencode

from .contracts import (
    AuthenticatedOwnerContext,
    AuthorizationState,
    AuthorizedFailureKind,
    AuthorizedRequestFailure,
    CredentialAuthorization,
    OAuthScope,
    WorkflowCapability,
    required_scopes_for,
    scopes_cover,
)
from .secure_store import StoredOAuthCredential as TokenRecord
from .sessions import BoundSession, SessionRegistry

AUTH_ENDPOINT = "https://accounts.google.com/o/oauth2/v2/auth"
TOKEN_ENDPOINT = "https://oauth2.googleapis.com/token"
REVOKE_ENDPOINT = "https://oauth2.googleapis.com/revoke"


class OAuthFailure(Exception):
    """Safe failure that does not carry credentials or provider payloads."""


class OAuthInvalidGrant(OAuthFailure):
    """The grant is no longer valid; authorization must be repeated."""


class OAuthTransientFailure(OAuthFailure):
    """A temporary token endpoint failure; retain the existing credential."""


class SecureStore(Protocol):
    """Adapter for an approved OS credential backend; no plaintext fallback."""

    def load(self, owner: AuthenticatedOwnerContext) -> TokenRecord | None: ...
    def save(self, owner: AuthenticatedOwnerContext, record: TokenRecord) -> None: ...
    def delete(self, owner: AuthenticatedOwnerContext) -> None: ...


class OAuthHTTP(Protocol):
    def post(self, endpoint: str, data: dict[str, str]) -> dict[str, object]: ...
    def revoke(self, endpoint: str, token: str) -> bool: ...


@dataclass(repr=False)
class PendingAuthorization:
    state: str
    verifier: str
    nonce: str
    redirect_uri: str
    scopes: frozenset[OAuthScope]
    expires_at: datetime
    consumed: bool = field(default=False)
    lock: threading.Lock = field(default_factory=threading.Lock)


class DesktopOAuth:
    """Owner-bound OAuth lifecycle with explicit injected dependencies."""

    def __init__(
        self,
        client_id: str,
        store: SecureStore,
        http: OAuthHTTP,
        now,
        sessions: SessionRegistry,
        *,
        client_secret: str | None = None,
    ) -> None:
        self._client_id = client_id
        self._store = store
        self._http = http
        self._now = now
        self._sessions = sessions
        self._client_secret = client_secret

    def _client_fields(self) -> dict[str, str]:
        fields = {"client_id": self._client_id}
        if self._client_secret:
            fields["client_secret"] = self._client_secret
        return fields

    def begin(self, capability: WorkflowCapability, port: int):
        if isinstance(port, bool) or not isinstance(port, int) or not 1 <= port <= 65535:
            raise OAuthFailure("Invalid loopback listener.")
        state = secrets.token_urlsafe(32)
        verifier = secrets.token_urlsafe(64)
        nonce = secrets.token_urlsafe(32)
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(
            b"="
        )
        redirect = f"http://127.0.0.1:{port}/oauth/callback"
        scopes = required_scopes_for(capability)
        pending = PendingAuthorization(
            state, verifier, nonce, redirect, scopes, self._now() + timedelta(minutes=10)
        )
        params = {
            "client_id": self._client_id,
            "redirect_uri": redirect,
            "response_type": "code",
            "scope": "openid " + " ".join(sorted(scopes)),
            "state": state,
            "nonce": nonce,
            "access_type": "offline",
            "prompt": "consent",
            "code_challenge": challenge.decode(),
            "code_challenge_method": "S256",
        }
        return pending, f"{AUTH_ENDPOINT}?{urlencode(params)}"

    def start_loopback(self, capability: WorkflowCapability, timeout: float = 120):
        """Bind the callback listener before returning an authorization URL."""
        from .loopback import LoopbackListener

        listener = LoopbackListener(timeout)
        try:
            pending, url = self.begin(capability, listener.port)
            return listener, pending, url
        except Exception:
            listener.close()
            raise

    def finish(self, pending: PendingAuthorization, state: str, code: str) -> BoundSession:
        with pending.lock:
            if (
                pending.consumed
                or pending.expires_at <= self._now()
                or not isinstance(state, str)
                or not hmac.compare_digest(pending.state.encode(), state.encode())
            ):
                raise OAuthFailure("Authorization session is invalid; start again.")
            pending.consumed = True
        if not isinstance(code, str) or not code:
            raise OAuthFailure("Authorization was not completed.")
        try:
            result = self._http.post(
                TOKEN_ENDPOINT,
                {
                    **self._client_fields(),
                    "code": code,
                    "code_verifier": pending.verifier,
                    "redirect_uri": pending.redirect_uri,
                    "grant_type": "authorization_code",
                },
            )
            identity = result.get("id_token")
            access_token = result.get("access_token")
            if not isinstance(identity, str) or not identity or not isinstance(access_token, str):
                raise OAuthFailure("Identity is missing.")

            def persist(owner, subject):
                prior = self._store.load_active()
                previous = prior[1] if prior is not None and prior[1].subject == subject else None
                record = self._record(result, pending.scopes, previous, subject=subject)
                self._store.save(owner, record)

            return self._sessions.establish(identity, pending.nonce, access_token, persist)
        except Exception:
            raise OAuthFailure("Authorization could not be completed.") from None

    def _record(
        self,
        result: dict[str, object],
        requested: frozenset[OAuthScope],
        previous: TokenRecord | None = None,
        *,
        subject: str,
    ) -> TokenRecord:
        access = result.get("access_token")
        refresh = result.get("refresh_token") or (previous.refresh_token if previous else None)
        expires = result.get("expires_in")
        raw_scope = result.get("scope")
        if raw_scope is None and previous is not None:
            raw_scope = " ".join(previous.scopes)
        if not isinstance(access, str) or not access or not isinstance(refresh, str) or not refresh:
            raise OAuthFailure("Authorization requires sign-in again.")
        if isinstance(expires, bool) or not isinstance(expires, int) or expires <= 0:
            raise OAuthFailure("Authorization response is invalid.")
        if not isinstance(raw_scope, str):
            raise OAuthFailure("Authorization scope is missing.")
        scopes = frozenset(scope for scope in OAuthScope if scope.value in raw_scope.split())
        if not scopes_cover(scopes, requested):
            raise OAuthFailure("Required scope was not granted.")
        if not result.get("refresh_token") and (
            previous is None
            or previous.subject != subject
            or not scopes_cover(previous.scopes, scopes)
        ):
            raise OAuthFailure("Authorization requires sign-in again.")
        return TokenRecord(
            subject, access, refresh, self._now() + timedelta(seconds=expires), scopes
        )

    def authorization_for(self, owner, required_scopes):
        try:
            self._sessions.session_for_owner(owner)
        except Exception:
            return CredentialAuthorization(AuthorizationState.MISSING)
        record = self._store.load(owner)
        if record is None:
            return CredentialAuthorization(AuthorizationState.MISSING)
        if not scopes_cover(record.scopes, required_scopes):
            return CredentialAuthorization(AuthorizationState.INSUFFICIENT_SCOPE, record.scopes)
        # A refreshable grant can pass local authorization without contacting Google.
        # Refresh occurs only when the preflighted provider requests a token.
        return CredentialAuthorization(AuthorizationState.ACTIVE, record.scopes)

    def refresh(self, session: BoundSession) -> None:
        def perform(owner, subject):
            old = self._store.load(owner)
            if old is None or old.subject != subject:
                raise OAuthFailure("Authorization required.")
            result = self._http.post(
                TOKEN_ENDPOINT,
                {
                    **self._client_fields(),
                    "refresh_token": old.refresh_token,
                    "grant_type": "refresh_token",
                },
            )
            self._store.save(owner, self._record(result, old.scopes, old, subject=subject))

        try:
            self._sessions.run_current(session, perform)
        except OAuthInvalidGrant:
            try:
                self._sessions.clear(session, self._store.delete)
            except Exception:
                self._sessions.invalidate_if_current(session)
            raise OAuthFailure("Authorization needs to be renewed.") from None
        except OAuthTransientFailure:
            raise AuthorizedRequestFailure(AuthorizedFailureKind.TRANSIENT) from None
        except Exception:
            raise OAuthFailure("Authorization needs to be renewed.") from None

    def bind_request(self, session: BoundSession, transport):
        def load(owner):
            record = self._store.load(owner)
            if record is None:
                raise OAuthFailure("Authorization required.")
            if record.expires_at <= self._now():
                self.refresh(session)
                record = self._store.load(owner)
                if record is None or record.expires_at <= self._now():
                    raise OAuthFailure("Authorization required.")
            return record.subject, record.access_token

        return self._sessions.bind_request(session, load, transport)

    def restore(self) -> BoundSession | None:
        """Restore locally, rotating owner identity before any request is exposed."""
        return self._sessions.restore_from_store(self._store)

    def clear_session(self, session: BoundSession) -> None:
        self._sessions.clear(session, self._store.delete)

    def close(self) -> None:
        """Invalidate all request capabilities before releasing the runtime lock."""
        self._sessions.invalidate()

    def clear_local_authorization(self, owner: AuthenticatedOwnerContext) -> None:
        self.clear_session(self._sessions.session_for_owner(owner))

    def revoke_remote_grant(self, owner: AuthenticatedOwnerContext) -> bool:
        try:
            session = self._sessions.session_for_owner(owner)

            def revoke(current, subject):
                record = self._store.load(current)
                if record is None or record.subject != subject:
                    return False
                if not self._http.revoke(REVOKE_ENDPOINT, record.refresh_token):
                    return False
                self._sessions.clear(session, self._store.delete)
                return True

            return self._sessions.run_current(session, revoke)
        except Exception:
            return False
