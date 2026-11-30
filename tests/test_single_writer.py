"""Credential runtime lock is exclusive across processes."""

import subprocess
import sys

from youtube_intelligence_mcp.credentials.single_writer import SingleWriter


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
