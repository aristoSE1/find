"""Synthetic loopback timeout and malformed callback coverage."""

import socket
import threading
import time
from http.client import HTTPConnection
from urllib.parse import urlencode

import pytest

from youtube_intelligence_mcp.credentials.loopback import CallbackFailure, LoopbackListener


@pytest.mark.parametrize(
    "issuers",
    [
        ["https://accounts.google.com"],
        [],
        ["https://untrusted.example"],
        ["accounts.google.com"],
        ["https://accounts.google.com", "https://accounts.google.com"],
        [""],
    ],
)
def test_google_callback_validates_issuer_before_accepting_code(issuers):
    listener = LoopbackListener(timeout=3)
    callbacks, errors = [], []

    def receive():
        try:
            callbacks.append(listener.receive())
        except CallbackFailure:
            errors.append(True)

    thread = threading.Thread(target=receive)
    thread.start()

    def send(issuer_values):
        query = [("state", "synthetic-state"), ("code", "synthetic-code")]
        query.extend(("iss", issuer) for issuer in issuer_values)
        conn = HTTPConnection("127.0.0.1", listener.port, timeout=2)
        try:
            conn.request("GET", "/oauth/callback?" + urlencode(query))
            response = conn.getresponse()
            body = response.read()
            assert body == b"Return to the application."
            return response.status
        finally:
            conn.close()

    try:
        valid = issuers == ["https://accounts.google.com"]
        assert send(issuers) == (200 if valid else 400)
        if not valid:
            assert send(["https://accounts.google.com"]) == 200
        thread.join(3)
        assert not thread.is_alive()
        assert callbacks == [("synthetic-state", "synthetic-code")]
        assert errors == []
    finally:
        listener.close()
        thread.join(3)


def test_partial_request_has_absolute_deadline():
    listener = LoopbackListener(timeout=0.2)
    client = socket.create_connection(("127.0.0.1", listener.port), timeout=2)
    client.sendall(b"GET /oauth/callback?state=")
    started = time.monotonic()
    with pytest.raises(CallbackFailure):
        listener.receive()
    assert time.monotonic() - started < 2
    client.close()


def test_cancel_unblocks_waiter_and_listener_cannot_be_reused():
    listener = LoopbackListener(timeout=5)
    errors = []

    def wait():
        try:
            listener.receive()
        except CallbackFailure:
            errors.append(True)

    thread = threading.Thread(target=wait)
    thread.start()
    time.sleep(0.05)
    listener.close()
    thread.join(2)
    assert not thread.is_alive() and errors == [True]
    with pytest.raises(CallbackFailure):
        listener.receive()


def test_unrelated_request_does_not_consume_valid_callback():
    listener = LoopbackListener(timeout=3)
    callbacks = []
    thread = threading.Thread(target=lambda: callbacks.append(listener.receive()))
    thread.start()
    conn = HTTPConnection("127.0.0.1", listener.port, timeout=2)
    conn.request("GET", "/favicon.ico")
    response = conn.getresponse()
    assert response.status == 400
    response.read()
    conn.close()
    conn = HTTPConnection("127.0.0.1", listener.port, timeout=2)
    conn.request(
        "GET",
        "/oauth/callback?state=synthetic-state&code=synthetic-code"
        "&iss=https%3A%2F%2Faccounts.google.com",
    )
    response = conn.getresponse()
    assert response.status == 200
    response.read()
    conn.close()
    thread.join(3)
    assert callbacks == [("synthetic-state", "synthetic-code")]


@pytest.mark.parametrize("query", ["state=a&state=b&code=c", "state=a&error=denied", "state=a"])
def test_malformed_callbacks_fail_without_returning_data(query):
    listener = LoopbackListener(timeout=2)
    errors = []

    def receive():
        try:
            listener.receive()
        except CallbackFailure:
            errors.append(True)

    thread = threading.Thread(target=receive)
    thread.start()
    conn = HTTPConnection("127.0.0.1", listener.port, timeout=2)
    conn.request("GET", "/oauth/callback?" + query)
    assert conn.getresponse().status == 400
    conn.close()
    thread.join(3)
    assert errors == [True]
