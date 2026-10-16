"""Accepted crop writes run once off Qt; page lifetime owns only presentation."""
import logging

from config.logging_config import get_logger, log_event
from views.background import BackgroundCall


LOGGER = get_logger(__name__)


def persist_crop_selection(operation, crop_id):
    """Capture only the adapter and ID, never a QWidget or mutable actor."""
    try:
        return operation(crop_id) is True
    except Exception as error:
        log_event(LOGGER, logging.ERROR, 'desktop.crop.selection.failed',
                  component='crop_management_view', operation='selection',
                  exception_type=type(error).__name__, outcome='unconfirmed')
        return False


class CropWriteLifecycle:
    def _init_crop_writes(self):
        self._selection_writer = BackgroundCall(self)
        self._selection_writer.finished.connect(self._crop_write_finished)

    def _start_crop_write(self, crop_id, context, operation):
        if self._selection_writer.running:
            return False
        if not self._read_owner_matches(context[0]) or context[1] != self._selection_epoch:
            if context[1] == self._selection_epoch:
                self._selection_pending = False
                self._loaded_crops = self._range_snapshots = None
                self._catalog_status = 'idle'
                self._clear_catalog()
                self.selection_notice.setText('La sesión cambió o no está disponible. Pulsa Actualizar antes de volver a elegir.')
                self.selection_notice.show()
                self.refresh_button.setEnabled(True)
                self.select_crop_button.setEnabled(True)
                self.update_button_text()
            return False
        self._selection_pending = True
        self._selection_refresh = None
        self._catalog_again = False
        self._reader.cancel_delivery()
        self.refresh_button.setEnabled(False)
        self.select_crop_button.setEnabled(False)
        self.update_button_text()
        try:
            # Dispatch is acceptance, not cancellation-capable transaction start.
            return self._selection_writer.start(
                lambda: persist_crop_selection(operation, crop_id),
                lambda confirmed: self._crop_write_completed(crop_id, context, confirmed),
                lambda error: self._crop_write_failed(crop_id, context, error),
            )
        except Exception as error:
            self._crop_write_failed(crop_id, context, error)
            self._crop_write_finished()
            return False

    def _crop_write_completed(self, crop_id, context, confirmed):
        if self._read_owner_matches(context[0]) and context[1] == self._selection_epoch:
            self._selection_refresh = (crop_id, confirmed, *context)
        else:
            self._selection_pending = False
            self._selection_refresh = None
            self._loaded_crops = self._range_snapshots = None
            self._catalog_status = 'idle'
            self._clear_catalog()

    def _crop_write_failed(self, crop_id, context, error):
        log_event(LOGGER, logging.ERROR, 'desktop.crop.selection.failed',
                  component='crop_management_view', operation='selection',
                  exception_type=type(error).__name__, outcome='unconfirmed')
        self._crop_write_completed(crop_id, context, False)

    def _crop_write_finished(self):
        if not self._selection_writer.running and self._accept_reads:
            # Reconcile even an ambiguous write, never retry the mutation.
            self.load_crops_async()
