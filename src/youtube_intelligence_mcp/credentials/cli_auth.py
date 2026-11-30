"""Dormant composition for local desktop authorization pending human review."""

from datetime import UTC, datetime

from .active_store import ActiveCredentialStore
from .desktop import DesktopOAuth
from .google_http import GoogleOAuthHTTP
from .google_identity import GoogleIdentityVerifier, GoogleJWKS
from .runtime import CredentialRuntime
from .sessions import SessionRegistry
from .youtube_http import FixedHostYouTubeTransport


def create_runtime(client_id, client_secret, provider_factory, router_factory):
    """Create one locked runtime; no consent, network or vault write occurs here."""
    if (
        not isinstance(client_id, str)
        or not client_id
        or not isinstance(client_secret, str)
        or not client_secret
    ):
        raise ValueError("Desktop OAuth client configuration is required.")
    verifier = GoogleIdentityVerifier(client_id, GoogleJWKS())
    adapter = DesktopOAuth(
        client_id,
        ActiveCredentialStore(),
        GoogleOAuthHTTP(),
        lambda: datetime.now(UTC),
        SessionRegistry(verifier),
        client_secret=client_secret,
    )
    return CredentialRuntime(adapter, FixedHostYouTubeTransport(), provider_factory, router_factory)


def main():
    """The CLI stays disabled until its security review is complete."""
    raise SystemExit("Desktop OAuth is disabled pending security review.")
