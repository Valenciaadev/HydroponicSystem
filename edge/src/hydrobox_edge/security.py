"""Local filesystem security checks for production Edge resources."""

from __future__ import annotations

import os
from pathlib import Path
import stat
from typing import Iterable


class InsecurePermissionsError(RuntimeError):
    """A sensitive POSIX path grants access outside its owning user."""


def is_private_mode(mode: int) -> bool:
    """Return whether a POSIX mode grants no group or other permissions."""
    return stat.S_IMODE(mode) & (stat.S_IRWXG | stat.S_IRWXO) == 0


def require_private_file(path: Path) -> None:
    """Reject non-regular, linked or group/world-accessible files on POSIX."""
    if os.name != "posix":
        return
    try:
        details = path.lstat()
    except OSError as error:
        raise InsecurePermissionsError("sensitive file is unavailable") from error
    if path.is_symlink() or not stat.S_ISREG(details.st_mode):
        raise InsecurePermissionsError("sensitive path must be a regular file")
    if not is_private_mode(details.st_mode):
        raise InsecurePermissionsError("sensitive file permissions are too broad")


def ensure_private_directory(path: Path) -> None:
    """Create or validate a private state directory on POSIX."""
    path.mkdir(parents=True, exist_ok=True, mode=0o700)
    if os.name != "posix":
        return
    details = path.lstat()
    if path.is_symlink() or not stat.S_ISDIR(details.st_mode):
        raise InsecurePermissionsError("state path must be a directory")
    if not is_private_mode(details.st_mode):
        raise InsecurePermissionsError("state directory permissions are too broad")


def prepare_private_database(path: Path) -> None:
    """Safely create or validate the SQLite file before opening it."""
    ensure_private_directory(path.parent)
    if os.name != "posix":
        return
    if path.exists() or path.is_symlink():
        require_private_file(path)
        return
    descriptor = os.open(path, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
    try:
        os.fchmod(descriptor, 0o600)
    finally:
        os.close(descriptor)


def protect_private_files(paths: Iterable[Path]) -> None:
    """Keep SQLite sidecar files owner-only after SQLite creates them."""
    if os.name != "posix":
        return
    for path in paths:
        if path.exists():
            if path.is_symlink() or not path.is_file():
                raise InsecurePermissionsError("state sidecar is not a regular file")
            path.chmod(0o600)
            require_private_file(path)
