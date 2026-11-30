"""Synthetic OAuth HTTP transport tests; no external calls."""

import pytest

from youtube_intelligence_mcp.credentials.desktop import TOKEN_ENDPOINT, OAuthFailure
from youtube_intelligence_mcp.credentials.google_http import GoogleOAuthHTTP


class Connection:
    calls = []
    status = 200

    def __init__(self, host, timeout):
        self.calls.append((host, timeout))

    def request(self, method, path, *, body, headers):
        self.calls.append((method, path, headers))

    def getresponse(self):
        return self

    def read(self, limit):
        return b'{"access_token":"synthetic-token"}'

    def close(self):
        pass


def test_fixed_host_and_redirect_rejected():
    Connection.calls = []
    Connection.status = 200
    client = GoogleOAuthHTTP(Connection)
    assert client.post(TOKEN_ENDPOINT, {"code": "synthetic-code"})["access_token"]
    assert Connection.calls[0] == ("oauth2.googleapis.com", 8)
    assert Connection.calls[1][1] == "/token"
    Connection.status = 302
    with pytest.raises(OAuthFailure) as raised:
        client.post(TOKEN_ENDPOINT, {"code": "synthetic-code"})
    assert "synthetic-code" not in str(raised.value)
    with pytest.raises(OAuthFailure):
        client.post("https://evil.test/token", {})
