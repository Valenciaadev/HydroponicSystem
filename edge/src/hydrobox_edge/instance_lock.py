"""Cross-platform advisory lock for one Edge core per state directory."""

from __future__ import annotations

import os
from pathlib import Path
from typing import BinaryIO

from .domain.errors import EdgeError


class InstanceLockError(EdgeError):
    """Another Edge core owns the state directory or the lock is unavailable."""


class ProcessLock:
    def __init__(self, path: Path):
        self._path = path
        self._handle: BinaryIO | None = None

    @property
    def acquired(self) -> bool:
        return self._handle is not None

    def acquire(self) -> None:
        if self._handle is not None:
            raise InstanceLockError("Edge process lock is already held by this instance")
        handle: BinaryIO | None = None
        try:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            handle = self._path.open("a+b")
            if handle.tell() == 0:
                handle.write(b"\0")
                handle.flush()
            handle.seek(0)
            _lock(handle)
        except (OSError, IOError) as error:
            if handle is not None:
                try:
                    handle.close()
                except OSError:
                    pass
            raise InstanceLockError("Edge state directory is already owned or unavailable") from error
        assert handle is not None
        self._handle = handle

    def release(self) -> None:
        handle = self._handle
        if handle is None:
            return
        self._handle = None
        try:
            handle.seek(0)
            _unlock(handle)
        finally:
            handle.close()


if os.name == "nt":
    import msvcrt

    def _lock(handle: BinaryIO) -> None:
        msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)

    def _unlock(handle: BinaryIO) -> None:
        msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
else:
    import fcntl

    def _lock(handle: BinaryIO) -> None:
        fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)

    def _unlock(handle: BinaryIO) -> None:
        fcntl.flock(handle.fileno(), fcntl.LOCK_UN)
