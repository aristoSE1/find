import importlib.metadata
import importlib.util
import shutil
import subprocess
import tomllib
from pathlib import Path

import anyio
import mcp
import trio

from youtube_intelligence_mcp import __version__

ROOT = Path(__file__).parents[1]


def test_package_has_stage_one_version() -> None:
    assert __version__ == "0.1.0"


def test_runtime_metadata_declares_async_backend_dependencies() -> None:
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    assert metadata["project"]["dependencies"] == ["mcp>=2,<3", "anyio[trio]>=4.9,<5"]
    assert "trio" not in metadata["project"]["dependencies"]


def test_environment_policy_and_dev_group_are_explicit() -> None:
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    assert metadata["project"]["requires-python"] == ">=3.11,<3.14"
    assert metadata["dependency-groups"]["dev"] == [
        "build>=1.2,<2",
        "pytest>=8.3,<9",
        "ruff>=0.9,<1",
        "setuptools>=75",
        "wheel",
    ]
    assert "optional-dependencies" not in metadata["project"]
    assert (ROOT / ".python-version").read_text(encoding="utf-8").strip() == "3.11"


def test_runtime_imports_and_trio_backend_are_available() -> None:
    assert mcp.Client
    assert trio.run
    assert importlib.metadata.version("mcp")
    assert importlib.metadata.version("trio")
    assert anyio.run(anyio.sleep, 0, backend="trio") is None


def test_lockfile_is_present_and_has_no_drift() -> None:
    lockfile = ROOT / "uv.lock"
    assert lockfile.is_file()
    uv = shutil.which("uv")
    assert uv is not None
    version = subprocess.run(
        [uv, "--version"],
        check=False,
        capture_output=True,
        text=True,
        timeout=10,
    )
    assert version.returncode == 0
    assert version.stdout.strip().startswith("uv 0.13.4 ")
    result = subprocess.run(
        [uv, "lock", "--check", "--python", "3.11"],
        cwd=ROOT,
        check=False,
        capture_output=True,
        text=True,
        timeout=30,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_dev_tools_are_installed_in_quality_environment() -> None:
    assert importlib.util.find_spec("build") is not None
    assert importlib.util.find_spec("pytest") is not None
    assert shutil.which("ruff") is not None

