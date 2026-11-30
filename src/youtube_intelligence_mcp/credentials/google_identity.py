"""Verify Google OpenID Connect identities against trusted injected JWKS."""

import base64
import hashlib
import hmac
import json
import re
import threading
import time
from collections.abc import Callable, Mapping
from http.client import HTTPSConnection
from typing import Any

import jwt


class GoogleJWKS:
    """Fetch only Google's public signing keys, with bounded in-memory caching."""

    def __init__(self, connection=HTTPSConnection, clock=time.monotonic) -> None:
        self._connection = connection
        self._clock = clock
        self._lock = threading.Lock()
        self._cached: Mapping[str, Any] | None = None
        self._expires = 0.0

    def __call__(self, force: bool = False) -> Mapping[str, Any]:
        with self._lock:
            if not force and self._cached is not None and self._clock() < self._expires:
                return self._cached
            conn = self._connection("www.googleapis.com", timeout=5)
            try:
                conn.request("GET", "/oauth2/v3/certs")
                response = conn.getresponse()
                if response.status != 200:
                    raise ValueError
                raw = response.read(65537)
                if len(raw) > 65536:
                    raise ValueError
                value = json.loads(raw)
                if not isinstance(value, dict) or not isinstance(value.get("keys"), list):
                    raise ValueError
                cache_control = response.getheader("Cache-Control", "")
                match = re.search(r"(?:^|,)\s*max-age=(\d+)", cache_control, re.I)
                ttl = min(int(match.group(1)), 3600) if match else 0
                self._cached, self._expires = value, self._clock() + ttl
                return value
            except Exception:
                self._cached, self._expires = None, 0
                raise ValueError("Signing keys unavailable.") from None
            finally:
                conn.close()


class GoogleIdentityVerifier:
    """Validate signature and claims before accepting a stable Google subject.

    The key loader must retrieve only Google's official JWKS over authenticated HTTPS.
    It receives no token, and must fail closed when keys cannot be obtained.
    """

    def __init__(self, client_id: str, load_jwks: Callable[[bool], Mapping[str, Any]]) -> None:
        self._client_id = client_id
        self._load_jwks = load_jwks

    def verified_subject(self, identity_token: str, nonce: str, access_token: str) -> str:
        try:
            if not identity_token or not nonce or not access_token:
                raise ValueError
            header = jwt.get_unverified_header(identity_token)
            if header.get("alg") != "RS256" or not isinstance(header.get("kid"), str):
                raise ValueError
            keys = self._load_jwks(False).get("keys")
            if not isinstance(keys, list):
                raise ValueError
            matches = [k for k in keys if isinstance(k, dict) and k.get("kid") == header["kid"]]
            if not matches:
                keys = self._load_jwks(True).get("keys")
                if not isinstance(keys, list):
                    raise ValueError
                matches = [k for k in keys if isinstance(k, dict) and k.get("kid") == header["kid"]]
            if len(matches) != 1:
                raise ValueError
            key = jwt.PyJWK.from_dict(matches[0], algorithm="RS256").key
            claims = jwt.decode(
                identity_token,
                key,
                algorithms=["RS256"],
                audience=self._client_id,
                issuer=["https://accounts.google.com", "accounts.google.com"],
                options={"require": ["iss", "aud", "sub", "exp", "iat", "nonce"]},
            )
            if claims.get("nonce") != nonce or not isinstance(claims.get("sub"), str):
                raise ValueError
            digest = hashlib.sha256(access_token.encode("ascii")).digest()[:16]
            at_hash = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
            if not isinstance(claims.get("at_hash"), str) or not hmac.compare_digest(
                claims["at_hash"].encode(), at_hash.encode()
            ):
                raise ValueError
            if not claims["sub"] or len(claims["sub"]) > 255:
                raise ValueError
            if isinstance(claims["aud"], list) and claims.get("azp") != self._client_id:
                raise ValueError
            return claims["sub"]
        except Exception:
            raise ValueError("Identity verification failed.") from None
