import tomllib
from pathlib import Path

from youtube_intelligence_mcp import __version__


def test_package_has_stage_one_version() -> None:
    assert __version__ == "0.1.0"


def test_runtime_metadata_declares_async_backend_dependencies() -> None:
    metadata = tomllib.loads(
        (Path(__file__).parents[1] / "pyproject.toml").read_text(encoding="utf-8")
    )

    assert metadata["project"]["dependencies"] == [
        "mcp>=2,<3",
        "anyio>=4.9,<5",
        "trio>=0.27,<1",
    ]

