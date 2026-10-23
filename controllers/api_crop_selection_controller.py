"""Prepared process-owned API selection worker; Main/views remain unchanged."""
from PyQt5.QtCore import QCoreApplication, QObject, pyqtSignal

from services.api_catalogs import CROP_KEYS, _key
from services.api_client import APIError, APIPrincipal
from services.api_crop_selection import APICropSelection, APICropSelectionResult
from views.background import BackgroundCall


class APICropSelectionController(QObject):
    changed = pyqtSignal()
    completed = pyqtSignal(object)

    def __init__(self, session, parent=None):
        super().__init__(parent if parent is not None else QCoreApplication.instance())
        self.session = session
        self.service = APICropSelection(session)
        self.result = None
        self.message = ""
        self._generation = 0
        self._closing = False
        self._delivering = 0
        self._worker = BackgroundCall(self)
        self._worker.finished.connect(self.changed)

    @property
    def busy(self):
        return self._worker.running or self._delivering != 0

    @property
    def closing(self):
        return self._closing

    def close_admission(self):
        if not self._closing:
            self._closing = True
            self.discard_presentation()

    def discard_presentation(self):
        """Detach old-page delivery, not the accepted write or shared login."""
        self._generation += 1
        self.result = None
        self.message = ""
        self.changed.emit()

    def submit(self, crop_key):
        if self.busy or self.closing:
            return False
        try:
            key = _key(crop_key, CROP_KEYS)
        except APIError:
            self.result = None
            self.message = "Selecciona un cultivo válido."
            self.changed.emit()
            return False
        principal = self.session.principal
        if not isinstance(principal, APIPrincipal):
            self.result = None
            self.message = "Inicia sesión con tu cuenta API."
            self.changed.emit()
            return False
        self._generation += 1
        generation, session_generation = self._generation, self.session.generation
        service, session = self.service, self.session
        self.result = None
        self.message = "Guardando cultivo…"

        def current():
            actor = session.principal
            return (not self.closing and generation == self._generation and service._current(session_generation)
                    and isinstance(actor, APIPrincipal)
                    and actor.principal_uuid == principal.principal_uuid)

        def ready(result):
            if not current():
                if generation == self._generation:
                    self.result, self.message = None, ""
                return
            if not isinstance(result, APICropSelectionResult):
                failed(None)
                return
            self.result = result
            if result.write_status == "confirmed":
                self.message = ("Cambio confirmado; estado actual consultado." if result.reconciled else
                                "Cambio confirmado; no se pudo consultar el estado actual.")
            elif result.write_status in ("not_sent", "rejected"):
                self.message = "No se realizó el cambio de cultivo."
            else:
                self.message = ("No se pudo confirmar el cambio; se consultó el estado actual sin repetirlo."
                                if result.reconciled else
                                "No se pudo confirmar el cambio ni consultar el estado actual.")
            self.changed.emit()
            if current() and self.result is result:
                self.completed.emit(result)
            elif generation == self._generation:
                self.result, self.message = None, ""

        def failed(error):
            if current():
                self.result = None
                self.message = "No fue posible confirmar la operación de cultivo."
                self.changed.emit()
            elif generation == self._generation:
                self.result, self.message = None, ""

        def delivery(callback):
            def guarded(value):
                # Keep the process owner busy through nested Qt callbacks, not
                # only until BackgroundCall releases its worker slot.
                self._delivering += 1
                try:
                    callback(value)
                finally:
                    self._delivering -= 1
            return guarded

        # Only immutable input and the service/session, never a QWidget or Core
        # actor getter, are captured by the network callable. Owner must outlive
        # forms and include busy in shutdown when wiring the API root.
        if not self._worker.start(lambda: service.select(key, expected_generation=session_generation),
                                  delivery(ready), delivery(failed)):
            return False
        self.changed.emit()
        return True
