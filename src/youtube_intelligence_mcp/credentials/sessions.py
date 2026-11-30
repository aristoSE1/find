"""Proposed trusted-session binding; identity verification is injected."""

from __future__ import annotations

import secrets
import threading
from collections.abc import Callable
from dataclasses import dataclass, field
from typing import Protocol

from ..domain.owner import AuthenticatedOwnerContext
from .authorized_http import BoundYouTubeRequest, Transport
from .contracts import AuthorizedFailureKind, AuthorizedRequestFailure


class IdentityVerifier(Protocol):
    """Verify Google issuer, audience, signature, nonce and expiry before returning subject."""

    def verified_subject(self, identity_token: str, nonce: str, access_token: str) -> str: ...


@dataclass(frozen=True, repr=False)
class BoundSession:
    """Opaque session capability; sensitive identity remains inside the registry."""

    owner: AuthenticatedOwnerContext
    _generation: int = field(repr=False)


class SessionRegistry:
    """Invalidate old owner-bound capabilities whenever authorization changes."""

    def __init__(self, verifier: IdentityVerifier) -> None:
        self._verifier = verifier
        self._lock = threading.RLock()
        self._generation = 0
        self._subject: str | None = None
        self._session: BoundSession | None = None

    def establish(
        self, identity_token: str, nonce: str, access_token: str, persist=None
    ) -> BoundSession:
        try:
            subject = self._verifier.verified_subject(identity_token, nonce, access_token)
            if not isinstance(subject, str) or not subject or len(subject) > 255:
                raise ValueError
        except Exception:
            raise AuthorizedRequestFailure(AuthorizedFailureKind.AUTH_REQUIRED) from None
        # Each authorization gets a fresh local identity so old proposals cannot revive.
        owner = AuthenticatedOwnerContext(secrets.token_hex(32))
        with self._lock:
            if persist is not None:
                try:
                    persist(owner, subject)
                except AuthorizedRequestFailure:
                    raise
                except Exception:
                    raise AuthorizedRequestFailure(AuthorizedFailureKind.AUTH_REQUIRED) from None
            self._generation += 1
            self._subject = subject
            self._session = BoundSession(owner, self._generation)
            return self._session

    def restore_from_store(self, store) -> BoundSession | None:
        """Rotate the local owner on restart using only the protected active record."""
        with self._lock:
            try:
                entry = store.load_active()
                if entry is None:
                    return None
                _, record = entry
                if not isinstance(record.subject, str) or not record.subject:
                    raise ValueError
                owner = AuthenticatedOwnerContext(secrets.token_hex(32))
                store.save(owner, record)
                self._generation += 1
                self._subject = record.subject
                self._session = BoundSession(owner, self._generation)
                return self._session
            except Exception:
                self.invalidate()
                raise AuthorizedRequestFailure(AuthorizedFailureKind.AUTH_REQUIRED) from None

    def clear(
        self, session: BoundSession, remove: Callable[[AuthenticatedOwnerContext], None]
    ) -> None:
        """Delete credentials and invalidate the matching session under the dispatch lock."""
        with self._lock:
            if self._session is not session:
                raise AuthorizedRequestFailure(AuthorizedFailureKind.AUTH_REQUIRED)
            remove(session.owner)
            self._generation += 1
            self._subject = None
            self._session = None

    def run_current(self, session: BoundSession, action):
        """Serialize a credential operation with account changes and dispatch."""
        with self._lock:
            if self._session is not session:
                raise AuthorizedRequestFailure(AuthorizedFailureKind.AUTH_REQUIRED)
            return action(session.owner, self._subject)

    def session_for_owner(self, owner: AuthenticatedOwnerContext) -> BoundSession:
        with self._lock:
            if self._session is None or self._session.owner != owner:
                raise AuthorizedRequestFailure(AuthorizedFailureKind.AUTH_REQUIRED)
            return self._session

    def invalidate(self) -> None:
        with self._lock:
            self._generation += 1
            self._subject = None
            self._session = None

    def invalidate_if_current(self, session: BoundSession) -> None:
        with self._lock:
            if self._session is session:
                self.invalidate()

    def require_current(self, session: BoundSession, subject: str) -> None:
        with self._lock:
            if self._session is not session or subject != self._subject:
                raise AuthorizedRequestFailure(AuthorizedFailureKind.AUTH_REQUIRED)

    def bind_token(
        self, session: BoundSession, load: Callable[[AuthenticatedOwnerContext], tuple[str, str]]
    ) -> Callable[[], str]:
        """Return a token getter that verifies session and credential subject on every use."""

        def token() -> str:
            with self._lock:
                if self._session is not session:
                    raise AuthorizedRequestFailure(AuthorizedFailureKind.AUTH_REQUIRED)
                try:
                    subject, access_token = load(session.owner)
                    self.require_current(session, subject)
                    if not isinstance(access_token, str) or not access_token:
                        raise ValueError
                    return access_token
                except AuthorizedRequestFailure:
                    raise
                except Exception:
                    raise AuthorizedRequestFailure(AuthorizedFailureKind.AUTH_REQUIRED) from None

        return token

    def bind_request(self, session: BoundSession, load, transport: Transport):
        """Create owner and request capability together from one current session.

        The registry lock spans each dispatch, so a switch or clear cannot complete
        while a request using the previous session is in flight.
        """
        registry = self
        with self._lock:
            if self._session is not session:
                raise AuthorizedRequestFailure(AuthorizedFailureKind.AUTH_REQUIRED)
            inner = BoundYouTubeRequest(self.bind_token(session, load), transport)

            class BoundRequest:
                def request(self, method, path, *, params=None, body=None):
                    with registry._lock:
                        if registry._session is not session:
                            raise AuthorizedRequestFailure(AuthorizedFailureKind.AUTH_REQUIRED)
                        return inner.request(method, path, params=params, body=body)

            return session.owner, BoundRequest()
