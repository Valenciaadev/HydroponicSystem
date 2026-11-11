"""One recovery session and single background slot for local reads/control."""
from threading import Lock
from dataclasses import replace
from uuid import uuid4

from PyQt5.QtCore import QCoreApplication, QObject, QTimer, pyqtSignal

from config.local_read import LocalReadConfig
from services.local_read_client import CAMERA_SCOPE, CONTROL_SCOPE, CONTROL_ACTUATORS, LocalPrincipal, LocalControlClient, LocalCameraControlClient, LocalReadError, LocalReadSnapshot, LocalCameraTicket
from services.local_policy_client import COLLECTIONS, POLICY_SCOPE, LocalPolicyClient, LocalPolicyPage
from controllers.local_camera_playback import LocalCameraPlayback, create_local_receiver
from views.background import BackgroundCall


def create_local_client(config):
    client = (LocalPolicyClient if config.policies_enabled else
              LocalCameraControlClient if config.camera_enabled else LocalControlClient)
    return client(config.socket_path, config.server_uid)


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
    camera_ticket_finished = pyqtSignal(object)

    def __init__(self, config, *, client_factory=create_local_client,
                 receiver_factory=create_local_receiver, parent=None):
        if not isinstance(config, LocalReadConfig):
            raise ValueError("Explicit local read settings required.")
        super().__init__(parent if parent is not None else QCoreApplication.instance())
        self.config, self._factory = config, client_factory
        self.phase, self.message = "idle", ""
        self.principal = self.snapshot = None
        self.policy_pages, self.policy_messages = {}, {}
        self.pending_command_uuid = self.last_command = None
        self._refresh_after_write = False
        self._generation, self._client, self._attempt = 0, None, None
        self._reader = BackgroundCall(self)
        self._reader.finished.connect(self._finished)
        self._poll = QTimer(self)
        self._poll.setInterval(1000)
        self._poll.timeout.connect(self.refresh)
        self.camera = LocalCameraPlayback(self, receiver_factory=receiver_factory) if config.camera_enabled else None

    @property
    def busy(self):
        return self.operation_busy or (self.camera is not None and self.camera.busy)

    @property
    def operation_busy(self):
        return self._reader.running

    @property
    def camera_available(self):
        return (self.config.camera_enabled and self.phase == 'active'
                and self.principal is not None and CAMERA_SCOPE in self.principal.scopes)

    def request_camera_ticket(self):
        if not self.camera_available or self.operation_busy:
            return False
        client, generation = self._client, self._generation

        def ready(ticket):
            if generation != self._generation or not self.camera_available:
                return
            if not isinstance(ticket, LocalCameraTicket):
                self._failed(LocalReadError('invalid_response'))
                return
            self.camera_ticket_finished.emit(ticket)

        def failed(error):
            if generation != self._generation or not self.camera_available:
                return
            if not isinstance(error, LocalReadError) or error.code != 'busy':
                self._failed(error)
            self.camera_ticket_finished.emit(None)

        return self._reader.start(client.camera_ticket, ready, failed)

    @property
    def control_available(self):
        return self.phase == 'active' and self.principal is not None and CONTROL_SCOPE in self.principal.scopes

    @property
    def policies_available(self):
        return (self.config.policies_enabled and self.phase == 'active'
                and self.principal is not None and POLICY_SCOPE in self.principal.scopes)

    @property
    def session_scope(self):
        return ((self._generation, self.principal.principal_uuid)
                if self.phase == 'active' and self.principal is not None else None)

    def request_policies(self, collection, *, after=None, revision=None):
        """One explicit page in the existing slot; never download all or replay."""
        if (not self.policies_available or self.operation_busy
                or type(collection) is not str or collection not in COLLECTIONS):
            return False
        client, generation = self._client, self._generation

        def ready(page):
            if generation != self._generation or not self.policies_available:
                return
            if not isinstance(page, LocalPolicyPage) or page.collection != collection:
                self._failed(LocalReadError('invalid_response'))
                return
            self.policy_pages[collection] = page
            self.policy_messages[collection] = (
                'Aún no se ha recibido esta colección en la Jetson.' if page.revision is None else
                'Sin definiciones instaladas.' if not page.items else
                'Definiciones instaladas; no confirman una ejecución física.')
            self.changed.emit()

        def failed(error):
            if generation != self._generation or not self.policies_available:
                return
            if isinstance(error, LocalReadError) and error.code in ('changed', 'busy'):
                self.policy_pages.pop(collection, None)
                self.policy_messages[collection] = str(error)
                self.changed.emit()
            else:
                self._failed(error)

        started = self._reader.start(
            lambda: client.policy_page(collection, after=after, revision=revision), ready, failed)
        if started:
            self.policy_messages[collection] = 'Consultando definiciones instaladas…'
            self.changed.emit()
        return started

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
            self.phase = 'active'
            self.message = ('Acceso local con control manual.'
                            if self.control_available else 'Acceso local de solo lectura.')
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
        if self.phase != "active" or self.operation_busy:
            return False
        client, generation = self._client, self._generation

        def ready(snapshot):
            if generation != self._generation or self.phase != "active":
                return
            if not isinstance(snapshot, LocalReadSnapshot):
                self._failed(LocalReadError("invalid_response"))
                return
            self.snapshot = snapshot
            if snapshot.command is not None:
                self.last_command = snapshot.command
            self.message = "Datos locales actualizados."
            self.changed.emit()

        def failed(error):
            if generation == self._generation and self.phase == "active":
                self._failed(error)

        pending = self.pending_command_uuid
        can_control = self.control_available

        def read():
            snapshot = client.snapshot()
            if (pending is not None and can_control
                    and (snapshot.command is None or snapshot.command.command_uuid != pending)):
                command = client.command_status(pending)  # READ only after lost response/relogin
                snapshot = replace(snapshot, command=command)
            return snapshot

        return self._reader.start(read, ready, failed)

    def set_state(self, actuator_key, state):
        if (not self.control_available or self.operation_busy or type(actuator_key) is not str
                or actuator_key not in CONTROL_ACTUATORS or type(state) is not int or state not in (0, 1)):
            return False
        client, generation = self._client, self._generation
        command_uuid = str(uuid4())
        self.pending_command_uuid = command_uuid
        self.last_command = None
        self.message = 'Solicitando el cambio local; aún no hay confirmación física.'

        def ready(command):
            if generation != self._generation or self.phase != 'active':
                return
            self.last_command = command
            self.message = 'Orden registrada. El estado reportado cambia solo con evidencia del controlador.'
            self._refresh_after_write = True
            self.changed.emit()

        def failed(error):
            if generation != self._generation or self.phase != 'active':
                return
            if isinstance(error, LocalReadError) and error.code == 'blocked':
                self.pending_command_uuid = None
                self.message = str(error)
                self._refresh_after_write = True
                self.changed.emit()
            else:
                self._failed(error)
                self.message += ' La respuesta de la orden no se confirmó; no se reenviará automáticamente.'
                self.changed.emit()

        started = self._reader.start(lambda: client.set_state(command_uuid, actuator_key, state), ready, failed)
        self.changed.emit()
        return started

    def _failed(self, error):
        self._poll.stop()
        if self._client is not None:
            self._client.close()
        self._client = self.principal = self.snapshot = None
        self.policy_pages.clear()
        self.policy_messages.clear()
        self.phase = "error"
        self.message = str(error) if isinstance(error, LocalReadError) else "No fue posible leer el servicio local."
        if isinstance(error, LocalReadError) and error.retry_after_ms is not None:
            self.message += " Espera al menos %d segundos." % ((error.retry_after_ms + 999) // 1000)
        self.changed.emit()

    def _finished(self):
        self.changed.emit()
        if self.phase == 'active' and (self.snapshot is None or self._refresh_after_write):
            self._refresh_after_write = False
            self.refresh()  # first read, immediately after login; no extra worker

    def close(self):
        self._generation += 1
        self.phase = "closed"
        self._poll.stop()
        if self.camera is not None:
            self.camera.close()
        if self._attempt is not None:
            self._attempt.cancel()
            self._attempt = None
        if self._client is not None:
            self._client.close()  # local socket shutdown only; no RPC/control on Qt
        self._client = self.principal = self.snapshot = None
        self.policy_pages.clear()
        self.policy_messages.clear()
        self.last_command = self.pending_command_uuid = None
        self._reader.cancel_pending()
        self.changed.emit()
