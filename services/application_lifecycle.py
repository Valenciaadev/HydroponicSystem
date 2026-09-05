from pathlib import Path

from PyQt5.QtCore import QLockFile, QStandardPaths


class ApplicationInstanceLock:
    """Cross-platform process lock for one Desktop instance per user."""

    def __init__(
        self,
        lock_path=None,
        *,
        stale_lock_time_ms=30000,
        lock_factory=QLockFile,
    ):
        self.lock_path = Path(lock_path or self.default_lock_path())
        self.lock_path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = lock_factory(str(self.lock_path))
        self._lock.setStaleLockTime(stale_lock_time_ms)
        self._acquired = False

    @staticmethod
    def default_lock_path():
        base_path = QStandardPaths.writableLocation(
            QStandardPaths.GenericDataLocation
        )
        if not base_path:
            base_path = QStandardPaths.writableLocation(
                QStandardPaths.TempLocation
            )
        return Path(base_path) / "HydroBox" / "hydrobox-desktop.lock"

    @property
    def acquired(self):
        return self._acquired

    def acquire(self):
        if self._acquired:
            return True
        self._acquired = bool(self._lock.tryLock(0))
        return self._acquired

    def release(self):
        if self._acquired:
            self._lock.unlock()
            self._acquired = False
