"""Application-owned account/profile work on the one existing human API session.

No Main wiring, Core fallback, new executor or persisted credentials. The root
must retain this owner and await busy before logout/exit. Views detach delivery.
"""
from PyQt5.QtCore import QCoreApplication, QObject, pyqtSignal

from services.api_account_attempt import APIAccountAttempt, APIAccountOutcome
from services.api_accounts import APIAccount, APIAccounts, APIAccountWriteResult
from services.api_client import APIError, APIPrincipal
from services.api_monitoring import APIPage
from views.background import BackgroundCall


class APIAccountController(QObject):
    changed = pyqtSignal()
    completed = pyqtSignal(object)  # APIAccountOutcome: WRITE status + separate READ.

    def __init__(self, session):
        application = QCoreApplication.instance()
        if application is None:
            raise RuntimeError('APIAccountController requires a Qt application owner.')
        super().__init__(application)
        self.session, self.service = session, APIAccounts(session)
        self.intent = self.outcome = self._attempt = None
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

    def can_submit(self, operation):
        if operation not in (*APIAccountAttempt.READS, *APIAccountAttempt.WRITES):
            return False
        principal = self.session.principal
        own = operation in ('profile_read', 'profile', 'password')
        scope = ('profile:' if own else 'user:') + ('read' if operation in APIAccountAttempt.READS else 'write')
        return (not self.busy and not self.closing and isinstance(principal, APIPrincipal)
                and (own or principal.role_key == 'administrator')
                and scope in principal.scopes
                and self.service._current(self.session.generation)
                and self.service.config.site_key in principal.site_keys)

    def discard_presentation(self):
        self._generation += 1
        if self._attempt is not None:
            self._attempt.cancel()  # Frees queued secrets, never interrupts started work.
        self.intent = self.outcome = None
        self.message = ''
        self.changed.emit()

    def close_admission(self):
        if not self._closing:
            self._closing = True
            self.discard_presentation()

    def request_accounts(self, **query):
        return self._request('accounts', query=query)

    def request_account(self, user_uuid):
        return self._request('account', user_uuid)

    def request_profile(self):
        return self._request('profile_read')

    def request_create(self, values):
        return self._request('create', values=values)

    def request_update(self, user_uuid, version, patch):
        return self._request('update', user_uuid, version, patch)

    def request_deactivate(self, user_uuid, version):
        return self._request('deactivate', user_uuid, version)

    def request_reset_password(self, user_uuid, version, values):
        return self._request('reset', user_uuid, version, values)

    def request_update_profile(self, user_uuid, version, patch):
        return self._request('profile', user_uuid, version, patch)

    def request_change_password(self, user_uuid, version, values):
        return self._request('password', user_uuid, version, values)

    def _request(self, operation, key=None, version=None, values=None, query=None):
        if not self.can_submit(operation):
            return False
        service, session = self.service, self.session
        session_generation = session.generation
        actor = session.principal
        if not isinstance(actor, APIPrincipal) or not service._current(session_generation):
            return False
        actor_uuid = actor.principal_uuid
        try:
            attempt = APIAccountAttempt(service, session_generation, operation, key, version, values, query)
        except (APIError, TypeError, ValueError):
            return False
        self._generation += 1
        generation = self._generation
        self._attempt, self.intent = attempt, attempt.intent
        self.outcome = None
        self.message = 'Consultando…' if operation in APIAccountAttempt.READS else 'Guardando…'

        def current(outcome=None):
            if self.closing or generation != self._generation:
                return False
            actor = session.principal
            if service._current(session_generation):
                return isinstance(actor, APIPrincipal) and actor.principal_uuid == actor_uuid
            # Own password intentionally detaches exactly its generation. Deliver
            # only a credential-free relogin result, never to a subsequent login.
            return (isinstance(outcome, APIAccountOutcome) and isinstance(outcome.result, APIAccountWriteResult)
                    and outcome.result.reauthentication_required and operation == 'password'
                    and outcome.current is None and outcome.result.registered is None
                    and actor is None and session.generation == session_generation + 1
                    and outcome.session_generation == session.generation
                    and session.api is service.client and session.api.config == service.config)

        def clear_stale():
            if generation == self._generation:
                self.intent = self.outcome = None
                self.message = ''

        def ready(outcome):
            self._delivering = True
            try:
                self._attempt = None
                if not isinstance(outcome, APIAccountOutcome) or not current(outcome):
                    clear_stale()
                    return
                result = outcome.result
                if ((outcome.current is not None and not isinstance(outcome.current, (APIAccount, APIPage)))
                        or result is not None and (
                            not isinstance(result, APIAccountWriteResult)
                            or result.operation != attempt.intent.operation
                            or result.expected_version != attempt.intent.expected_version
                            or operation != 'create' and result.user_uuid != attempt.intent.user_uuid
                            or result.write_status not in ('confirmed', 'rejected', 'not_sent', 'unconfirmed'))):
                    clear_stale()
                    return
                self.outcome = outcome
                if result is None:
                    self.message = ('No se pudo completar la consulta o confirmar el cambio. No se reintentó.'
                                    if outcome.read_error else '')
                elif result.reauthentication_required:
                    self.message = ('Contraseña cambiada. Inicia sesión de nuevo.' if result.write_status == 'confirmed'
                                    else 'No se pudo confirmar el cambio de contraseña. Inicia sesión de nuevo; no se reintentó.')
                else:
                    self.message = {
                        'confirmed': 'Cambio guardado.',
                        'rejected': 'La API rechazó el cambio; se consultó el estado actual. No se sobrescribió.',
                        'not_sent': 'El cambio no se envió.',
                        'unconfirmed': 'No se pudo confirmar el cambio. No se reintentó automáticamente.',
                    }[result.write_status]
                    if outcome.read_error:
                        self.message += ' No se pudo actualizar la consulta.'
                self.changed.emit()
                if current(outcome) and self.outcome is outcome:
                    self.completed.emit(outcome)
                if not current(outcome):
                    clear_stale()
            finally:
                self._delivering = False

        def failed(_error):
            # The attempt returns only bounded public diagnostics, but retain a
            # safe failure path for the shared worker without exposing exceptions.
            ready(APIAccountOutcome(None, None, 'unavailable', session.generation))

        if not self._worker.start(attempt.run, ready, failed):
            attempt.cancel()
            self._attempt = None
            clear_stale()
            return False
        self.changed.emit()
        return True
