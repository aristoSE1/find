"""Credential runtime lock is exclusive across processes."""

import os
import stat
import subprocess
import sys
from pathlib import Path
from types import SimpleNamespace

import pytest

from youtube_intelligence_mcp.credentials import single_writer
from youtube_intelligence_mcp.credentials.single_writer import (
    RuntimeBusy,
    SingleWriter,
    user_runtime_lock_path,
)


def test_lock_excludes_another_process_and_releases(tmp_path):
    path = tmp_path / "runtime.lock"
    code = (
        "from pathlib import Path; "
        "from youtube_intelligence_mcp.credentials.single_writer import SingleWriter; "
        "SingleWriter(Path(__import__('sys').argv[1]))"
    )
    with SingleWriter(path):
        blocked = subprocess.run(
            [sys.executable, "-c", code, str(path)], capture_output=True, timeout=10
        )
        assert blocked.returncode != 0
    allowed = subprocess.run(
        [sys.executable, "-c", code, str(path)], capture_output=True, timeout=10
    )
    assert allowed.returncode == 0


def test_lock_path_is_fixed_under_user_runtime_directory(tmp_path, monkeypatch):
    monkeypatch.setattr(single_writer, "_native_user_base", lambda: tmp_path)
    monkeypatch.setenv("LOCALAPPDATA", os.fspath(tmp_path / "other"))
    monkeypatch.setenv("XDG_RUNTIME_DIR", os.fspath(tmp_path / "other"))
    monkeypatch.setenv("HOME", os.fspath(tmp_path / "other"))
    first = user_runtime_lock_path()
    assert first == user_runtime_lock_path()
    assert tmp_path in first.parents
    assert first.name == "oauth-runtime.lock"


def test_native_base_ignores_environment(monkeypatch):
    before = single_writer._native_user_base()
    monkeypatch.setenv("LOCALAPPDATA", "C:/not-the-real-account")
    monkeypatch.setenv("HOME", "/not-the-real-account")
    monkeypatch.setenv("XDG_RUNTIME_DIR", "/not-the-real-account")
    assert single_writer._native_user_base() == before
    assert before.is_absolute()


def test_different_environments_cannot_bypass_native_account_lock(tmp_path, monkeypatch):
    monkeypatch.setattr(single_writer, "_native_user_base", lambda: tmp_path)
    path = user_runtime_lock_path()
    code = (
        "import sys; from pathlib import Path; "
        "import youtube_intelligence_mcp.credentials.single_writer as m; "
        "m._native_user_base=lambda: Path(sys.argv[1]); "
        "m.SingleWriter(m.user_runtime_lock_path())"
    )
    env = dict(
        os.environ,
        LOCALAPPDATA=str(tmp_path / "other"),
        XDG_RUNTIME_DIR=str(tmp_path / "other"),
        HOME=str(tmp_path / "other"),
    )
    with SingleWriter(path):
        blocked = subprocess.run(
            [sys.executable, "-c", code, str(tmp_path)], env=env, capture_output=True, timeout=10
        )
        assert blocked.returncode != 0
    allowed = subprocess.run(
        [sys.executable, "-c", code, str(tmp_path)], env=env, capture_output=True, timeout=10
    )
    assert allowed.returncode == 0


@pytest.mark.parametrize("kind", ["symlink", "reparse"])
def test_linked_task_directory_is_rejected_without_privileged_link_creation(
    tmp_path, monkeypatch, kind
):
    monkeypatch.setattr(single_writer, "_native_user_base", lambda: tmp_path)
    original = Path.lstat

    def linked_info(path):
        info = original(path)
        if path.name in {"YouTubeVideoIntelligence", "youtube-video-intelligence"}:
            return SimpleNamespace(
                st_mode=stat.S_IFLNK if kind == "symlink" else info.st_mode,
                st_uid=getattr(info, "st_uid", 0),
                st_file_attributes=0x400 if kind == "reparse" else 0,
            )
        return info

    monkeypatch.setattr(Path, "lstat", linked_info)
    with pytest.raises(RuntimeBusy):
        user_runtime_lock_path()
