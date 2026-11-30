"""Synthetic identity and stale session tests."""

import threading

import pytest

from youtube_intelligence_mcp.credentials.contracts import AuthorizedRequestFailure
from youtube_intelligence_mcp.credentials.sessions import SessionRegistry


class Verifier:
    def verified_subject(self, identity_token, nonce, access_token):
        if nonce != "synthetic-nonce":
            raise ValueError("sensitive verification details")
        return identity_token


def test_switch_and_clear_invalidate_old_token_getter():
    registry = SessionRegistry(Verifier())
    first = registry.establish("subject-a", "synthetic-nonce", "synthetic-token")
    token = registry.bind_token(first, lambda owner: ("subject-a", "synthetic-token"))
    assert token() == "synthetic-token"
    second = registry.establish("subject-b", "synthetic-nonce", "synthetic-token")
    assert first.owner != second.owner
    with pytest.raises(AuthorizedRequestFailure):
        token()
    current = registry.bind_token(second, lambda owner: ("subject-b", "synthetic-token"))
    registry.invalidate()
    with pytest.raises(AuthorizedRequestFailure):
        current()


def test_reauthorization_of_same_subject_gets_new_owner():
    registry = SessionRegistry(Verifier())
    first = registry.establish("subject-a", "synthetic-nonce", "synthetic-token")
    second = registry.establish("subject-a", "synthetic-nonce", "synthetic-token")
    assert first.owner != second.owner
    with pytest.raises(AuthorizedRequestFailure):
        registry.require_current(first, "subject-a")


def test_wrong_subject_and_unverified_identity_fail_closed():
    registry = SessionRegistry(Verifier())
    with pytest.raises(AuthorizedRequestFailure):
        registry.establish("subject-a", "wrong-nonce", "synthetic-token")
    session = registry.establish("subject-a", "synthetic-nonce", "synthetic-token")
    token = registry.bind_token(session, lambda owner: ("subject-b", "synthetic-token"))
    with pytest.raises(AuthorizedRequestFailure):
        token()


def test_owner_and_request_share_session_and_switch_waits_for_dispatch():
    registry = SessionRegistry(Verifier())
    session = registry.establish("subject-a", "synthetic-nonce", "synthetic-token")
    entered, release, switched = threading.Event(), threading.Event(), threading.Event()

    class Transport:
        def send(self, method, path, *, params, body, bearer):
            entered.set()
            assert release.wait(5)
            return 200, {"items": []}

    owner, request = registry.bind_request(
        session, lambda owner: ("subject-a", "synthetic-token"), Transport()
    )
    assert owner is session.owner
    worker = threading.Thread(target=lambda: request.request("GET", "/youtube/v3/videos"))
    worker.start()
    assert entered.wait(5)

    def switch():
        registry.establish("subject-b", "synthetic-nonce", "synthetic-token")
        switched.set()

    switcher = threading.Thread(target=switch)
    switcher.start()
    assert not switched.wait(0.1)
    release.set()
    worker.join(5)
    switcher.join(5)
    assert switched.is_set()
    with pytest.raises(AuthorizedRequestFailure):
        request.request("GET", "/youtube/v3/videos")
