"""Run the locked offline quality gates with bounded diagnostics."""

from __future__ import annotations

import contextlib
import ctypes
import os
import signal
import subprocess
import sys
import time
from ctypes import Structure, byref, sizeof, wintypes
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
STEPS = (
    ("repository validation", (sys.executable, "scripts/validate_repository.py"), 60),
    ("ruff", (sys.executable, "-m", "ruff", "check", "."), 60),
    ("pytest", (sys.executable, "-m", "pytest"), 120),
    ("build", (sys.executable, "-m", "build", "--no-isolation"), 120),
    ("stdio harness", (sys.executable, "scripts/mcp_harness.py"), 30),
)

_JOB_OBJECT_EXTENDED_LIMIT_INFORMATION = 9
_JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE = 0x00002000


def _windows_kill_on_close_job(process: subprocess.Popen[str]) -> int | None:
    """Assign a child process tree to a job that closes on timeout.

    ``taskkill /T`` can miss a newly spawned descendant before it walks the
    process tree. A Windows job object closes that race for bounded quality
    checks: descendants inherit the job and terminate with it.
    """

    if os.name != "nt":
        return None

    class _IoCounters(Structure):
        _fields_ = [
            ("read_operation_count", ctypes.c_ulonglong),
            ("write_operation_count", ctypes.c_ulonglong),
            ("other_operation_count", ctypes.c_ulonglong),
            ("read_transfer_count", ctypes.c_ulonglong),
            ("write_transfer_count", ctypes.c_ulonglong),
            ("other_transfer_count", ctypes.c_ulonglong),
        ]

    class _BasicLimitInformation(Structure):
        _fields_ = [
            ("per_process_user_time_limit", ctypes.c_longlong),
            ("per_job_user_time_limit", ctypes.c_longlong),
            ("limit_flags", wintypes.DWORD),
            ("minimum_working_set_size", ctypes.c_size_t),
            ("maximum_working_set_size", ctypes.c_size_t),
            ("active_process_limit", wintypes.DWORD),
            ("affinity", ctypes.c_size_t),
            ("priority_class", wintypes.DWORD),
            ("scheduling_class", wintypes.DWORD),
        ]

    class _ExtendedLimitInformation(Structure):
        _fields_ = [
            ("basic_limit_information", _BasicLimitInformation),
            ("io_info", _IoCounters),
            ("process_memory_limit", ctypes.c_size_t),
            ("job_memory_limit", ctypes.c_size_t),
            ("peak_process_memory_used", ctypes.c_size_t),
            ("peak_job_memory_used", ctypes.c_size_t),
        ]

    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    job = kernel32.CreateJobObjectW(None, None)
    if not job:
        return None
    limits = _ExtendedLimitInformation()
    limits.basic_limit_information.limit_flags = _JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    configured = kernel32.SetInformationJobObject(
        job,
        _JOB_OBJECT_EXTENDED_LIMIT_INFORMATION,
        byref(limits),
        sizeof(limits),
    )
    assigned = configured and kernel32.AssignProcessToJobObject(job, process._handle)
    if assigned:
        return int(job)
    kernel32.CloseHandle(job)
    return None


def _close_windows_job(job: int | None) -> None:
    if job is not None:
        ctypes.WinDLL("kernel32", use_last_error=True).CloseHandle(job)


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
    job = _windows_kill_on_close_job(process)
    try:
        output, _ = process.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        _close_windows_job(job)
        job = None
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

    finally:
        _close_windows_job(job)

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
