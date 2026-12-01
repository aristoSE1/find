"""Synthetic offline tests for the proposed desktop OAuth core."""

import base64
import hashlib
import json
import subprocess
import sys
import threading
from datetime import UTC, datetime, timedelta
from http.client import HTTPConnection
from urllib.parse import parse_qs, urlsplit

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from youtube_intelligence_mcp.credentials.contracts import (
    AuthorizationState,
    AuthorizedFailureKind,
    AuthorizedRequestFailure,
    OAuthScope,
    WorkflowCapability,
)
from youtube_intelligence_mcp.credentials.desktop import (
    DesktopOAuth,
    OAuthFailure,
    OAuthInvalidGrant,
    OAuthTransientFailure,
)
from youtube_intelligence_mcp.credentials.google_identity import GoogleIdentityVerifier
from youtube_intelligence_mcp.credentials.loopback import LoopbackListener
from youtube_intelligence_mcp.credentials.runtime import CredentialRuntime
from youtube_intelligence_mcp.credentials.sessions import SessionRegistry


def test_credentials_first_import_in_fresh_process():
    subprocess.run(
        [sys.executable, "-c", "import youtube_intelligence_mcp.credentials"],
        check=True,
        timeout=10,
    )


def test_restore_rotates_owner_and_keeps_one_active_record():
    store, http = MemoryStore(), FakeHTTP()

    def now():
        return datetime(2026, 1, 1, tzinfo=UTC)

    adapter = DesktopOAuth("synthetic-client", store, http, now, SessionRegistry(Verifier()))
    pending, _ = adapter.begin(WorkflowCapability.AUTHORIZED_LIBRARY_READ, 45678)
    old = adapter.finish(pending, pending.state, "synthetic-code")
    adapter.close()
    restarted = DesktopOAuth("synthetic-client", store, http, now, SessionRegistry(Verifier()))
    current = restarted.restore()
    assert current.owner != old.owner
    assert store.load(old.owner) is None
    assert store.load(current.owner).subject == "synthetic-subject"
    assert (
        restarted.authorization_for(old.owner, pending.scopes).state is AuthorizationState.MISSING
    )


def test_missing_refresh_is_reused_only_for_verified_same_subject():
    class MutableVerifier:
        subject = "first-subject"

        def verified_subject(self, identity_token, nonce, access_token):
            return self.subject

    class RefreshOmittingHTTP(FakeHTTP):
        omit = False

        def post(self, endpoint, data):
            value = super().post(endpoint, data)
            if self.omit:
                value.pop("refresh_token")
            return value

    store, http, verifier = MemoryStore(), RefreshOmittingHTTP(), MutableVerifier()
    adapter = DesktopOAuth(
        "synthetic-client",
        store,
        http,
        lambda: datetime(2026, 1, 1, tzinfo=UTC),
        SessionRegistry(verifier),
    )
    first, _ = adapter.begin(WorkflowCapability.AUTHORIZED_LIBRARY_READ, 45678)
    old = adapter.finish(first, first.state, "synthetic-code")
    http.omit = True
    second, _ = adapter.begin(WorkflowCapability.AUTHORIZED_LIBRARY_READ, 45678)
    current = adapter.finish(second, second.state, "synthetic-code")
    assert store.load(current.owner).refresh_token == "synthetic-refresh"
    assert current.owner != old.owner and store.load(old.owner) is None
    verifier.subject = "other-subject"
    third, _ = adapter.begin(WorkflowCapability.AUTHORIZED_LIBRARY_READ, 45678)
    with pytest.raises(OAuthFailure):
        adapter.finish(third, third.state, "synthetic-code")
    assert store.load(current.owner).subject == "first-subject"


