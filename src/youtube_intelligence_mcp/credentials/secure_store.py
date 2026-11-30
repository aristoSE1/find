"""FR-6.4: versioned OAuth records kept only in an approved OS credential vault."""

from __future__ import annotations

import json
import threading
from collections.abc import Callable
from contextlib import contextmanager
from dataclasses import dataclass
from datetime import UTC, datetime
from importlib import import_module
from typing import Protocol

from ..domain.owner import AuthenticatedOwnerContext
from .contracts import OAuthScope

_SERVICE = "youtube-video-intelligence-mcp.oauth.v1"
_MAX_RECORD_BYTES = 32_768
_LOCK = threading.RLock()


class SecureStoreFailure(Exception):
    """Fixed diagnostic; backend errors and credential values never leave this layer."""

    def __init__(self) -> None:
        super().__init__("Secure credential storage is unavailable or invalid.")


@dataclass(frozen=True, slots=True, repr=False)
class StoredOAuthCredential:
    """Private adapter record, never an MCP result or log record."""

    subject: str
    access_token: str
    refresh_token: str
    expires_at: datetime
    scopes: frozenset[OAuthScope]

    def __post_init__(self) -> None:
        try:
            for value, bound in (
                (self.subject, 255),
                (self.access_token, 8192),
                (self.refresh_token, 8192),
            ):
                if not isinstance(value, str) or not value or len(value) > bound:
                    raise ValueError
                if any(ord(character) < 32 or ord(character) == 127 for character in value):
                    raise ValueError
            if not isinstance(self.expires_at, datetime) or self.expires_at.utcoffset() is None:
                raise ValueError
            if not isinstance(self.scopes, frozenset) or not self.scopes:
                raise ValueError
            if not all(isinstance(scope, OAuthScope) for scope in self.scopes):
                raise ValueError
        except Exception:
            raise SecureStoreFailure() from None


class VaultBackend(Protocol):
    """Whole-record replacement in a trusted credential backend."""

    def get_password(self, service: str, username: str) -> str | None: ...
    def set_password(self, service: str, username: str, password: str) -> None: ...
    def delete_password(self, service: str, username: str) -> None: ...


class _WindowsVault:
    """One native target per owner, with no keyring shadow/backup credential."""

    def __init__(self) -> None:
        self._api = import_module("win32cred")
        self._errors = import_module("pywintypes")

    def get_password(self, service: str, username: str) -> str | None:
        try:
            value = self._api.CredRead(service, self._api.CRED_TYPE_GENERIC, 0)
        except self._errors.error as error:
            if error.winerror == 1168:
                return None
            raise
        if value["UserName"] != username:
            raise ValueError
        blob = value["CredentialBlob"]
        return blob.decode("utf-16-le") if isinstance(blob, bytes) else str(blob)

    def set_password(self, service: str, username: str, password: str) -> None:
        self._api.CredWrite(
            {
                "Type": self._api.CRED_TYPE_GENERIC,
                "TargetName": service,
                "UserName": username,
                "CredentialBlob": password.encode("utf-16-le"),
                "Persist": self._api.CRED_PERSIST_LOCAL_MACHINE,
            },
            0,
        )

    def delete_password(self, service: str, username: str) -> None:
        self._api.CredDelete(service, self._api.CRED_TYPE_GENERIC, 0)


def _system_backend() -> VaultBackend:
    """Select an OS vault explicitly; do not load configured third-party backends."""

    import sys

    try:
        if sys.platform == "win32":
            return _WindowsVault()
        module, name = (
            ("keyring.backends.macOS", "Keyring")
            if sys.platform == "darwin"
            else ("keyring.backends.SecretService", "Keyring")
            if sys.platform.startswith("linux")
            else (None, None)
        )
        if module is None or name is None:
            raise ValueError
        backend = getattr(import_module(module), name)()
        if backend.priority <= 0:
            raise ValueError
        return backend
    except Exception:
        raise SecureStoreFailure() from None


class OSKeyringCredentialStore:
    """Adapter-private storage; inject a synthetic backend only in offline tests.

    One native vault value contains the complete versioned record. Replacing it
    avoids torn access/refresh/subject updates. ``locked`` serializes lifecycle
    operations across store instances in this process; it is not a distributed
    refresh lock. The OAuth composition must enforce one active local session.
    """

    def __init__(self, backend_factory: Callable[[], VaultBackend] = _system_backend) -> None:
        try:
            self._backend = backend_factory()
        except Exception:
            raise SecureStoreFailure() from None

    @contextmanager
    def locked(self):
        """Hold around load/refresh/save, clear, or account-switch transitions."""
        with _LOCK:
            yield

    @staticmethod
    def _target(owner: AuthenticatedOwnerContext) -> str:
        if not isinstance(owner, AuthenticatedOwnerContext):
            raise SecureStoreFailure()
        return f"{_SERVICE}/{owner.value}"

    def load(self, owner: AuthenticatedOwnerContext) -> StoredOAuthCredential | None:
        with _LOCK:
            try:
                raw = self._backend.get_password(self._target(owner), "oauth")
                if raw is None:
                    return None
                if not isinstance(raw, str) or len(raw.encode("utf-8")) > _MAX_RECORD_BYTES:
                    raise ValueError
                value = json.loads(raw)
                if not isinstance(value, dict) or set(value) != {
                    "version",
                    "subject",
                    "access_token",
                    "refresh_token",
                    "expires_at",
                    "scopes",
                }:
                    raise ValueError
                if type(value["version"]) is not int or value["version"] != 1:
                    raise ValueError
                scopes = value["scopes"]
                if not isinstance(scopes, list) or not all(isinstance(s, str) for s in scopes):
                    raise ValueError
                return StoredOAuthCredential(
                    subject=value["subject"],
                    access_token=value["access_token"],
                    refresh_token=value["refresh_token"],
                    expires_at=datetime.fromisoformat(value["expires_at"]),
                    scopes=frozenset(OAuthScope(scope) for scope in scopes),
                )
            except Exception:
                raise SecureStoreFailure() from None

    def save(self, owner: AuthenticatedOwnerContext, record: StoredOAuthCredential) -> None:
        with _LOCK:
            try:
                target = self._target(owner)
                if not isinstance(record, StoredOAuthCredential):
                    raise ValueError
                raw = json.dumps(
                    {
                        "version": 1,
                        "subject": record.subject,
                        "access_token": record.access_token,
                        "refresh_token": record.refresh_token,
                        "expires_at": record.expires_at.astimezone(UTC).isoformat(),
                        "scopes": sorted(scope.value for scope in record.scopes),
                    },
                    separators=(",", ":"),
                )
                if len(raw.encode("utf-8")) > _MAX_RECORD_BYTES:
                    raise ValueError
                self._backend.set_password(target, "oauth", raw)
            except Exception:
                raise SecureStoreFailure() from None

    def delete(self, owner: AuthenticatedOwnerContext) -> None:
        with _LOCK:
            try:
                target = self._target(owner)
                if self._backend.get_password(target, "oauth") is not None:
                    self._backend.delete_password(target, "oauth")
            except Exception:
                raise SecureStoreFailure() from None
