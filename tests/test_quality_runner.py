import importlib.util
import sys
import time
from pathlib import Path

ROOT = Path(__file__).parents[1]
QUALITY_PATH = ROOT / "scripts" / "quality.py"
SPEC = importlib.util.spec_from_file_location("quality_runner", QUALITY_PATH)
assert SPEC is not None and SPEC.loader is not None
quality = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(quality)


def test_quality_runner_terminates_a_descendant_after_timeout(capsys, tmp_path) -> None:
    marker = tmp_path / "descendant-alive.txt"
    child_code = (
        "import pathlib, sys, time; time.sleep(3); "
        "pathlib.Path(sys.argv[1]).write_text('alive', encoding='utf-8')"
    )
    parent_code = (
        "import subprocess, sys, time; "
        "subprocess.Popen([sys.executable, '-c', sys.argv[2], sys.argv[1]]); "
        "time.sleep(30)"
    )

    assert not quality.run_step(
        "descendant-timeout regression",
        (sys.executable, "-c", parent_code, str(marker), child_code),
        1,
    )
    time.sleep(4)
    assert not marker.exists()
    assert "TIMEOUT descendant-timeout regression" in capsys.readouterr().out
