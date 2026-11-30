"""Single active credential and opaque owner in one atomic OS-vault value."""

import json
import threading
from datetime import UTC, datetime

from ..domain.owner import AuthenticatedOwnerContext
from .contracts import OAuthScope
from .secure_store import SecureStoreFailure, StoredOAuthCredential, _system_backend

_TARGET = "youtube-video-intelligence-mcp.active.v1"
_LOCK = threading.RLock()


class ActiveCredentialStore:
    """Only one account is active; a replacement leaves no separate old token record."""

    def __init__(self, backend_factory=_system_backend):
        try:
            self._backend = backend_factory()
        except Exception:
            raise SecureStoreFailure() from None

    def load_active(self):
        with _LOCK:
            try:
                raw = self._backend.get_password(_TARGET, "oauth")
                if raw is None:
                    return None
                if not isinstance(raw, str) or len(raw.encode()) > 32768:
                    raise ValueError
                value = json.loads(raw)
                if (
                    not isinstance(value, dict)
                    or set(value)
                    != {
                        "version",
                        "owner",
                        "subject",
                        "access_token",
                        "refresh_token",
                        "expires_at",
                        "scopes",
                    }
                    or type(value["version"]) is not int
                    or value["version"] != 1
                ):
                    raise ValueError
                if not isinstance(value["scopes"], list) or not all(
                    isinstance(scope, str) for scope in value["scopes"]
                ):
                    raise ValueError
                owner = AuthenticatedOwnerContext(value["owner"])
                record = StoredOAuthCredential(
                    value["subject"],
                    value["access_token"],
                    value["refresh_token"],
                    datetime.fromisoformat(value["expires_at"]),
                    frozenset(OAuthScope(scope) for scope in value["scopes"]),
                )
                return owner, record
            except Exception:
                raise SecureStoreFailure() from None

    def load(self, owner):
        entry = self.load_active()
        return entry[1] if entry and entry[0] == owner else None

    def save(self, owner, record):
        with _LOCK:
            try:
                if not isinstance(owner, AuthenticatedOwnerContext) or not isinstance(
                    record, StoredOAuthCredential
                ):
                    raise ValueError
                data = {
                    "version": 1,
                    "owner": owner.value,
                    "subject": record.subject,
                    "access_token": record.access_token,
                    "refresh_token": record.refresh_token,
                    "expires_at": record.expires_at.astimezone(UTC).isoformat(),
                    "scopes": sorted(scope.value for scope in record.scopes),
                }
                raw = json.dumps(data, separators=(",", ":"))
                if len(raw.encode()) > 32768:
                    raise ValueError
                self._backend.set_password(_TARGET, "oauth", raw)
            except Exception:
                raise SecureStoreFailure() from None

    def delete(self, owner):
        with _LOCK:
            try:
                entry = self.load_active()
                if entry is not None and entry[0] == owner:
                    self._backend.delete_password(_TARGET, "oauth")
            except Exception:
                raise SecureStoreFailure() from None
