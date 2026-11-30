"""Check the percentile convention used in reference measurements."""

import importlib.util
from pathlib import Path

import pytest

_spec = importlib.util.spec_from_file_location(
    "offline_benchmark", Path(__file__).resolve().parents[1] / "scripts" / "benchmark.py"
)
assert _spec is not None and _spec.loader is not None
_module = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_module)
p95 = _module.p95


def test_nearest_rank_p95_and_empty_samples():
    assert p95(list(range(1, 26))) == 24
    with pytest.raises(ValueError):
        p95([])
