"""Explicit operator commands for consent, local clearing and grant revocation."""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys
import webbrowser
from pathlib import Path

from ..credentials import WorkflowCapability
from .oauth_setup import configured_runtime


def open_brave(url: str) -> bool:
    """Open the generated consent URL in Brave; never print it or use another browser."""
    candidates = [shutil.which("brave"), shutil.which("brave-browser")]
    if sys.platform == "win32":
        for root in (os.environ.get("PROGRAMFILES"), os.environ.get("LOCALAPPDATA")):
            if root:
                candidates.append(
                    str(Path(root) / "BraveSoftware/Brave-Browser/Application/brave.exe")
                )
    elif sys.platform == "darwin":
        candidates.append("/Applications/Brave Browser.app/Contents/MacOS/Brave Browser")
    for candidate in candidates:
        if candidate and Path(candidate).is_file():
            return bool(webbrowser.BackgroundBrowser(candidate).open(url))
    return False


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Local YouTube desktop authorization")
    parser.add_argument("action", choices=("authorize", "status", "clear", "revoke"))
    parser.add_argument("--client-file", type=Path, required=True)
    parser.add_argument("--capability", choices=("read", "write"), default="read")
    return parser


def main(argv=None, *, runtime_factory=None, browser_open=None) -> None:
    """Run only the explicitly selected action; never print credential material."""
    parser = _parser()
    args = parser.parse_args(argv)
    runtime = None
    try:
        runtime = (runtime_factory or configured_runtime)(args.client_file)
        if args.action == "authorize":
            capability = (
                WorkflowCapability.AUTHORIZED_LIBRARY_READ
                if args.capability == "read"
                else WorkflowCapability.PLAYLIST_WRITE
            )
            runtime.authorize(capability, browser_open or open_brave)
            state = "authorized"
        else:
            components = runtime.restore_context()
            if args.action == "status":
                state = "connected" if components is not None else "not_connected"
            elif components is None:
                state = "not_connected"
            elif args.action == "clear":
                components.credentials.clear_local_authorization(components.owner)
                state = "cleared_locally"
            else:
                if not components.credentials.revoke_remote_grant(components.owner):
                    raise RuntimeError
                state = "revoked"
        print(json.dumps({"state": state}, sort_keys=True))
    except KeyboardInterrupt:
        parser.exit(130, "Authorization cancelled. No callback details were recorded.\n")
    except Exception:
        parser.exit(
            1,
            "Authorization action failed. Stop other server/auth processes, check the local "
            "Desktop client file and OS credential store, then retry; authorize again if needed.\n",
        )
    finally:
        if runtime is not None:
            try:
                runtime.close()
            except Exception:
                parser.exit(1, "Authorization runtime could not close safely; restart it.\n")


if __name__ == "__main__":
    main()
