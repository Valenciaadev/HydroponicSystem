"""Application-owned human review worker, separate from local alert evaluation.

The API root must retain this owner and await busy on close. A panel detaches
presentation only; it never aborts an admitted POST or logs out the session.
"""
from functools import partial

from PyQt5.QtCore import QCoreApplication, QObject, pyqtSignal

from services.api_alerts import APIAlerts, APIAlertReviewResult
from services.api_client import APIError, APIPrincipal, _uuid
from views.background import BackgroundCall


class APIAlertController(QObject):
    changed = pyqtSignal()
    completed = pyqtSignal(object)

    def __init__(self, session):
        application = QCoreApplication.instance()
        if application is None:
            raise RuntimeError('APIAlertController requires a Qt application owner.')
        super().__init__(application)
        self.session, self.service = session, APIAlerts(session)
        self.intent = self.result = None
        self.message = ''
        self._generation = 0
        self._closing = self._delivering = False
        self._worker = BackgroundCall(self)
        self._worker.finished.connect(self.changed)

    @property
    def busy(self):
        return self._worker.running or self._delivering

    @property
    def closing(self):
        return self._closing

    def can_submit(self):
        principal = self.session.principal
        return (not self.busy and not self.closing and isinstance(principal, APIPrincipal)
                and 'alert:acknowledge' in principal.scopes
                and self.session.api.config.site_key in principal.site_keys
                and self.service._current(self.session.generation))

    def discard_presentation(self):
        self._generation += 1
        self.intent = self.result = None
        self.message = ''
        self.changed.emit()

    def close_admission(self):
        # Not logout/OFF or cancellation: the root owns those barriers.
        if not self._closing:
            self._closing = True
            self.discard_presentation()

    def request_acknowledge(self, alert_uuid):
        if self.busy or self.closing:
            return False
        try:
            key = _uuid(alert_uuid)
        except APIError:
            return False
        session, service = self.session, self.service
        session_generation = session.generation
        principal = session.principal
        if not isinstance(principal, APIPrincipal) or not service._current(session_generation):
            return False
        # can_submit is a presentation guard, not authority. The worker rechecks
        # the scope/site through me and the server enforces its endpoint policy.
        self._generation += 1
        generation = self._generation
        self.intent, self.result = key, None
        self.message = 'Registrando tu revisión…'

        def current():
            actor = session.principal
            return (not self.closing and generation == self._generation
                    and service._current(session_generation) and isinstance(actor, APIPrincipal)
                    and actor.principal_uuid == principal.principal_uuid)

        def clear_stale():
            if generation == self._generation:
                self.intent = self.result = None
                self.message = ''

        def failed(error):
            self._delivering = True
            try:
                if not current():
                    clear_stale()
                    return
                self.result = None
                self.message = 'No se pudo confirmar tu revisión. No se reintentó automáticamente.'
                self.changed.emit()
                if current():
                    self.completed.emit(None)  # Panel re-reads, never retries POST.
                if not current():
                    clear_stale()
            finally:
                self._delivering = False

        def ready(result):
            self._delivering = True
            try:
                if not current():
                    clear_stale()
                    return
                if (not isinstance(result, APIAlertReviewResult) or result.alert_uuid != key
                        or result.write_status not in ('confirmed', 'not_sent', 'rejected', 'unconfirmed')):
                    failed(None)
                    return
                self.result = result
                self.message = {
                    'confirmed': 'Tu revisión se guardó. Esto no resuelve el problema ni confirma la recuperación del equipo.',
                    'not_sent': 'Tu revisión no se envió.',
                    'rejected': 'La API rechazó la revisión; se consultará el estado actual.',
                    'unconfirmed': 'No se pudo confirmar tu revisión. No se reintentó automáticamente.',
                }[result.write_status]
                self.changed.emit()
                if current() and self.result is result:
                    self.completed.emit(result)
                if not current():
                    clear_stale()
            finally:
                self._delivering = False

        work = partial(service.acknowledge, key, expected_generation=session_generation)
        if not self._worker.start(work, ready, failed):
            clear_stale()
            return False
        self.changed.emit()
        return True
