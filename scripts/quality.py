"""Run the locked offline quality gates with bounded diagnostics."""

from __future__ import annotations

import contextlib
import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = (
    ("repository validation", (sys.executable, "scripts/validate_repository.py"), 60),
    ("ruff", (sys.executable, "-m", "ruff", "check", "."), 60),
    ("pytest", (sys.executable, "-m", "pytest"), 120),
    ("build", (sys.executable, "-m", "build", "--no-isolation"), 120),
    ("stdio harness", (sys.executable, "scripts/mcp_harness.py"), 30),
)


def stop_process_tree(process: subprocess.Popen[str]) -> None:
    """Stop a timed-out child and its descendants where supported."""

    if os.name == "nt":
        subprocess.run(
            ["taskkill", "/PID", str(process.pid), "/T", "/F"],
            check=False,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )
    else:
        with contextlib.suppress(ProcessLookupError):
            os.killpg(process.pid, signal.SIGKILL)


def run_step(name: str, command: tuple[str, ...], timeout: int) -> bool:
    started = time.monotonic()
    print(f"[quality] START {name} (timeout={timeout}s)", flush=True)
    process = subprocess.Popen(
        list(command),
        cwd=ROOT,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        start_new_session=os.name != "nt",
    )
    try:
        output, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        stop_process_tree(process)
        try:
            output, _ = process.communicate(timeout=5)
        except subprocess.TimeoutExpired:
            process.kill()
            output, _ = process.communicate()
        elapsed = time.monotonic() - started
        print(output, end="")
        print(f"[quality] TIMEOUT {name} elapsed={elapsed:.2f}s", flush=True)
        return False

    elapsed = time.monotonic() - started
    print(output, end="")
    result = "PASS" if process.returncode == 0 else f"FAIL exit={process.returncode}"
    print(f"[quality] {result} {name} elapsed={elapsed:.2f}s", flush=True)
    return process.returncode == 0


def main() -> int:
    for name, command, timeout in STEPS:
        if not run_step(name, command, timeout):
            return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
