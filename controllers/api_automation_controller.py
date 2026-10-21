"""Prepared process-owned definition writer; no UI/Main or schedule execution.

Uses the existing BackgroundCall/control-owner pattern, not another runtime.
The future API root must retain this controller and await busy when closing.
"""
from dataclasses import dataclass
from functools import partial

from PyQt5.QtCore import QCoreApplication, QObject, pyqtSignal

from services.api_automations import APIAutomations, APIAutomationWriteResult, _definition_fields
from services.api_catalogs import _integer
from services.api_client import APIError, APIPrincipal, _uuid
from views.background import BackgroundCall


@dataclass(frozen=True)
class APIAutomationIntent:
    operation: str
    rule_uuid: str | None
    expected_version: int | None


class APIAutomationController(QObject):
    changed = pyqtSignal()
    completed = pyqtSignal(object)
    # The Smart Rule adapter shares this lifecycle, not another executor/session.
    service_type = APIAutomations
    result_type = APIAutomationWriteResult
    normalize_fields = staticmethod(_definition_fields)
    validate_version = staticmethod(_integer)
    invalid_message = 'Revisa el nombre, la acción, el horario y la versión de la automatización.'
    deleting_message = 'Eliminando automatización en la API…'

    def __init__(self, session):
        application = QCoreApplication.instance()
        if application is None:
            raise RuntimeError('APIAutomationController requires a Qt application owner.')
        super().__init__(application)
        self.session, self.service = session, self.service_type(session)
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

    def _context_current(self, generation):
        try:
            self.service._check(generation)
            return True
        except APIError:
            return False

    def can_submit(self):
        """UI guard only; session/worker/server revalidate actual authority."""
        principal = self.session.principal
        return (not self.busy and not self.closing and isinstance(principal, APIPrincipal)
                and principal.role_key == 'administrator' and 'automation:write' in principal.scopes
                and self.session.api.config.site_key in principal.site_keys
                and self._context_current(self.session.generation))

    def discard_presentation(self):
        """Detach a form, not its admitted write or the shared login."""
        self._generation += 1
        self.intent = self.result = None
        self.message = ''
        self.changed.emit()

    def close_admission(self):
        # Not logout/OFF or cancellation. Root invalidates the session and
        # awaits busy separately; no second write can be admitted meanwhile.
        if not self._closing:
            self._closing = True
            self.discard_presentation()

    def request_create(self, name, action, schedule):
        return self._submit('create', None, None, {'name': name, 'action': action, 'schedule': schedule})

    def request_update(self, rule_uuid, expected_version, patch):
        return self._submit('update', rule_uuid, expected_version, patch)

    def request_delete(self, rule_uuid, expected_version):
        return self._submit('delete', rule_uuid, expected_version, None)

    def _create_work(self, service, payload, generation):
        return partial(service.create, payload['name'], payload['action'], payload['schedule'],
                       expected_generation=generation)

    def _result_message(self, kind, result):
        if result.write_status == 'confirmed' and kind == 'delete':
            return ('Automatización eliminada en la API; el historial se conserva. '
                    'No confirma la cancelación de acciones ya despachadas.')
        if result.write_status == 'confirmed':
            message = ('Definición guardada en la API; estado actual consultado. '
                       if result.reconciled else
                       'Definición guardada en la API; no se pudo consultar el estado actual. ')
            return message + ('Se creó pausada.' if kind == 'create' else
                              'Guardar no confirma su ejecución automática ni física.')
        if result.error_code == 'version_conflict':
            return 'La automatización cambió en otro cliente. No se sobrescribió ni se reintentó.'
        if result.write_status == 'not_sent':
            return 'No se envió la eliminación.' if kind == 'delete' else 'No se envió la definición.'
        if result.write_status == 'rejected':
            return ('La API rechazó la eliminación.' if kind == 'delete' else
                    'La API rechazó el guardado de la definición.')
        message = ('No se pudo confirmar la eliminación.' if kind == 'delete' else
                   'No se pudo confirmar el guardado.') + ' No se reintentó automáticamente.'
        return message + (' Se consultó el estado actual.' if result.reconciled else '')

    def _submit(self, kind, key, version, fields):
        if self.busy or self._closing:
            return False
        try:
            if kind in ('update', 'delete'):
                key, version = _uuid(key), self.validate_version(version)
            # Detach nested JSON BEFORE queuing: do not read form widgets or
            # mutable input dictionaries from the worker.
            payload = None if kind == 'delete' else self.normalize_fields(fields, partial=kind == 'update')
        except APIError:
            self.intent = self.result = None
            self.message = self.invalid_message
            self.changed.emit()
            return False
        session, service = self.session, self.service
        session_generation = session.generation
        principal = session.principal
        if not isinstance(principal, APIPrincipal) or not self._context_current(session_generation):
            self.intent = self.result = None
            self.message = 'Inicia sesión con tu cuenta API en el sitio configurado.'
            self.changed.emit()
            return False
        self._generation += 1
        generation = self._generation
        self.intent, self.result = APIAutomationIntent(kind, key, version), None
        self.message = self.deleting_message if kind == 'delete' else 'Guardando definición en la API…'

        def current():
            actor = session.principal
            return (not self._closing and generation == self._generation
                    and self._context_current(session_generation) and isinstance(actor, APIPrincipal)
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
                self.message = ('No fue posible confirmar la eliminación.' if kind == 'delete' else
                                'No fue posible confirmar el guardado.') + ' No se reintentó automáticamente.'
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
                if (not isinstance(result, self.result_type) or result.operation != kind
                        or result.expected_version != version or (key is not None and result.rule_uuid != key)
                        or result.write_status not in ('confirmed', 'not_sent', 'rejected', 'unconfirmed')):
                    failed(None)
                    return
                self.result = result
                self.message = self._result_message(kind, result)
                self.changed.emit()
                if current() and self.result is result:
                    self.completed.emit(result)
                if not current():
                    clear_stale()
            finally:
                self._delivering = False

        if kind == 'create':
            work = self._create_work(service, payload, session_generation)
        elif kind == 'delete':
            work = partial(service.delete, key, version, expected_generation=session_generation)
        else:
            work = partial(service.update, key, version, payload, expected_generation=session_generation)
        if not self._worker.start(work, ready, failed):
            clear_stale()
            self.changed.emit()
            return False
        self.changed.emit()
        return True
