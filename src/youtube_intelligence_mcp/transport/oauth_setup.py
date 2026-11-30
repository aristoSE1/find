"""Local desktop-client configuration and trusted runtime composition."""

from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

from ..domain.errors import DomainError, ErrorCode
from ..providers.authorized_youtube import AuthorizedYouTubeProvider, ReadProviderRouter
from .server import AuthorizedReadContext


class OAuthConfigurationError(ValueError):
    """A fixed configuration error that cannot echo file contents or credentials."""

    def __init__(self) -> None:
        super().__init__("Use a valid local Google Desktop app client JSON file.")


def load_client_configuration(path: Path) -> tuple[str, str]:
    """Read bounded installed-client JSON; endpoint URLs are never taken from it."""
    try:
        with path.open("rb") as stream:
            raw = stream.read(65_537)
        if len(raw) > 65_536:
            raise ValueError
        value = json.loads(raw)
        if not isinstance(value, dict) or "web" in value:
            raise ValueError
        installed = value["installed"]
        if not isinstance(installed, dict):
            raise ValueError
        client_id, secret = installed["client_id"], installed["client_secret"]
        if (
            not isinstance(client_id, str)
            or not re.fullmatch(r"[A-Za-z0-9._-]{1,255}\.apps\.googleusercontent\.com", client_id)
            or not isinstance(secret, str)
            or not 1 <= len(secret) <= 8192
            or any(ord(character) < 32 or ord(character) == 127 for character in secret)
        ):
            raise ValueError
        return client_id, secret
    except Exception:
        raise OAuthConfigurationError() from None


def configured_runtime(path: Path, public_provider: Any = None):
    """Construct the fixed-endpoint, OS-vault runtime without signing in or HTTP."""
    from ..credentials.cli_auth import create_runtime

    client_id, secret = load_client_configuration(path)
    return create_runtime(
        client_id,
        secret,
        AuthorizedYouTubeProvider,
        (lambda writer: ReadProviderRouter(writer, public_provider))
        if public_provider is not None
        else (lambda writer: writer),
    )


def restore_authorized_context(runtime: Any) -> AuthorizedReadContext:
    """Adapt the credential boundary's local-only components to the MCP contract."""
    components = runtime.restore_context()
    if components is None:
        raise DomainError(
            ErrorCode.AUTHORIZATION_REQUIRED,
            "Google authorization is required.",
            "Stop the server, run youtube-intelligence-auth authorize with your client file, "
            "then restart the server and create a new proposal.",
        )
    return AuthorizedReadContext(
        components.credentials, components.owner, components.provider, components.write_provider
    )
