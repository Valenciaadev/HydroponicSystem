"""Accepted paused Automation writes; services retain persistence/domain rules."""
from dataclasses import dataclass, field
from datetime import date, datetime, time
from decimal import Decimal
from uuid import UUID

from views.background import BackgroundCall
from views.rule_errors import RuleInteractionExpired, public_rule_error, report_rule_failure


UNCONFIRMED = (
    "No se pudo confirmar la copia. Actualiza la lista antes de volver a intentarlo; "
    "no se ha reintentado automáticamente."
)
CREATE_UNCONFIRMED = (
    "No se pudo confirmar la creación. Actualiza la lista antes de volver a intentarlo; "
    "no se ha reintentado automáticamente."
)


def _plain_value(value):
    if value is None or type(value) in (str, int, bool, float, Decimal, date, datetime, time):
        return value
    if isinstance(value, (list, tuple)):
        return tuple(_plain_value(item) for item in value)
    raise TypeError("Unsupported rule snapshot value")


@dataclass(frozen=True)
class AutomationCreateSnapshot:
    fields: tuple = field(repr=False)

    @classmethod
    def capture(cls, definition):
        if not all(type(key) is str for key in definition):
            raise TypeError("Unsupported rule snapshot key")
        # This worker slice is only the new editor's already-paused creation.
        if definition.get("enabled", False) is not False:
            raise ValueError("Unsupported enabled creation snapshot")
        return cls(tuple((key, _plain_value(value)) for key, value in definition.items()))


def _paused_automation(result):
    if not isinstance(result, dict):
        return False
    rule_uuid, enabled = result.get("rule_uuid"), result.get("is_enabled")
    return (isinstance(rule_uuid, str) and str(UUID(rule_uuid)) == rule_uuid.lower()
            and (enabled is False or type(enabled) is int and enabled == 0)
            and "next_run_at" in result and result["next_run_at"] is None)


def create_automation(operation, snapshot):
    try:
        result = operation(**dict(snapshot.fields))
        return _paused_automation(result), CREATE_UNCONFIRMED
    except Exception as error:
        report_rule_failure(error, "automation", "create")
        return False, public_rule_error(error, "automation", "create")


def duplicate_automation(operation, source_uuid):
    try:
        result = operation(source_uuid)
        confirmed = False
        if isinstance(result, dict):
            copied_uuid = result.get("rule_uuid")
            confirmed = (_paused_automation(result)
                         and UUID(copied_uuid) != UUID(source_uuid))
        return confirmed, UNCONFIRMED
    except Exception as error:
        report_rule_failure(error, "automation", "duplicate")
        return False, public_rule_error(error, "automation", "duplicate")


class RuleWriteLifecycle:
    def _init_rule_writes(self):
        self._rule_writer = BackgroundCall(self)
        self._rule_writer.finished.connect(self._rule_write_finished)
        self._rule_write_request = None
        self._rule_write_result = None
        self._rule_write_pending = False

    def _pending_rule_write(self):
        self._pending_rules(loading=True)
        verb = "Creando" if self._rule_write_request[1] == "create" else "Duplicando"
        self.refresh_button.setText(f"{verb}…")
        self._show_notice(f"{verb} automatización… Cerrar la vista no cancela una operación aceptada.")

    def _start_rule_duplicate(self, operation, source_uuid):
        return self._start_rule_write("duplicate", lambda: duplicate_automation(operation, source_uuid))

    def _start_rule_creation(self, operation, snapshot):
        return self._start_rule_write("create", lambda: create_automation(operation, snapshot))

    def _start_rule_write(self, kind, operation):
        if self._rule_write_pending or self._rule_writer.running:
            return False
        self._require_rule_context()
        request = (self._interaction_context, kind)
        self._rule_write_request = request
        self._rule_write_pending = True
        self._rule_write_result = None
        self._invalidate_rule_reads()
        self._pending_rule_write()
        try:
            accepted = self._rule_writer.start(
                operation,
                lambda result: self._rule_write_completed(request, result),
                lambda error: self._rule_write_failed(request, error),
            )
            if not accepted:
                self._rule_write_completed(request, (False, self._unconfirmed(kind)))
                self._rule_write_finished()
            return accepted
        except Exception as error:
            self._rule_write_failed(request, error)
            self._rule_write_finished()
            return False

    def _rule_write_context_current(self, context):
        try:
            self._require_rule_context(context)
            return True
        except RuleInteractionExpired:
            return False

    def _rule_write_completed(self, request, result):
        if self._rule_write_request is request and self._rule_write_context_current(request[0]):
            self._rule_write_result = (request[0], request[1], result)

    def _rule_write_failed(self, request, error):
        report_rule_failure(error, "automation", request[1] + "_delivery")
        self._rule_write_completed(request, (False, self._unconfirmed(request[1])))

    @staticmethod
    def _unconfirmed(kind):
        return CREATE_UNCONFIRMED if kind == "create" else UNCONFIRMED

    def _rule_write_finished(self):
        if self._rule_writer.running:
            return
        self._rule_write_request = None
        self._read_again = False
        if self._accept_reads:
            try:
                self.refresh_async()  # READ reconciliation, never replay the WRITE.
            except Exception as error:
                self._failed_rules(error)
                self._rule_write_read_completed(failed=True)
        else:
            self._rule_write_pending = False
            self._rule_write_result = None

    def _rule_write_read_completed(self, *, failed=False):
        if not self._rule_write_pending or self._rule_write_request is not None:
            return
        pending = self._rule_write_result
        self._rule_write_result = None
        self._rule_write_pending = False
        if pending is None or not self._rule_write_context_current(pending[0]):
            return
        confirmed, message = pending[2]
        if confirmed:
            message = "Creación confirmada como pausada." if pending[1] == "create" else "Copia confirmada como pausada."
        if failed:
            message += " No se pudo actualizar la lista. Pulsa Actualizar para consultar su estado."
        self._show_notice(message, error=not confirmed or failed)
