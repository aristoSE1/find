"""Synthetic vault replacement and owner isolation tests."""

from datetime import UTC, datetime

from youtube_intelligence_mcp.credentials.active_store import ActiveCredentialStore
from youtube_intelligence_mcp.credentials.contracts import OAuthScope
from youtube_intelligence_mcp.credentials.secure_store import StoredOAuthCredential
from youtube_intelligence_mcp.domain.owner import AuthenticatedOwnerContext


class Backend:
    def __init__(self):
        self.values = {}

    def get_password(self, service, username):
        return self.values.get((service, username))

    def set_password(self, service, username, password):
        self.values[(service, username)] = password

    def delete_password(self, service, username):
        del self.values[(service, username)]


def test_switch_replaces_entire_active_record_and_stale_clear_cannot_delete():
    backend = Backend()
    store = ActiveCredentialStore(lambda: backend)
    first, second = AuthenticatedOwnerContext("owner-a"), AuthenticatedOwnerContext("owner-b")
    record = StoredOAuthCredential(
        "subject", "access", "refresh", datetime.now(UTC), frozenset({OAuthScope.YOUTUBE_READONLY})
    )
    store.save(first, record)
    store.save(second, record)
    assert store.load(first) is None
    assert store.load(second) == record
    assert len(backend.values) == 1
    store.delete(first)
    assert store.load(second) == record
    store.delete(second)
    assert store.load_active() is None
