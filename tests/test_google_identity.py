"""Offline signature and claim checks with synthetic keys."""

import base64
import hashlib
import json
from datetime import UTC, datetime, timedelta

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa

from youtube_intelligence_mcp.credentials.google_identity import GoogleIdentityVerifier, GoogleJWKS


def test_signed_identity_and_invalid_claims():
    key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    public = json.loads(jwt.algorithms.RSAAlgorithm.to_jwk(key.public_key()))
    public["kid"] = "synthetic-key"
    verifier = GoogleIdentityVerifier("synthetic-client", lambda force: {"keys": [public]})
    now = datetime.now(UTC)
    claims = {
        "iss": "https://accounts.google.com",
        "aud": "synthetic-client",
        "sub": "synthetic-subject",
        "iat": now,
        "exp": now + timedelta(minutes=5),
        "nonce": "synthetic-nonce",
        "at_hash": base64.urlsafe_b64encode(hashlib.sha256(b"synthetic-access").digest()[:16])
        .rstrip(b"=")
        .decode(),
    }

    def signed(values):
        return jwt.encode(values, key, algorithm="RS256", headers={"kid": "synthetic-key"})

    assert (
        verifier.verified_subject(signed(claims), "synthetic-nonce", "synthetic-access")
        == "synthetic-subject"
    )
    for field, invalid in [
        ("iss", "https://evil.test"),
        ("aud", "wrong"),
        ("sub", ""),
        ("exp", now - timedelta(seconds=1)),
        ("nonce", "wrong"),
    ]:
        with pytest.raises(ValueError, match="Identity verification failed"):
            verifier.verified_subject(
                signed({**claims, field: invalid}), "synthetic-nonce", "synthetic-access"
            )
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    forged = jwt.encode(claims, other, algorithm="RS256", headers={"kid": "synthetic-key"})
    with pytest.raises(ValueError):
        verifier.verified_subject(forged, "synthetic-nonce", "synthetic-access")


def test_jwks_fixed_endpoint_cache_and_refresh():
    calls = []

    class Connection:
        status = 200

        def __init__(self, host, timeout):
            calls.append((host, timeout))

        def request(self, method, path):
            calls.append((method, path))

        def getresponse(self):
            return self

        def read(self, limit):
            return b'{"keys": []}'

        def getheader(self, name, default):
            return "max-age=120"

        def close(self):
            pass

    loader = GoogleJWKS(Connection, lambda: 10)
    loader()
    loader()
    assert calls == [("www.googleapis.com", 5), ("GET", "/oauth2/v3/certs")]
    loader(True)
    assert len(calls) == 4
