"""Synthetic offline tests for the proposed desktop OAuth core."""

import subprocess
import sys
import threading
from datetime import UTC, datetime, timedelta
from http.client import HTTPConnection
from urllib.parse import parse_qs, urlsplit

import pytest

from youtube_intelligence_mcp.credentials.contracts import (
    AuthorizationState,
    AuthorizedRequestFailure,
    OAuthScope,
    WorkflowCapability,
)
from youtube_intelligence_mcp.credentials.desktop import (
    DesktopOAuth,
    OAuthFailure,
    OAuthInvalidGrant,
)
from youtube_intelligence_mcp.credentials.loopback import LoopbackListener
from youtube_intelligence_mcp.credentials.runtime import CredentialRuntime
from youtube_intelligence_mcp.credentials.sessions import SessionRegistry


def test_credentials_first_import_in_fresh_process():
    subprocess.run(
        [sys.executable, "-c", "import youtube_intelligence_mcp.credentials"],
        check=True,
        timeout=10,
    )


class MemoryStore:
    def __init__(self):
        self.records = {}

    def load(self, owner):
        return self.records.get(owner.value)

    def save(self, owner, record):
        self.records[owner.value] = record

    def delete(self, owner):
        self.records.pop(owner.value, None)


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
    conn.request("GET", f"/oauth/callback?state={pending.state}&code=synthetic-code")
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


def test_context_factory_is_local_and_invalidates_on_close(tmp_path):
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
    runtime = CredentialRuntime(
        tmp_path / "lock",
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
