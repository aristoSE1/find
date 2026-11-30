"""Non-blocking lifetime lock for a local credential runtime."""

import os
import stat
import sys
from contextlib import suppress
from pathlib import Path


class RuntimeBusy(Exception):
    """Another process owns the credential runtime, or locking failed."""


def _native_user_base() -> Path:
    """Resolve the OS account's base directory without trusting environment variables."""
    if sys.platform == "win32":
        import ctypes
        from ctypes import wintypes

        buffer = ctypes.create_unicode_buffer(260)
        shell = ctypes.WinDLL("shell32", use_last_error=True)
        shell.SHGetFolderPathW.argtypes = [
            wintypes.HWND,
            ctypes.c_int,
            wintypes.HANDLE,
            wintypes.DWORD,
            wintypes.LPWSTR,
        ]
        shell.SHGetFolderPathW.restype = ctypes.c_long
        if shell.SHGetFolderPathW(None, 0x001C, None, 0, buffer) != 0:
            raise RuntimeBusy("Credential runtime is unavailable.")
        return Path(buffer.value)
    import pwd

    return Path(pwd.getpwuid(os.getuid()).pw_dir)


def user_runtime_lock_path() -> Path:
    """Choose one OS-account-derived path, independent of HOME/XDG/LOCALAPPDATA."""
    try:
        base = _native_user_base()
        if not base.is_absolute():
            raise ValueError
        parts = (
            ["YouTubeVideoIntelligence"]
            if sys.platform == "win32"
            else ["Library", "Application Support", "youtube-video-intelligence"]
            if sys.platform == "darwin"
            else [".local", "state", "youtube-video-intelligence"]
        )
        directory = base
        for part in parts:
            directory = directory / part
            with suppress(FileExistsError):
                directory.mkdir(mode=0o700)
            info = directory.lstat()
            if not stat.S_ISDIR(info.st_mode) or stat.S_ISLNK(info.st_mode):
                raise ValueError
            if getattr(info, "st_file_attributes", 0) & 0x400:
                raise ValueError
            if sys.platform != "win32" and info.st_uid != os.getuid():
                raise ValueError
        if sys.platform != "win32" and directory.stat().st_mode & 0o077:
            raise ValueError
    except Exception:
        raise RuntimeBusy("Credential runtime is unavailable.") from None
    return directory / "oauth-runtime.lock"


class SingleWriter:
    """Hold an OS file lock until close; the lock file contains no credentials."""

    def __init__(self, path: Path) -> None:
        self._file = None
        try:
            try:
                before = path.lstat()
                if stat.S_ISLNK(before.st_mode) or getattr(before, "st_file_attributes", 0) & 0x400:
                    raise ValueError
            except FileNotFoundError:
                pass
            fd = os.open(path, os.O_CREAT | os.O_RDWR | getattr(os, "O_NOFOLLOW", 0), 0o600)
            info = os.fstat(fd)
            if (
                getattr(info, "st_file_attributes", 0) & 0x400
                or not stat.S_ISREG(info.st_mode)
                or (
                    sys.platform != "win32"
                    and (info.st_uid != os.getuid() or info.st_nlink != 1 or info.st_mode & 0o077)
                )
            ):
                os.close(fd)
                raise ValueError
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