def test_missing_refresh_cannot_upgrade_old_narrow_grant():
    class ScopeHTTP(FakeHTTP):
        upgrading = False

        def post(self, endpoint, data):
            result = super().post(endpoint, data)
            if self.upgrading:
                result["scope"] = OAuthScope.YOUTUBE.value
                result.pop("refresh_token")
            elif data.get("grant_type") == "refresh_token":
                result.pop("scope")
                result.pop("refresh_token")
            return result

    store, http = MemoryStore(), ScopeHTTP()
    adapter = DesktopOAuth(
        "synthetic-client",
        store,
        http,
        lambda: datetime(2026, 1, 1, tzinfo=UTC),
        SessionRegistry(Verifier()),
    )
    read, url = adapter.begin(WorkflowCapability.AUTHORIZED_LIBRARY_READ, 45678)
    assert parse_qs(urlsplit(url).query)["prompt"] == ["consent"]
    original = adapter.finish(read, read.state, "synthetic-code")
    http.upgrading = True
    write, _ = adapter.begin(WorkflowCapability.PLAYLIST_WRITE, 45678)
    with pytest.raises(OAuthFailure):
        adapter.finish(write, write.state, "synthetic-code")
    assert store.load(original.owner).scopes == frozenset({OAuthScope.YOUTUBE_READONLY})
    http.upgrading = False
    adapter.refresh(original)
    assert store.load(original.owner).scopes == frozenset({OAuthScope.YOUTUBE_READONLY})


def test_full_scope_grant_supports_read_but_readonly_does_not_support_write():
    class ScopeHTTP(FakeHTTP):
        def post(self, endpoint, data):
            result = super().post(endpoint, data)
            result["scope"] = OAuthScope.YOUTUBE.value
            return result

    store, http = MemoryStore(), ScopeHTTP()
    adapter = DesktopOAuth(
        "synthetic-client",
        store,
        http,
        lambda: datetime(2026, 1, 1, tzinfo=UTC),
        SessionRegistry(Verifier()),
    )
    pending, _ = adapter.begin(WorkflowCapability.AUTHORIZED_LIBRARY_READ, 45678)
    session = adapter.finish(pending, pending.state, "synthetic-code")
    assert (
        adapter.authorization_for(session.owner, frozenset({OAuthScope.YOUTUBE_READONLY})).state
        is AuthorizationState.ACTIVE
    )
    readonly = MemoryStore()
    read_adapter = DesktopOAuth(
        "synthetic-client",
        readonly,
        FakeHTTP(),
        lambda: datetime(2026, 1, 1, tzinfo=UTC),
        SessionRegistry(Verifier()),
    )
    read_pending, _ = read_adapter.begin(WorkflowCapability.AUTHORIZED_LIBRARY_READ, 45678)
    read_session = read_adapter.finish(read_pending, read_pending.state, "synthetic-code")
    assert (
        read_adapter.authorization_for(read_session.owner, frozenset({OAuthScope.YOUTUBE})).state
        is AuthorizationState.INSUFFICIENT_SCOPE
    )


class MemoryStore:
    def __init__(self):
        self.records = {}
        self.active = None

    def load(self, owner):
        return self.records.get(owner.value)

    def save(self, owner, record):
        self.records = {owner.value: record}
        self.active = owner

    def load_active(self):
        return (self.active, self.load(self.active)) if self.active is not None else None

    def delete(self, owner):
        self.records.pop(owner.value, None)
        if self.active == owner:
            self.active = None


class FakeHTTP:
    def __init__(self):
        self.calls = []
        self.revoked = True

    def post(self, endpoint, data):
        self.calls.append((endpoint, data))
        return {
            "access_token": "synthetic-access",
            "refresh_token": "synthetic-refresh",
            "expires_in": 3600,
            "scope": OAuthScope.YOUTUBE_READONLY.value,
            "id_token": "synthetic-id",
        }

    def revoke(self, endpoint, token):
        return self.revoked


class Verifier:
    def verified_subject(self, identity_token, nonce, access_token):
        assert identity_token == "synthetic-id" and nonce
        assert access_token == "synthetic-access"
        return "synthetic-subject"


def test_pkce_state_scope_exchange_refresh_and_revoke():
    now = datetime(2026, 1, 1, tzinfo=UTC)
    store, http = MemoryStore(), FakeHTTP()
    adapter = DesktopOAuth(
        "synthetic-client", store, http, lambda: now, SessionRegistry(Verifier())
    )
    pending, url = adapter.begin(WorkflowCapability.AUTHORIZED_LIBRARY_READ, 45678)
    query = parse_qs(urlsplit(url).query)
    assert query["code_challenge_method"] == ["S256"]
    assert query["scope"] == ["openid " + OAuthScope.YOUTUBE_READONLY.value]
    with pytest.raises(OAuthFailure):
        adapter.finish(pending, "wrong", "synthetic-code")
    assert http.calls == []
    session = adapter.finish(pending, pending.state, "synthetic-code")
    owner = session.owner
    assert adapter.authorization_for(owner, pending.scopes).state is AuthorizationState.ACTIVE
    with pytest.raises(OAuthFailure):
        adapter.finish(pending, pending.state, "synthetic-code")
    adapter.refresh(session)
    http.revoked = False
    assert not adapter.revoke_remote_grant(owner)
    assert store.load(owner) is not None
    http.revoked = True
    assert adapter.revoke_remote_grant(owner)
    assert store.load(owner) is None


