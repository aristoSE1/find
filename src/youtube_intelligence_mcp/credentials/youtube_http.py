"""Fixed-host, non-retrying transport for authorized YouTube Data API calls."""

from __future__ import annotations

import http.client
import json
import re
from collections.abc import Callable, Mapping
from contextlib import suppress
from typing import Any
from urllib.parse import urlencode

from .contracts import AmbiguousWriteFailure, AuthorizedFailureKind, AuthorizedRequestFailure

_HOST = "www.googleapis.com"
_READ_PATHS = frozenset(
    f"/youtube/v3/{name}"
    for name in (
        "videos",
        "subscriptions",
        "playlists",
        "playlistItems",
    )
)
_WRITE_PATHS = frozenset({"/youtube/v3/playlists", "/youtube/v3/playlistItems"})
_BEARER = re.compile(r"[A-Za-z0-9._~+/-]+=*\Z")
_MAX_BODY = 1_048_576
_TIMEOUT = 15.0


class FixedHostYouTubeTransport:
    """One HTTPS request to a fixed official host; credentials stay in headers."""

    def __init__(
        self,
        connection_factory: Callable[..., Any] = http.client.HTTPSConnection,
        *,
        timeout: float = _TIMEOUT,
        max_body_bytes: int = _MAX_BODY,
    ) -> None:
        if (
            isinstance(timeout, bool)
            or not isinstance(timeout, (int, float))
            or not 0 < timeout <= 60
        ):
            raise ValueError("invalid timeout")
        if (
            isinstance(max_body_bytes, bool)
            or not isinstance(max_body_bytes, int)
            or not 1 <= max_body_bytes <= _MAX_BODY
        ):
            raise ValueError("invalid body limit")
        self._factory = connection_factory
        self._timeout = timeout
        self._max_body_bytes = max_body_bytes

    def send(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, str] | None = None,
        body: Mapping[str, object] | None = None,
        bearer: str,
    ) -> tuple[int, Mapping[str, object]]:
        allowed = _READ_PATHS if method == "GET" else _WRITE_PATHS if method == "POST" else ()
        if path not in allowed:
            raise ValueError("unsupported YouTube operation")
        if not isinstance(bearer, str) or len(bearer) > 8192 or not _BEARER.fullmatch(bearer):
            raise ValueError("invalid authorization")
        if params is not None and (
            not isinstance(params, Mapping)
            or any(
                not isinstance(k, str)
                or not isinstance(v, str)
                or k.casefold() in {"access_token", "authorization", "token", "key"}
                or bearer in v
                for k, v in params.items()
            )
        ):
            raise ValueError("invalid query parameters")
        if method == "GET" and body is not None:
            raise ValueError("GET body is not supported")
        if body is not None and not isinstance(body, Mapping):
            raise ValueError("invalid request body")
        try:
            payload = (
                json.dumps(body, ensure_ascii=True, allow_nan=False).encode("utf-8")
                if body is not None
                else None
            )
            query = urlencode(params or {})
        except (TypeError, ValueError, UnicodeError):
            raise ValueError("invalid request data") from None
        if (payload is not None and len(payload) > self._max_body_bytes) or len(
            query
        ) > self._max_body_bytes:
            raise ValueError("request too large")
        target = path + ("?" + query if query else "")
        headers = {"Authorization": "Bearer " + bearer, "Accept": "application/json"}
        if payload is not None:
            headers["Content-Type"] = "application/json"
        connection = None
        dispatched = False
        try:
            connection = self._factory(_HOST, timeout=self._timeout)
            dispatched = True
            connection.request(method, target, body=payload, headers=headers)
            response = connection.getresponse()
            status = response.status
            if not isinstance(status, int) or isinstance(status, bool) or not 100 <= status <= 599:
                raise ValueError("invalid status")
            if 300 <= status < 400:
                raise ValueError("redirect refused")
            raw = response.read(self._max_body_bytes + 1)
            if not isinstance(raw, bytes) or len(raw) > self._max_body_bytes:
                raise ValueError("invalid response size")
            decoded = json.loads(raw.decode("utf-8"))
            if not isinstance(decoded, dict):
                raise ValueError("invalid response shape")
            return status, decoded
        except Exception:
            if method == "POST" and dispatched:
                raise AmbiguousWriteFailure() from None
            raise AuthorizedRequestFailure(AuthorizedFailureKind.TRANSIENT) from None
        finally:
            if connection is not None:
                with suppress(Exception):
                    connection.close()
