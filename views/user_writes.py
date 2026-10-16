"""Accepted deactivation runs once outside Qt; the page owns presentation only."""
import logging

from config.logging_config import get_logger, log_event
from views.background import BackgroundCall


LOGGER = get_logger(__name__)
UNCONFIRMED = (
    "No se pudo confirmar la desactivación. Revisa la lista antes de volver a intentarlo. "
    "No se ha reintentado automáticamente."
)


def persist_user_deactivation(operation, target_id, public_error):
    # Only plain ports/ID/functions enter this worker, never a QWidget/session getter.
    try:
        return operation(target_id) is True, UNCONFIRMED
    except Exception as error:
        log_event(LOGGER, logging.ERROR, "desktop.users.deactivation.failed",
                  component="user_management", operation="deactivate",
                  exception_type=type(error).__name__, outcome="unconfirmed")
        return False, public_error(error, UNCONFIRMED)


class UserWriteLifecycle:
    def _init_user_writes(self):
        self._deactivation_writer = BackgroundCall(self)
        self._deactivation_writer.finished.connect(self._deactivation_finished)
        self._deactivation_request = None
        self._deactivation_refresh = None
        self._deactivation_pending = False

    def _show_deactivation_busy(self):
        self.all_users = []
        self._users_owner = None
        self._load_status = "loading"
        self.clear_user_list()
        self.load_notice.setText("Desactivando usuario… Cerrar el diálogo no cancela una operación aceptada.")
        self.load_notice.show()
        self.refresh_button.setText("Desactivando…")
        self.refresh_button.setEnabled(False)

    def _start_user_deactivation(self, interaction, target_id, operation, public_error):
        if self._deactivation_pending or self._deactivation_writer.running:
            return False
        if not interaction.current():
            interaction.expire()
            return False
        request = (interaction, target_id)
        self._deactivation_request = request
        self._deactivation_refresh = None
        self._deactivation_pending = True
        self._load_again = False
        self._reader.cancel_delivery()
        self._show_deactivation_busy()
        try:
            # Dispatch is acceptance even if the pool has not started the callable.
            accepted = self._deactivation_writer.start(
                lambda: persist_user_deactivation(operation, target_id, public_error),
                lambda result: self._deactivation_completed(request, result),
                lambda error: self._deactivation_failed(request, error),
            )
            if not accepted:
                self._deactivation_completed(request, (False, UNCONFIRMED))
                self._deactivation_finished()
            return accepted
        except Exception as error:
            self._deactivation_failed(request, error)
            self._deactivation_finished()
            return False

    def _deactivation_completed(self, request, result):
        if self._deactivation_request is not request:
            return
        interaction, target_id = request
        confirmed, message = result
        if interaction.current():
            self._deactivation_refresh = (interaction, confirmed, message)
            # The existing signal may request a READ. Keep it gated until finished.
            if confirmed:
                interaction.root.user_deleted.emit()
        else:
            self._deactivation_refresh = None
        interaction.cancel()

    def _deactivation_failed(self, request, error):
        log_event(LOGGER, logging.ERROR, "desktop.users.deactivation.failed",
                  component="user_management", operation="dispatch_or_delivery",
                  exception_type=type(error).__name__, outcome="unconfirmed")
        self._deactivation_completed(request, (False, UNCONFIRMED))

    def _deactivation_finished(self):
        if self._deactivation_writer.running:
            return
        self._deactivation_request = None
        self._load_again = False
        if self._accept_reads:
            self.load_data_async()  # Reconcile even ambiguity, never retry the WRITE.
        else:
            self._deactivation_pending = False
            self._deactivation_refresh = None

    def _deactivation_read_completed(self, *, failed=False):
        if not self._deactivation_pending or self._deactivation_request is not None:
            return
        result = self._deactivation_refresh
        self._deactivation_refresh = None
        self._deactivation_pending = False
        if result is None:
            return
        interaction, confirmed, message = result
        if not interaction.page_current():
            return
        if confirmed:
            message = "Desactivación confirmada."
        if failed:
            message += " No se pudo actualizar la lista. Pulsa Actualizar para consultar su estado."
        self.load_notice.setText(message)
        self.load_notice.show()
