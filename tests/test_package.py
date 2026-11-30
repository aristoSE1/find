import ast
import importlib.metadata
import importlib.util
import re
import shutil
import subprocess
import sys
import tomllib
from pathlib import Path

import anyio
import mcp
import trio

from youtube_intelligence_mcp import __version__

ROOT = Path(__file__).parents[1]
LOCAL_IMPORT_ROOTS = {"youtube_intelligence_mcp"}


def _import_roots(paths: list[Path]) -> set[str]:
    roots: set[str] = set()
    for path in paths:
        tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
        for node in ast.walk(tree):
            if isinstance(node, ast.Import):
                roots.update(alias.name.split(".", 1)[0] for alias in node.names)
            elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
                roots.add(node.module.split(".", 1)[0])
    return roots


def _dependency_specs(values: list[str]) -> dict[str, set[str]]:
    specs: dict[str, set[str]] = {}
    for value in values:
        match = re.match(r"(?P<name>[A-Za-z0-9_.-]+)(?:\[(?P<extras>[^]]+)\])?", value)
        assert match is not None, value
        name = match.group("name").lower().replace("-", "_")
        extras = set((match.group("extras") or "").split(",")) - {""}
        specs[name] = extras
    return specs


def test_package_has_stage_one_version() -> None:
    assert __version__ == "0.1.0"


def test_runtime_metadata_declares_server_dependencies() -> None:
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))

    assert set(_dependency_specs(metadata["project"]["dependencies"])) == {
        "mcp",
        "anyio",
        "pydantic",
        "pyjwt",
        "keyring",
        "pywin32",
    }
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


def test_ci_isolation_check_handles_posix_venv_symlink_executables() -> None:
    workflow = (ROOT / ".github" / "workflows" / "ci.yml").read_text(encoding="utf-8")

    assert "fail-fast: false" in workflow
    assert "venv = (Path.cwd() / '.venv').absolute()" in workflow
    assert "Path(sys.prefix).absolute().is_relative_to(venv)" in workflow
    assert "Path(sys.executable).absolute().is_relative_to(venv)" in workflow
    assert "Path(sys.executable).resolve().is_relative_to(venv)" not in workflow
    assert "Path(sys.prefix).resolve() == venv" not in workflow


def test_runtime_import_map_matches_declared_dependencies() -> None:
    metadata = tomllib.loads((ROOT / "pyproject.toml").read_text(encoding="utf-8"))
    runtime_specs = _dependency_specs(metadata["project"]["dependencies"])
    dev_specs = _dependency_specs(metadata["dependency-groups"]["dev"])
    stdlib = set(sys.stdlib_module_names) | {"__future__"}
    runtime_paths = list((ROOT / "src").rglob("*.py")) + [
        ROOT / "scripts" / "mcp_harness.py",
        ROOT / "scripts" / "quality.py",
        ROOT / "scripts" / "validate_repository.py",
    ]
    runtime_imports = _import_roots(runtime_paths) - stdlib - LOCAL_IMPORT_ROOTS
    if "jwt" in runtime_imports:
        runtime_imports.remove("jwt")
        runtime_imports.add("pyjwt")

    assert runtime_imports <= set(runtime_specs)
    assert "trio" in runtime_specs["anyio"]

    test_imports = _import_roots(list((ROOT / "tests").glob("*.py"))) - stdlib - LOCAL_IMPORT_ROOTS
    undeclared_test_imports = {
        name
        for name in test_imports
        if name not in runtime_specs
        and name not in dev_specs
        and not (name == "jwt" and "pyjwt" in runtime_specs)
        and not (name == "cryptography" and "crypto" in runtime_specs.get("pyjwt", set()))
        and not (name == "trio" and "trio" in runtime_specs["anyio"])
    }
    assert not undeclared_test_imports
