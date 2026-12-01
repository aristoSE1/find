"""FR-6.4: synthetic-only OS vault boundary regressions."""

from datetime import UTC, datetime

import pytest

from youtube_intelligence_mcp.credentials import OAuthScope
from youtube_intelligence_mcp.credentials import secure_store as module
from youtube_intelligence_mcp.credentials.secure_store import (
    OSKeyringCredentialStore,
    SecureStoreFailure,
    StoredOAuthCredential,
)
from youtube_intelligence_mcp.domain.owner import AuthenticatedOwnerContext

OWNER = AuthenticatedOwnerContext("synthetic-owner")
OTHER = AuthenticatedOwnerContext("other-owner")


class FakeVault:
    def __init__(self):
        self.values = {}
        self.writes = 0
        self.fail = False

    def get_password(self, service, username):
        return self.values.get((service, username))

    def set_password(self, service, username, password):
        if self.fail:
            raise RuntimeError("synthetic-sensitive-backend-detail")
        self.values[service, username] = password
        self.writes += 1

    def delete_password(self, service, username):
        if self.fail:
            raise RuntimeError("synthetic-sensitive-backend-detail")
        del self.values[service, username]


def record(access="synthetic-access"):
    return StoredOAuthCredential(
        "synthetic-verified-subject", access, "synthetic-refresh",
        datetime(2030, 1, 1, tzinfo=UTC), frozenset({OAuthScope.YOUTUBE_READONLY}),
    )


def test_record_reopens_and_is_owner_isolated_without_secret_repr():
    vault = FakeVault()
    store = OSKeyringCredentialStore(lambda: vault)
    original = record()
    store.save(OWNER, original)
    reopened = OSKeyringCredentialStore(lambda: vault)
    assert reopened.load(OWNER) == original
    assert reopened.load(OTHER) is None
    assert "synthetic-access" not in repr(original)
    assert "synthetic-verified-subject" not in repr(original)
    assert vault.writes == 1
    reopened.delete(OWNER)
    reopened.delete(OWNER)
    assert store.load(OWNER) is None


def test_failed_replacement_preserves_original_and_redacts_error():
    vault = FakeVault()
    store = OSKeyringCredentialStore(lambda: vault)
    original = record()
    store.save(OWNER, original)
    vault.fail = True
    with pytest.raises(SecureStoreFailure) as error:
        store.save(OWNER, record("synthetic-new-access"))
    assert store.load(OWNER) == original
    assert str(error.value) == "Secure credential storage is unavailable or invalid."
    assert error.value.__suppress_context__
    with pytest.raises(SecureStoreFailure):
        store.delete(OWNER)
    assert store.load(OWNER) == original


@pytest.mark.parametrize(
    "raw", ["not-json", "[]", "{}", '"text"', "x" * 32769],
    ids=["malformed", "list", "missing-fields", "string", "oversized"],
)
def test_corrupt_records_fail_closed_without_mutation(raw):
    vault = FakeVault()
    store = OSKeyringCredentialStore(lambda: vault)
    store.save(OWNER, record())
    key = next(iter(vault.values))
    vault.values[key] = raw
    with pytest.raises(SecureStoreFailure):
        store.load(OWNER)
    assert vault.values[key] == raw
    assert vault.writes == 1


@pytest.mark.parametrize("field,value", [
    ("subject", ""), ("access_token", "bad\nvalue"), ("refresh_token", ""),
    ("expires_at", datetime(2030, 1, 1)), ("scopes", frozenset({"untrusted-scope"})),
])
def test_record_rejects_invalid_sensitive_fields(field, value):
    values = dict(subject="subject", access_token="access", refresh_token="refresh",
                  expires_at=datetime(2030, 1, 1, tzinfo=UTC),
                  scopes=frozenset({OAuthScope.YOUTUBE_READONLY}))
    values[field] = value
    with pytest.raises(SecureStoreFailure):
        StoredOAuthCredential(**values)


def test_system_backend_ignores_configured_plaintext_or_chainer(monkeypatch):
    imports = []

    class Native:
        priority = 1

    class BackendModule:
        Keyring = Native

    def imported(name):
        imports.append(name)
        return BackendModule

    monkeypatch.setattr("sys.platform", "darwin")
    monkeypatch.setattr(module, "import_module", imported)
    assert isinstance(module._system_backend(), Native)
    assert imports == ["keyring.backends.macOS"]


def test_windows_native_replacement_has_one_write_and_no_shadow_copy(monkeypatch):
    class NativeError(Exception):
        def __init__(self, code):
            self.winerror = code

    class Errors:
        error = NativeError

    class API:
        CRED_TYPE_GENERIC = 1
        CRED_PERSIST_LOCAL_MACHINE = 2

        def __init__(self):
            self.values = {}
            self.writes = 0
            self.fail = False

        def CredRead(self, target, kind, flags):
            if target not in self.values:
                raise NativeError(1168)
            return self.values[target]

        def CredWrite(self, value, flags):
            if not isinstance(value["CredentialBlob"], str):
                raise TypeError("Synthetic pywin32 binding requires Unicode text.")
            if self.fail:
                raise NativeError(5)
            stored = dict(value)
            stored["CredentialBlob"] = value["CredentialBlob"].encode("utf-16-le")
            self.values[value["TargetName"]] = stored
            self.writes += 1

        def CredDelete(self, target, kind, flags):
            del self.values[target]

    api = API()
    monkeypatch.setattr("sys.platform", "win32")
    monkeypatch.setattr(
        module, "import_module", lambda name: api if name == "win32cred" else Errors
    )
    store = OSKeyringCredentialStore()
    store.save(OWNER, record())
    store.save(OTHER, record("other-access"))
    store.save(OWNER, record("new-access"))
    assert api.writes == 3
    assert len(api.values) == 2  # No shadow credentials contain previous tokens.
    assert store.load(OTHER).access_token == "other-access"
    api.fail = True
    with pytest.raises(SecureStoreFailure):
        store.save(OWNER, record("failed-access"))
    assert store.load(OWNER).access_token == "new-access"
    store.delete(OWNER)
    assert store.load(OWNER) is None
    assert store.load(OTHER).access_token == "other-access"


def test_unavailable_os_vault_fails_without_plaintext_fallback(monkeypatch):
    def unavailable(name):
        raise RuntimeError("synthetic-sensitive-backend-detail")

    monkeypatch.setattr(module, "import_module", unavailable)
    with pytest.raises(SecureStoreFailure) as error:
        OSKeyringCredentialStore()
    assert "synthetic-sensitive" not in str(error.value)


def test_lifecycle_lock_is_shared_across_instances():
    vault = FakeVault()
    first, second = (OSKeyringCredentialStore(lambda: vault) for _ in range(2))
    with first.locked(), second.locked():
        first.save(OWNER, record())
        second.save(OWNER, record("refreshed-access"))
    assert first.load(OWNER).access_token == "refreshed-access"
