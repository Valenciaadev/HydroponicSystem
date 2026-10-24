"""One local read session owned beyond its dialog, using BackgroundCall."""
from threading import Lock

from PyQt5.QtCore import QCoreApplication, QObject, QTimer, pyqtSignal

from config.local_read import LocalReadConfig
from services.local_read_client import LocalPrincipal, LocalReadClient, LocalReadError, LocalReadSnapshot
from views.background import BackgroundCall


def create_local_client(config):
    return LocalReadClient(config.socket_path, config.server_uid)


class _LoginAttempt:
    def __init__(self, factory, config, password):
        self._lock = Lock()
        self._factory, self._config = factory, config
        self._password, self._client, self._cancelled = password, None, False

    def cancel(self):
        with self._lock:
            self._cancelled, self._password = True, None
            client = self._client
        if client is not None:
            client.close()

    def run(self):
        with self._lock:
            password, self._password = self._password, None
        if password is None:
            raise LocalReadError("cancelled")
        client = None
        try:
            client = self._factory(self._config)  # factory/connect never run on Qt
            with self._lock:
                self._client = client
                cancelled = self._cancelled
            if cancelled:
                raise LocalReadError("cancelled")
            principal = client.login(password)
            with self._lock:
                if self._cancelled:
                    raise LocalReadError("cancelled")
            return client, principal
        except Exception as error:
            if client is not None:
                client.close()
            if isinstance(error, LocalReadError):
                raise
            raise LocalReadError("unavailable") from None
        finally:
            password = None


class LocalReadController(QObject):
    changed = pyqtSignal()

    def __init__(self, config, *, client_factory=create_local_client, parent=None):
        if not isinstance(config, LocalReadConfig):
            raise ValueError("Explicit local read settings required.")
        super().__init__(parent if parent is not None else QCoreApplication.instance())
        self.config, self._factory = config, client_factory
        self.phase, self.message = "idle", "Usa la contraseña de recuperación de esta Jetson, no tu cuenta Web."
        self.principal = self.snapshot = None
        self._generation, self._client, self._attempt = 0, None, None
        self._reader = BackgroundCall(self)
        self._reader.finished.connect(self._finished)
        self._poll = QTimer(self)
        self._poll.setInterval(1000)
        self._poll.timeout.connect(self.refresh)

    @property
    def busy(self):
        return self._reader.running

    def submit(self, password):
        if self.busy or self.phase in ("active", "closed"):
            return False
        if type(password) is not str or not 15 <= len(password) <= 128:
            self.message = "Introduce la contraseña local (15 a 128 caracteres)."
            self.changed.emit()
            return False
        self._generation += 1
        generation = self._generation
        attempt = self._attempt = _LoginAttempt(self._factory, self.config, password)
        self.phase, self.message = "connecting", "Verificando el servicio local…"

        def ready(result):
            if generation != self._generation or self.phase != "connecting":
                attempt.cancel()
                return
            client, principal = result
            if not isinstance(principal, LocalPrincipal):
                attempt.cancel()
                self._attempt = None
                self._failed(LocalReadError("invalid_response"))
                return
            self._attempt = None
            self._client, self.principal = client, principal
            self.phase, self.message = "active", "Acceso local de solo lectura. Actualización automática cada segundo."
            self._poll.start()
            self.changed.emit()

        def failed(error):
            if generation == self._generation and self.phase == "connecting":
                self._attempt = None
                self._failed(error)

        self._reader.start(attempt.run, ready, failed)
        self.changed.emit()
        return True

    def refresh(self):
        if self.phase != "active" or self.busy:
            return False
        client, generation = self._client, self._generation

        def ready(snapshot):
            if generation != self._generation or self.phase != "active":
                return
            if not isinstance(snapshot, LocalReadSnapshot):
                self._failed(LocalReadError("invalid_response"))
                return
            self.snapshot = snapshot
            self.message = "Lecturas locales actualizadas; el estado reportado no equivale a un ACK."
            self.changed.emit()

        def failed(error):
            if generation == self._generation and self.phase == "active":
                self._failed(error)

        return self._reader.start(client.snapshot, ready, failed)

    def _failed(self, error):
        self._poll.stop()
        if self._client is not None:
            self._client.close()
        self._client = self.principal = self.snapshot = None
        self.phase = "error"
        self.message = str(error) if isinstance(error, LocalReadError) else "No fue posible leer el servicio local."
        if isinstance(error, LocalReadError) and error.retry_after_ms is not None:
            self.message += " Espera al menos %d segundos." % ((error.retry_after_ms + 999) // 1000)
        self.changed.emit()

    def _finished(self):
        self.changed.emit()
        if self.phase == "active" and self.snapshot is None:
            self.refresh()  # first read, immediately after login; no extra worker

    def close(self):
        self._generation += 1
        self.phase = "closed"
        self._poll.stop()
        if self._attempt is not None:
            self._attempt.cancel()
            self._attempt = None
        if self._client is not None:
            self._client.close()  # local socket shutdown only; no RPC/control on Qt
        self._client = self.principal = self.snapshot = None
        self._reader.cancel_pending()
        self.changed.emit()
