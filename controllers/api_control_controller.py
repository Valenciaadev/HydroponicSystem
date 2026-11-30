"""Prepared process-owned manual API controller, not a physical control root.

One worker for commands AND doses. A form never owns the operation; the future
API root must retain this controller and include busy in its close barrier.
No Main/buttons, Core gateway, system OFF, scheduler or automatic WRITE retry.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from functools import partial

from PyQt5.QtCore import QCoreApplication, QObject, pyqtSignal

from services.api_catalogs import ACTUATOR_KEYS, NUTRIENT_KEYS, _integer, _key
from services.api_client import APIError, APIPrincipal
from services.api_control import APIControl, APIControlResult, APIDosingRequest, _ml
from views.background import BackgroundCall


def _dose_feedback(dose: APIDosingRequest) -> str:
    labels = {
        'pending': 'Solicitud pendiente de calibración en Edge',
        'command_created': 'Orden creada, pendiente de confirmación del equipo',
        'completed': 'Dosis confirmada' if dose.application_uuid else 'Confirmación sin evidencia disponible',
        'failed': 'La dosis falló',
        'expired': 'La solicitud expiró',
    }
    amount = f'{dose.amount_ml:.3f}'.rstrip('0').rstrip('.')
    return f'{amount} ml · {labels[dose.status_key]}.'


@dataclass(frozen=True)
class APIManualIntent:
    kind: str
    key: str
    value: int | float
    expires_at: str


class APIControlController(QObject):
    changed = pyqtSignal()
    completed = pyqtSignal(object)

    def __init__(self, session):
        # Deliberately not parented to an optional view/dialog. The shared API
        # session/client (including CA initialization) is supplied by its owner.
        application = QCoreApplication.instance()
        if application is None:
            raise RuntimeError('APIControlController requires a Qt application owner.')
        super().__init__(application)
        self.session = session
        self.service = APIControl(session)
        self.intent = self.result = None
        self.message = ''
        self._generation = 0
        self._closing = self._delivering = False
        self._worker = BackgroundCall(self)
        self._worker.finished.connect(self.changed)

    @property
    def busy(self):
        # Keep reentrant changed/completed handlers from submitting another
        # physical intent during result delivery, not just during HTTP I/O.
        return self._worker.running or self._delivering

    @property
    def closing(self):
        return self._closing

    def can_submit(self, scope):
        """Presentation guard only; the worker/server revalidate authority."""
        principal = self.session.principal
        return (scope in ('command:write', 'dosing:write') and not self.busy and not self.closing
                and isinstance(principal, APIPrincipal) and principal.role_key == 'administrator'
                and scope in principal.scopes and self.session.api.config.site_key in principal.site_keys
                and self.service._current(self.session.generation))

    def manual_expiry(self):
        # Same five-minute manual-intent validity as Web CoreScadaControlGateway.
        # Expiration is not a physical run duration or permission to retry.
        return datetime.fromtimestamp(self.session.clock() + 300, timezone.utc).strftime('%Y-%m-%dT%H:%M:%SZ')

    def discard_presentation(self):
        """UI detachment only; never cancel/retry work or invalidate the login."""
        self._generation += 1
        self.intent = self.result = None
        self.message = ''
        self.changed.emit()

    def close_admission(self):
        """Stop new admission; the future root must still await busy.

        This is NOT logout/SAFE_OFF or cancellation of queued API work. Session
        invalidation is owned by the root; its captured generation prevents an
        old queued intent from being dispatched as another user.
        """
        if self._closing:
            return
        self._closing = True
        self.discard_presentation()

    def request_set_state(self, actuator_key, target_state, *, expires_at):
        return self._submit('command', actuator_key, target_state, expires_at)

    def request_dose(self, nutrient_key, amount_ml, *, expires_at):
        return self._submit('dose', nutrient_key, amount_ml, expires_at)

    def _submit(self, kind, key, value, expires_at):
        if self.busy or self._closing:
            return False
        try:
            key = _key(key, ACTUATOR_KEYS if kind == 'command' else NUTRIENT_KEYS)
            value = _integer(value, state=True) if kind == 'command' else _ml(value)
            expires_at = self.service._future(expires_at)  # Pure validation, no network.
        except APIError:
            self.intent = self.result = None
            self.message = 'Revisa la clave, el valor y la vigencia de la solicitud.'
            self.changed.emit()
            return False
        session, service = self.session, self.service
        session_generation = session.generation  # Capture before principal and BEFORE queueing.
        principal = session.principal
        if not isinstance(principal, APIPrincipal) or not service._current(session_generation):
            self.intent = self.result = None
            self.message = 'Inicia sesión con tu cuenta API en el sitio configurado.'
            self.changed.emit()
            return False
        self._generation += 1
        generation = self._generation
        intent = APIManualIntent(kind, key, value, expires_at)
        self.intent, self.result = intent, None
        self.message = 'Registrando solicitud en la API…'

        def current():
            actor = session.principal
            return (not self._closing and generation == self._generation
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
                self.message = 'No fue posible confirmar la solicitud. No se reintentó automáticamente.'
                self.changed.emit()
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
                if not isinstance(result, APIControlResult) or result.write_status not in (
                        'confirmed', 'not_sent', 'rejected', 'unconfirmed'):
                    failed(None)
                    return
                self.result = result
                if result.write_status == 'confirmed':
                    if result.reconciled and isinstance(result.current, APIDosingRequest):
                        self.message = _dose_feedback(result.current)
                    else:
                        self.message = ('Solicitud registrada en la API; estado consultado. '
                                        if result.reconciled else
                                        'Solicitud registrada en la API; no se pudo consultar su estado. ')
                        self.message += 'El registro no confirma por sí solo la ejecución física.'
                elif result.write_status == 'not_sent':
                    self.message = 'No se envió la solicitud.'
                elif result.write_status == 'rejected':
                    self.message = 'La API rechazó la solicitud.'
                else:
                    self.message = 'No se pudo confirmar el registro. No se reintentó automáticamente.'
                    if result.reconciled:
                        self.message += ' Se consultó su estado.'
                self.changed.emit()
                if current() and self.result is result:
                    # Consumers must also check their own page/session context.
                    self.completed.emit(result)
                if not current():
                    clear_stale()
            finally:
                self._delivering = False

        operation = service.set_state if kind == 'command' else service.dose
        # Captures immutable scalars + service/session, not this QObject or a
        # QWidget getter. Busy includes POST and its automatic GET by UUID.
        work = partial(operation, intent.key, intent.value, expires_at=intent.expires_at,
                       expected_generation=session_generation)
        if not self._worker.start(work, ready, failed):
            clear_stale()
            self.changed.emit()
            return False
        self.changed.emit()
        return True
