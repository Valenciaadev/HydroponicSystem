"""One-at-a-time background work, with result delivery on the Qt UI thread."""
from threading import Lock

from PyQt5.QtCore import QObject, QRunnable, QThreadPool, Qt, pyqtSignal, pyqtSlot


class _Signals(QObject):
    done = pyqtSignal(object)


def _detach_error_frames(error):
    """Keep typed diagnostics, not READ/PDF frame locals, across queued delivery."""
    pending, visited = [error], set()
    while pending:
        current = pending.pop()
        if current is None or id(current) in visited:
            continue
        visited.add(id(current))
        pending.extend((current.__cause__, current.__context__))
        current.__traceback__ = None
    return error


class _Work(QRunnable):
    def __init__(self, operation):
        super().__init__()
        self.operation = operation
        self._claim = Lock()
        self.signals = _Signals()

    def cancel_pending(self):
        with self._claim:
            pending = self.operation is not None
            self.operation = None
            return pending

    def run(self):
        with self._claim:
            operation, self.operation = self.operation, None
        if operation is None:
            self.signals.done.emit((True, None))
            return
        try:
            result = (True, operation())
        except Exception as error:
            result = (False, _detach_error_frames(error))
        finally:
            # Qt or a queued result can outlive the actual operation. Release
            # its captured snapshot/resources now, without waiting for cyclic GC.
            operation = None
        self.signals.done.emit(result)


class BackgroundCall(QObject):
    """Reads never overlap; deleting the view disconnects delivery automatically."""
    finished = pyqtSignal()

    def __init__(self, parent):
        super().__init__(parent)
        self.running = False
        self._job = None

    def start(self, operation, success, failure):
        if self.running:
            return False
        self.running = True
        self._success, self._failure = success, failure
        self._job = _Work(operation)
        self._job.signals.done.connect(self._complete, Qt.QueuedConnection)
        QThreadPool.globalInstance().start(self._job)
        return True

    def cancel_delivery(self):
        """Discard this result, not the operation. Keep the slot until it ends.

        A database/network call may already be running. Never imply rollback,
        interrupt a transaction, or allow overlapping jobs by releasing early.
        """
        self._success = self._failure = None

    def cancel_pending(self):
        """Retire delivery and an unclaimed job, never interrupt started work.

        Keep running/owner until the queued runnable delivers completion. This
        is used at the API application boundary, not as transaction rollback.
        """
        self.cancel_delivery()
        return self._job.cancel_pending() if self._job is not None else False

    @pyqtSlot(object)
    def _complete(self, result):
        self.running = False
        self._job = None
        success, value = result
        callback = self._success if success else self._failure
        self._success = self._failure = None
        try:
            if callback is not None:
                callback(value)
        finally:
            self.finished.emit()
