"""Non-blocking lifetime lock for a local credential runtime."""

import os
import sys
from pathlib import Path


class RuntimeBusy(Exception):
    """Another process owns the credential runtime, or locking failed."""


def user_runtime_lock_path() -> Path:
    """Choose a fixed per-user lock path from local process configuration."""
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA")
        if not base or not Path(base).is_absolute():
            raise RuntimeBusy("Credential runtime is unavailable.")
        directory = Path(base) / "YouTubeVideoIntelligence"
    else:
        base = os.environ.get("XDG_RUNTIME_DIR")
        if not base or not Path(base).is_absolute():
            raise RuntimeBusy("Credential runtime is unavailable.")
        directory = Path(base) / "youtube-video-intelligence"
    try:
        directory.mkdir(mode=0o700, parents=True, exist_ok=True)
    except OSError:
        raise RuntimeBusy("Credential runtime is unavailable.") from None
    return directory / "oauth-runtime.lock"


class SingleWriter:
    """Hold an OS file lock until close; the lock file contains no credentials."""

    def __init__(self, path: Path) -> None:
        self._file = None
        try:
            fd = os.open(path, os.O_CREAT | os.O_RDWR, 0o600)
            self._file = os.fdopen(fd, "r+b", buffering=0)
            if os.fstat(fd).st_size == 0:
                self._file.write(b"0")
            self._file.seek(0)
            if sys.platform == "win32":
                import msvcrt

                msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
            else:
                import fcntl

                fcntl.flock(fd, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except Exception:
            if self._file is not None:
                self._file.close()
                self._file = None
            raise RuntimeBusy("Credential runtime is unavailable.") from None

    def close(self) -> None:
        if self._file is not None:
            self._file.close()
            self._file = None

    def __enter__(self):
        return self

    def __exit__(self, *args):
        self.close()
