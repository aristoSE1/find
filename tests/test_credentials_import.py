"""Credential contracts can be imported independently of application imports."""

import subprocess
import sys


def test_credentials_imports_first_in_fresh_process() -> None:
    subprocess.run(
        [sys.executable, "-c", "import youtube_intelligence_mcp.credentials"],
        check=True,
        timeout=10,
    )