def test_expired_state_does_not_exchange():
    clock = [datetime(2026, 1, 1, tzinfo=UTC)]
    store, http = MemoryStore(), FakeHTTP()
    adapter = DesktopOAuth(
        "synthetic-client", store, http, lambda: clock[0], SessionRegistry(Verifier())
    )
    pending, _ = adapter.begin(WorkflowCapability.AUTHORIZED_LIBRARY_READ, 45678)
    clock[0] += timedelta(minutes=11)
    with pytest.raises(OAuthFailure):
        adapter.finish(pending, pending.state, "code")
    assert http.calls == []


def test_loopback_to_bound_request_refresh_and_clear():
    store, http = MemoryStore(), FakeHTTP()
    adapter = DesktopOAuth(
        "synthetic-client",
        store,
        http,
        lambda: datetime(2026, 1, 1, tzinfo=UTC),
        SessionRegistry(Verifier()),
    )
    listener = LoopbackListener(timeout=5)
    pending, url = adapter.begin(WorkflowCapability.AUTHORIZED_LIBRARY_READ, listener.port)
    assert parse_qs(urlsplit(url).query)["nonce"] == [pending.nonce]
    result = []
    thread = threading.Thread(target=lambda: result.append(listener.receive()))
    thread.start()
    conn = HTTPConnection("127.0.0.1", listener.port, timeout=5)
    conn.request(
        "GET",
        f"/oauth/callback?state={pending.state}&code=synthetic-code"
        "&iss=https%3A%2F%2Faccounts.google.com",
    )
    assert conn.getresponse().status == 200
    conn.close()
    thread.join(5)
    session = adapter.finish(pending, *result[0])

    class Transport:
        def send(self, method, path, *, params, body, bearer):
            assert bearer == "synthetic-access"
            return 200, {"items": []}

    owner, client = adapter.bind_request(session, Transport())
    assert client.request("GET", "/youtube/v3/videos") == {"items": []}
    adapter.refresh(session)
    adapter.clear_session(session)
    assert store.load(owner) is None
    with pytest.raises(AuthorizedRequestFailure):
        client.request("GET", "/youtube/v3/videos")


def test_invalid_grant_invalidates_bound_session():
    clock = [datetime(2026, 1, 1, tzinfo=UTC)]
    store, http = MemoryStore(), FakeHTTP()
    adapter = DesktopOAuth(
        "synthetic-client", store, http, lambda: clock[0], SessionRegistry(Verifier())
    )
    pending, _ = adapter.begin(WorkflowCapability.AUTHORIZED_LIBRARY_READ, 45678)
    session = adapter.finish(pending, pending.state, "synthetic-code")
    clock[0] += timedelta(hours=2)
    http.post = lambda endpoint, data: (_ for _ in ()).throw(OAuthInvalidGrant())
    with pytest.raises(OAuthFailure):
        adapter.refresh(session)
    assert store.load(session.owner) is None
    assert (
        adapter.authorization_for(session.owner, pending.scopes).state is AuthorizationState.MISSING
    )


def test_transient_refresh_keeps_credentials_and_preserves_classification():
    clock = [datetime(2026, 1, 1, tzinfo=UTC)]
    store, http = MemoryStore(), FakeHTTP()
    adapter = DesktopOAuth(
        "synthetic-client", store, http, lambda: clock[0], SessionRegistry(Verifier())
    )
    pending, _ = adapter.begin(WorkflowCapability.AUTHORIZED_LIBRARY_READ, 45678)
    session = adapter.finish(pending, pending.state, "synthetic-code")
    clock[0] += timedelta(hours=2)
    http.post = lambda endpoint, data: (_ for _ in ()).throw(OAuthTransientFailure())
    _, client = adapter.bind_request(session, object())
    with pytest.raises(AuthorizedRequestFailure) as raised:
        client.request("GET", "/youtube/v3/videos")
    assert raised.value.kind is AuthorizedFailureKind.TRANSIENT
    assert store.load(session.owner) is not None


