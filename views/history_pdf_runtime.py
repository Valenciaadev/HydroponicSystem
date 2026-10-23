"""Active History UI binding to the process-owned PDF coordinator (DEC-084)."""
from datetime import datetime

from PyQt5 import sip
from PyQt5.QtCore import Qt

from controllers.history_pdf_controller import HistoryPDFController
from views.history_pdf_job import PDFExportRequest


class HistoryPDFRuntime:
    def _init_process_pdf(self, defer_load):
        candidate = getattr(self.parent_app, "history_pdf_controller", None) if defer_load else None
        self._pdf_process = candidate if isinstance(candidate, HistoryPDFController) else None
        self._pdf_context = self._pdf_source = self._pdf_session = self._pdf_lease = None
        self._pdf_api_context = None
        self._pdf_dialog_open = False
        self._pdf_exporting = bool(self._pdf_process and self._pdf_process.state.busy)
        if self._pdf_process is None:
            return False
        self._pdf_process.state_changed.connect(self._process_pdf_state)
        self._pdf_process.ready.connect(self._process_pdf_ready)
        self._pdf_process.finished.connect(self._process_pdf_finished)
        return True

    def _pdf_busy(self):
        if self._pdf_process is not None:
            return self._pdf_process.state.busy or self._pdf_dialog_open
        return self._pdf_reader.running

    def _issued_pdf_session(self):
        try:
            return self.parent_app.get_authenticated_session_token()
        except Exception:
            return None

    def _pdf_read_session_current(self):
        if self._pdf_process is None:
            return True  # Standalone compatibility has no issued process session.
        return (self._read_pdf_session is not None
                and self._read_pdf_session is self._issued_pdf_session())

    def _process_pdf_current(self, context):
        try:
            return (not sip.isdeleted(self) and context is not None and context is self._pdf_context
                    and self._accept_reads and self._pdf_source is not None
                    and self._pdf_session is not None
                    and self._pdf_session is self._issued_pdf_session()
                    and (self._api_source is None or self._pdf_api_context == self._api_source.context())
                    and context.filter_name == self._pdf_source["filter"]
                    and context.filter_name == self.filter_combo.currentText().strip())
        except Exception:
            return False

    def _invalidate_process_pdf(self):
        context, self._pdf_context = self._pdf_context, None
        self._pdf_source = self._pdf_session = None
        self._pdf_api_context = None
        self._pdf_process.invalidate(context)
        # The process, NOT the page, retains selector/job/delivery until join.
        self._pdf_exporting = self._pdf_process.state.busy

    def _sync_process_pdf_button(self):
        self._pdf_exporting = self._pdf_process.state.busy or self._pdf_dialog_open
        if not hasattr(self, "pdf_button") or not getattr(self, "_accept_reads", False):
            return
        enabled = (not self._pdf_exporting and not self._pdf_process.state.closing
                   and bool(self.all_data) and self._can_export_history_snapshot())
        self.pdf_button.setText("Exportando…" if self._pdf_exporting else "Exportar PDF")
        self.pdf_button.setEnabled(enabled)
        self.pdf_button.setCursor(Qt.PointingHandCursor if enabled else Qt.ForbiddenCursor)

    def _process_pdf_state(self, state):
        if not state.busy and self._pdf_lease is not None:
            self._pdf_lease = None
            self._invalidate_process_pdf()  # Drop the old snapshot after actual join/delivery.
        self._sync_process_pdf_button()

    def _export_process_pdf(self):
        controller = self._pdf_process
        if self._pdf_busy() or controller.state.closing:
            return
        if not self._can_export_history_snapshot() or not self.pdf_button.isEnabled():
            self._history_expired()
            return
        source, session = self._history_snapshot, self._read_pdf_session
        year = datetime.now().year
        context = controller.bind_context(session, self, self._read_generation, self.current_filter)
        self._pdf_context, self._pdf_source, self._pdf_session = context, source, session
        self._pdf_api_context = self._read_owner if self._api_source is not None else None
        if not self._process_pdf_current(context):
            self._invalidate_process_pdf()
            return
        # Reserve BEFORE entering the selector's nested event loop.
        lease = controller.reserve(context)
        if lease is None:
            self._invalidate_process_pdf()
            return
        self._pdf_lease = lease
        self._pdf_dialog_open = True
        try:
            if not self._process_pdf_current(context) or not controller.reservation_current(lease, context):
                return
            destination = self._choose_pdf_destination()
            if (not destination or not self._process_pdf_current(context)
                    or not controller.reservation_current(lease, context)):
                return
            # READ already froze these containers in its worker; no row scan on Qt.
            request = PDFExportRequest(source["rows"], source["filter"], source["values"],
                                       source["labels"], year, destination)
            controller.submit(lease, context, request)
        except Exception:
            if self._process_pdf_current(context) and controller.reservation_current(lease, context):
                self._present_process_pdf(self._show_pdf_error, lease)
        finally:
            controller.release(lease)  # No-op when a real job/delivery owns it.
            if not sip.isdeleted(self):
                self._pdf_dialog_open = False
                self._sync_process_pdf_button()

    def _process_pdf_ready(self, lease):
        if lease is not self._pdf_lease:
            return
        context = self._pdf_context
        if self._process_pdf_current(context):
            self._pdf_process.admit(lease, context)
        else:
            self._pdf_process.invalidate(context)

    def _process_pdf_finished(self, lease, result):
        context = self._pdf_context
        if (lease is not self._pdf_lease or not self._process_pdf_current(context)
                or not self._pdf_process.can_present(lease, context)):
            return
        if result.saved:
            if result.cleanup_failed or result.diagnostic_failed:
                self._present_process_pdf(self._show_pdf_saved_warning, lease)
        elif not result.cancelled or result.cleanup_failed:
            self._present_process_pdf(self._show_pdf_error, lease)
        # No widget update after a modal: it may retire/delete Home or log out.
        # The controller emits idle only AFTER delivery returns and join is real.

    def _present_process_pdf(self, present, lease):
        controller = self._pdf_process
        try:
            present()
        except Exception:
            # A modal may lose its QObject parent in its nested event loop.
            # Retain only a counter in the process, never raw exception/path.
            controller.presentation_failed(lease)
