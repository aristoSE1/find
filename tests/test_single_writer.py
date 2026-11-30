"""Credential runtime lock is exclusive across processes."""

import subprocess
import sys

from youtube_intelligence_mcp.credentials.single_writer import SingleWriter, user_runtime_lock_path


def test_lock_excludes_another_process_and_releases(tmp_path):
    path = tmp_path / "runtime.lock"
    code = (
        "from pathlib import Path; "
        "from youtube_intelligence_mcp.credentials.single_writer import SingleWriter; "
        "SingleWriter(Path(__import__('sys').argv[1]))"
    )
    with SingleWriter(path):
        blocked = subprocess.run([sys.executable, "-c", code, str(path)], capture_output=True)
        assert blocked.returncode != 0
    allowed = subprocess.run([sys.executable, "-c", code, str(path)], capture_output=True)
    assert allowed.returncode == 0


def test_lock_path_is_fixed_under_user_runtime_directory(tmp_path, monkeypatch):
    import os

    variable = "LOCALAPPDATA" if sys.platform == "win32" else "XDG_RUNTIME_DIR"
    monkeypatch.setenv(variable, os.fspath(tmp_path))
    first = user_runtime_lock_path()
    assert first == user_runtime_lock_path()
    assert first.parent.parent == tmp_path
    assert first.name == "oauth-runtime.lock"
