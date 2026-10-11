"""One-at-a-time background work, with result delivery on the Qt UI thread."""
from PyQt5.QtCore import QObject, QRunnable, QThreadPool, Qt, pyqtSignal, pyqtSlot


class _Signals(QObject):
    done = pyqtSignal(object)


class _Work(QRunnable):
    def __init__(self, operation):
        super().__init__()
        self.operation = operation
        self.signals = _Signals()

    def run(self):
        try:
            result = (True, self.operation())
        except Exception as error:
            result = (False, error)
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
