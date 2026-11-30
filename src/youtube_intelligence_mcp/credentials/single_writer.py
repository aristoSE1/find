"""Non-blocking lifetime lock for a local credential runtime."""

import os
import sys
from pathlib import Path


class RuntimeBusy(Exception):
    """Another process owns the credential runtime, or locking failed."""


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