def test_context_factory_is_local_and_invalidates_on_close(tmp_path, monkeypatch):
    store, http = MemoryStore(), FakeHTTP()
    adapter = DesktopOAuth(
        "synthetic-client",
        store,
        http,
        lambda: datetime(2026, 1, 1, tzinfo=UTC),
        SessionRegistry(Verifier()),
    )
    pending, _ = adapter.begin(WorkflowCapability.AUTHORIZED_LIBRARY_READ, 45678)
    session = adapter.finish(pending, pending.state, "synthetic-code")
    calls_before = len(http.calls)
    monkeypatch.setattr(
        "youtube_intelligence_mcp.credentials.runtime.user_runtime_lock_path",
        lambda: tmp_path / "lock",
    )
    runtime = CredentialRuntime(
        adapter,
        object(),
        lambda request, owner: (request, owner),
        lambda writer: writer,
    )
    context = runtime.context(session)
    assert context.owner == session.owner
    assert context.write_provider[1] == session.owner.value
    assert len(http.calls) == calls_before
    runtime.close()
    assert (
        adapter.authorization_for(session.owner, pending.scopes).state is AuthorizationState.MISSING
    )


def test_restore_context_reuses_same_owner_across_calls(tmp_path, monkeypatch):
    store, http = MemoryStore(), FakeHTTP()

    def now():
        return datetime(2026, 1, 1, tzinfo=UTC)

    first = DesktopOAuth("synthetic-client", store, http, now, SessionRegistry(Verifier()))
    pending, _ = first.begin(WorkflowCapability.AUTHORIZED_LIBRARY_READ, 45678)
    first.finish(pending, pending.state, "synthetic-code")
    first.close()
    second = DesktopOAuth("synthetic-client", store, http, now, SessionRegistry(Verifier()))
    monkeypatch.setattr(
        "youtube_intelligence_mcp.credentials.runtime.user_runtime_lock_path",
        lambda: tmp_path / "lock",
    )
    runtime = CredentialRuntime(
        second, object(), lambda request, owner: (request, owner), lambda writer: writer
    )
    before = len(http.calls)
    assert runtime.restore_context().owner == runtime.restore_context().owner
    assert len(http.calls) == before
    runtime.close()


def test_real_signature_verifier_connected_to_exchange_and_restore():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    public["kid"] = "test-key"
    now = datetime.now(UTC)
    store = MemoryStore()

    class SignedHTTP(FakeHTTP):
        nonce = ""

        def post(self, endpoint, data):
            result = super().post(endpoint, data)
            result["id_token"] = jwt.encode(
                {
                    "iss": "https://accounts.google.com",
                    "aud": "synthetic-client",
                    "sub": "subject-a",
                    "iat": now,
                    "exp": now + timedelta(minutes=5),
                    "nonce": self.nonce,
                    "at_hash": base64.urlsafe_b64encode(
                        hashlib.sha256(b"synthetic-access").digest()[:16]
                    )
                    .rstrip(b"=")
                    .decode(),
                },
                key,
                algorithm="RS256",
                headers={"kid": "test-key"},
            )
            return result

    http = SignedHTTP()
    verifier = GoogleIdentityVerifier("synthetic-client", lambda force: {"keys": [public]})
    adapter = DesktopOAuth("synthetic-client", store, http, lambda: now, SessionRegistry(verifier))
    pending, _ = adapter.begin(WorkflowCapability.AUTHORIZED_LIBRARY_READ, 45678)
    http.nonce = pending.nonce
    session = adapter.finish(pending, pending.state, "synthetic-code")
    assert store.load(session.owner).subject == "subject-a"
    adapter.close()
    restored = DesktopOAuth("synthetic-client", store, http, lambda: now, SessionRegistry(verifier))
    new_session = restored.restore()
    assert new_session.owner != session.owner
    assert store.load(session.owner) is None
