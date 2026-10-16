"""One accepted duplicate per page; services retain all persistence/domain rules."""
from uuid import UUID

from views.background import BackgroundCall
from views.rule_errors import RuleInteractionExpired, public_rule_error, report_rule_failure


UNCONFIRMED = (
    "No se pudo confirmar la copia. Actualiza la lista antes de volver a intentarlo; "
    "no se ha reintentado automáticamente."
)


def duplicate_automation(operation, source_uuid):
    try:
        result = operation(source_uuid)
        confirmed = False
        if isinstance(result, dict):
            copied_uuid = result.get("rule_uuid")
            enabled = result.get("is_enabled")
            confirmed = (isinstance(copied_uuid, str) and copied_uuid != source_uuid
                         and str(UUID(copied_uuid)) == copied_uuid.lower()
                         and UUID(copied_uuid) != UUID(source_uuid)
                         and (enabled is False or type(enabled) is int and enabled == 0)
                         and "next_run_at" in result and result["next_run_at"] is None)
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

    def _pending_duplicate(self):
        self._pending_rules(loading=True)
        self.refresh_button.setText("Duplicando…")
        self._show_notice("Duplicando automatización… Cerrar la vista no cancela una operación aceptada.")

    def _start_rule_duplicate(self, operation, source_uuid):
        if self._rule_write_pending or self._rule_writer.running:
            return False
        self._require_rule_context()
        request = (self._interaction_context,)
        self._rule_write_request = request
        self._rule_write_pending = True
        self._rule_write_result = None
        self._invalidate_rule_reads()
        self._pending_duplicate()
        try:
            accepted = self._rule_writer.start(
                lambda: duplicate_automation(operation, source_uuid),
                lambda result: self._rule_write_completed(request, result),
                lambda error: self._rule_write_failed(request, error),
            )
            if not accepted:
                self._rule_write_completed(request, (False, UNCONFIRMED))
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
            self._rule_write_result = (request[0], result)

    def _rule_write_failed(self, request, error):
        report_rule_failure(error, "automation", "duplicate_delivery")
        self._rule_write_completed(request, (False, UNCONFIRMED))

    def _rule_write_finished(self):
        if self._rule_writer.running:
            return
        self._rule_write_request = None
        self._read_again = False
        if self._accept_reads:
            try:
                self.refresh_async()  # READ reconciliation, never another duplicate.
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
        confirmed, message = pending[1]
        if confirmed:
            message = "Copia confirmada como pausada."
        if failed:
            message += " No se pudo actualizar la lista. Pulsa Actualizar para consultar su estado."
        self._show_notice(message, error=not confirmed or failed)
