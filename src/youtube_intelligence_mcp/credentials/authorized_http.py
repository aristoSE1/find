"""Owner-bound, fail-closed request boundary for the YouTube Data API."""

from collections.abc import Callable, Mapping
from typing import Protocol

from .contracts import AmbiguousWriteFailure, AuthorizedFailureKind, AuthorizedRequestFailure

_ROUTES = {
    ("GET", "/youtube/v3/videos"),
    ("GET", "/youtube/v3/subscriptions"),
    ("GET", "/youtube/v3/playlists"),
    ("GET", "/youtube/v3/playlistItems"),
    ("POST", "/youtube/v3/playlists"),
    ("POST", "/youtube/v3/playlistItems"),
}


class Transport(Protocol):
    """Fixed-host transport which must not follow redirects."""

    def send(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, str] | None,
        body: Mapping[str, object] | None,
        bearer: str,
    ) -> tuple[int, Mapping[str, object]]: ...


class BoundYouTubeRequest:
    """Obtain a current owner-bound token for each fixed-host request."""

    def __init__(self, token_for_session: Callable[[], str], transport: Transport) -> None:
        self._token_for_session = token_for_session
        self._transport = transport

    def request(
        self,
        method: str,
        path: str,
        *,
        params: Mapping[str, str] | None = None,
        body: Mapping[str, object] | None = None,
    ) -> Mapping[str, object]:
        if (method, path) not in _ROUTES:
            raise AuthorizedRequestFailure(AuthorizedFailureKind.PERMISSION_DENIED)
        if params is not None and any(
            not isinstance(k, str) or not isinstance(v, str) for k, v in params.items()
        ):
            raise AuthorizedRequestFailure(AuthorizedFailureKind.PERMISSION_DENIED)
        try:
            token = self._token_for_session()
            if not isinstance(token, str) or not token:
                raise ValueError
        except AuthorizedRequestFailure:
            raise
        except Exception:
            raise AuthorizedRequestFailure(AuthorizedFailureKind.AUTH_REQUIRED) from None
        try:
            status, result = self._transport.send(
                method, path, params=params, body=body, bearer=token
            )
        except AuthorizedRequestFailure:
            raise
        except Exception:
            if method == "POST":
                raise AmbiguousWriteFailure() from None
            raise AuthorizedRequestFailure(AuthorizedFailureKind.TRANSIENT) from None
        if (
            not isinstance(status, int)
            or not 200 <= status < 300
            or not isinstance(result, Mapping)
        ):
            if method == "POST" and (not isinstance(status, int) or status >= 500):
                raise AmbiguousWriteFailure()
            reasons = set()
            if isinstance(result, Mapping):
                error = result.get("error")
                if isinstance(error, Mapping) and isinstance(error.get("errors"), list):
                    reasons = {
                        item.get("reason")
                        for item in error["errors"]
                        if isinstance(item, Mapping) and isinstance(item.get("reason"), str)
                    }
            if reasons & {"quotaExceeded", "dailyLimitExceeded"}:
                raise AuthorizedRequestFailure(AuthorizedFailureKind.QUOTA_EXCEEDED)
            if status == 429 or reasons & {"rateLimitExceeded", "userRateLimitExceeded"}:
                raise AuthorizedRequestFailure(AuthorizedFailureKind.RATE_LIMITED)
            missing_own_channel = (
                status == 404
                and "channelNotFound" in reasons
                and method == "GET"
                and path == "/youtube/v3/playlists"
                and params is not None
                and params.get("mine") == "true"
                and not {"channelId", "id"}.intersection(params)
            )
            if "youtubeSignupRequired" in reasons or missing_own_channel:
                raise AuthorizedRequestFailure(AuthorizedFailureKind.YOUTUBE_SIGNUP_REQUIRED)
            kind = (
                AuthorizedFailureKind.AUTH_REQUIRED
                if status == 401
                else AuthorizedFailureKind.PERMISSION_DENIED
                if isinstance(status, int) and 400 <= status < 500
                else AuthorizedFailureKind.TRANSIENT
            )
            raise AuthorizedRequestFailure(kind)
        return result
