"""Fixed-host OAuth HTTPS transport; responses and failures remain private."""

import json
from contextlib import suppress
from http.client import HTTPSConnection
from urllib.parse import urlencode

from .desktop import (
    REVOKE_ENDPOINT,
    TOKEN_ENDPOINT,
    OAuthFailure,
    OAuthInvalidGrant,
    OAuthTransientFailure,
)


class GoogleOAuthHTTP:
    """Official endpoints only; no redirects, bounded body and timeout."""

    def __init__(self, connection=HTTPSConnection) -> None:
        self._connection = connection

    def _post(self, path, data):
        conn = None
        try:
            conn = self._connection("oauth2.googleapis.com", timeout=8)
            body = urlencode(data).encode("ascii")
            conn.request(
                "POST",
                path,
                body=body,
                headers={"Content-Type": "application/x-www-form-urlencoded"},
            )
            response = conn.getresponse()
            payload = response.read(65537)
            if len(payload) > 65536:
                raise ValueError
            return response.status, payload
        except Exception:
            raise OAuthTransientFailure("Google authorization request failed.") from None
        finally:
            if conn is not None:
                with suppress(Exception):
                    conn.close()

    def post(self, endpoint, data):
        if endpoint != TOKEN_ENDPOINT:
            raise OAuthFailure("Authorization endpoint is not permitted.")
        status, raw = self._post("/token", data)
        if status == 429 or status >= 500:
            raise OAuthTransientFailure("Google authorization request failed.")
        try:
            result = json.loads(raw)
            if (
                status == 400
                and isinstance(result, dict)
                and result.get("error") == "invalid_grant"
            ):
                raise OAuthInvalidGrant("Authorization needs to be renewed.")
            if status != 200 or not isinstance(result, dict):
                raise ValueError
            return result
        except OAuthInvalidGrant:
            raise
        except Exception:
            raise OAuthFailure("Google authorization request failed.") from None

    def revoke(self, endpoint, token):
        if endpoint != REVOKE_ENDPOINT:
            return False
        try:
            status, _ = self._post("/revoke", {"token": token})
            return status == 200
        except OAuthFailure:
            return False
