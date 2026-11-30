"""Production OAuth composition stays explicit, redacted and offline in tests."""

import json
from types import SimpleNamespace

import anyio
import pytest
from mcp import Client

from youtube_intelligence_mcp.credentials import (
    AuthorizationState,
    CredentialAuthorization,
    FakeCredentialStore,
    OAuthScope,
    WorkflowCapability,
)
from youtube_intelligence_mcp.domain.owner import AuthenticatedOwnerContext
from youtube_intelligence_mcp.providers import (
    FakeYouTubeProvider,
    ProviderOperation,
    ProviderResponse,
)
from youtube_intelligence_mcp.transport import oauth_cli, stdio
from youtube_intelligence_mcp.transport.client_results import response_payload
from youtube_intelligence_mcp.transport.oauth_setup import (
    OAuthConfigurationError,
    load_client_configuration,
)
from youtube_intelligence_mcp.transport.server import build_server


def client_file(tmp_path, value=None):
    path = tmp_path / "desktop.json"
    path.write_text(
        json.dumps(
            value
            or {
                "installed": {
                    "client_id": "synthetic.apps.googleusercontent.com",
                    "client_secret": "synthetic-value",
                    "token_uri": "https://untrusted.example/ignored",
                }
            }
        ),
        encoding="utf-8",
    )
    return path


def test_installed_configuration_is_bounded_and_never_uses_supplied_endpoints(tmp_path):
    assert load_client_configuration(client_file(tmp_path)) == (
        "synthetic.apps.googleusercontent.com",
        "synthetic-value",
    )
    for value in ({"web": {}}, {"installed": {"client_secret": "must-not-echo"}}):
        with pytest.raises(OAuthConfigurationError) as raised:
            load_client_configuration(client_file(tmp_path, value))
        assert "must-not-echo" not in str(raised.value)
    path = tmp_path / "large.json"
    path.write_bytes(b"x" * 65_537)
    with pytest.raises(OAuthConfigurationError):
        load_client_configuration(path)


class Runtime:
    def __init__(self, components=None):
        self.components = components
        self.actions = []
        self.closed = False

    def restore_context(self):
        self.actions.append("restore")
        return self.components

    def authorize(self, capability, open_browser):
        self.actions.append(capability)
        assert open_browser("https://accounts.google.com/o/oauth2/v2/auth")

    def close(self):
        self.closed = True


def test_operator_authorization_is_explicit_and_status_never_starts_consent(tmp_path, capsys):
    path = client_file(tmp_path)
    runtime = Runtime()
    oauth_cli.main(["status", "--client-file", str(path)], runtime_factory=lambda _: runtime)
    assert runtime.actions == ["restore"] and runtime.closed
    assert json.loads(capsys.readouterr().out) == {"state": "not_connected"}
    runtime = Runtime()
    oauth_cli.main(
        ["authorize", "--client-file", str(path), "--capability", "write"],
        runtime_factory=lambda _: runtime,
        browser_open=lambda _: True,
    )
    assert runtime.actions == [WorkflowCapability.PLAYLIST_WRITE] and runtime.closed
    assert json.loads(capsys.readouterr().out) == {"state": "authorized"}


def test_operator_failures_do_not_echo_runtime_details(tmp_path, capsys):
    def fail(_):
        raise RuntimeError("synthetic-private-detail")

    with pytest.raises(SystemExit) as raised:
        oauth_cli.main(
            ["status", "--client-file", str(client_file(tmp_path))], runtime_factory=fail
        )
    assert raised.value.code == 1
    output = capsys.readouterr()
    assert "synthetic-private-detail" not in output.err + output.out


def test_management_scope_covers_reads_without_allowing_readonly_writes():
    full = CredentialAuthorization(AuthorizationState.ACTIVE, frozenset({OAuthScope.YOUTUBE}))
    read = CredentialAuthorization(
        AuthorizationState.ACTIVE, frozenset({OAuthScope.YOUTUBE_READONLY})
    )
    assert full.supports(frozenset({OAuthScope.YOUTUBE_READONLY}))
    assert not read.supports(frozenset({OAuthScope.YOUTUBE}))


def test_stdio_adapts_runtime_to_mcp_without_fake_authorization(tmp_path, monkeypatch):
    owner = AuthenticatedOwnerContext("synthetic-current-owner")
    credentials = FakeCredentialStore(
        {
            owner.value: CredentialAuthorization(
                AuthorizationState.ACTIVE, frozenset({OAuthScope.YOUTUBE_READONLY})
            )
        }
    )

    def respond(request):
        if request.operation is ProviderOperation.AUTHORIZED_LIBRARY:
            return ProviderResponse(
                (
                    {
                        "video_id": "bbbbbbbbbbb",
                        "title": "systems",
                        "source": "liked_videos",
                    },
                )
            )
        if request.operation is ProviderOperation.AUTHORIZED_VIDEO_METADATA:
            return ProviderResponse(({"video_id": "bbbbbbbbbbb", "title": "systems"},))
        return ProviderResponse(({"video_id": "aaaaaaaaaaa", "title": "systems"},))

    provider = FakeYouTubeProvider(default_response=respond)
    runtime = Runtime(
        SimpleNamespace(
            credentials=credentials,
            owner=owner,
            provider=provider,
            write_provider=None,
        )
    )
    monkeypatch.setattr(stdio, "configured_runtime", lambda *_: runtime)
    args = stdio._parser().parse_args(
        [
            "--live-channels",
            "--oauth-client-file",
            str(client_file(tmp_path)),
            "--database-path",
            str(tmp_path / "state.sqlite3"),
            "--read-budget",
            "1000",
            "--daily-read-budget",
            "1000",
        ]
    )
    deps = stdio._dependencies(args, api_key="synthetic-key")
    assert runtime.actions == [] and provider.calls == []

    async def scenario():
        with anyio.fail_after(10):
            async with Client(build_server(deps), raise_exceptions=False) as client:
                result = await client.call_tool("recommend_videos", {"topic": "systems"})
                assert not result.is_error, response_payload(result)
                assert response_payload(result)["data"]["items"][0]["video_id"] == "aaaaaaaaaaa"
                runtime.components = None
                result = await client.call_tool("recommend_videos", {"topic": "systems"})
                assert response_payload(result)["error"]["code"] == "authorization_required"

    try:
        anyio.run(scenario, backend="trio")
        assert len(provider.calls) == 4
    finally:
        deps.close_authorization()
        deps.store.close()
    assert runtime.closed


def test_oauth_configuration_cannot_enable_real_accounts_with_fake_public_mode(tmp_path):
    args = stdio._parser().parse_args(["--oauth-client-file", str(client_file(tmp_path))])
    with pytest.raises(ValueError, match="requires --live-channels"):
        stdio._dependencies(args, api_key=None)
