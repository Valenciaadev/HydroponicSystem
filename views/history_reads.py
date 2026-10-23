"""Read-only History snapshots; workers never receive a QWidget or figure."""
import logging
from threading import Event

from PyQt5.QtCore import QTimer, Qt

from views.background import BackgroundCall
from config.logging_config import log_event


LOGGER = logging.getLogger("hydrobox.history_reads")


def read_history_snapshot(filter_name, query, aggregate, labels, months):
    rows = query(strict=True)
    if not isinstance(rows, (list, tuple)) or any(
        not isinstance(row, (list, tuple)) or len(row) != 7 for row in rows
    ):
        raise ValueError("Invalid history rows")
    # Freeze sequence containers in the READ worker, not at the PDF click.
    rows = tuple(tuple(row) for row in rows)
    values, ranges = (), ()
    if rows:
        values = aggregate(months, strict=True) if months else aggregate(strict=True)
        if not isinstance(values, (tuple, list)):
            raise ValueError("Invalid history aggregates")
        if filter_name == "Todo":
            if values and len(values) != 6:
                raise ValueError("Invalid history aggregate width")
            values = tuple(values)
        else:
            if any(not isinstance(row, (tuple, list)) or len(row) != 6 for row in values):
                raise ValueError("Invalid history aggregate rows")
            values = tuple(tuple(row) for row in values)
            if values:
                ranges = labels(months=months) if months else labels(weeks=True)
                if not isinstance(ranges, (list, tuple)) or len(ranges) != len(values):
                    raise ValueError("Invalid history labels")
                ranges = tuple(ranges)
    return {"filter": filter_name, "rows": rows, "values": values, "labels": ranges}


class HistoryReadLifecycle:
    def _init_history_reads(self, defer_load):
        self._defer_load = defer_load
        self._accept_reads = not defer_load
        self._read_generation = 0
        self._read_again = False
        self._read_again_automatic = False
        self._load_status = "idle"
        self._read_owner = None
        self._read_pdf_session = None
        self._history_graph_ready = False
        self._history_snapshot = None
        self._drawn_history_snapshot = None
        self._reader = BackgroundCall(self)
        self._reader.finished.connect(self._history_read_finished)
        self._read_cancelled = None
        self._api_history_timer = QTimer(self)
        self._api_history_timer.setSingleShot(True)
        self._api_history_timer.setInterval(60000)
        self._api_history_timer.timeout.connect(self._poll_api_history)
        self._refresh_timer = QTimer(self)
        self._refresh_timer.setSingleShot(True)
        self._refresh_timer.setInterval(300)
        self._refresh_timer.timeout.connect(self._do_refresh_history)

    def _history_user_id(self):
        if self._api_source is not None:
            return self._api_source.context()
        provider = getattr(self.parent_app, "get_authenticated_user_id", None)
        return provider() if callable(provider) else None

    def _clear_history_snapshot(self):
        self._cancel_history_graphs()
        # Active PDF owns its click-time snapshot independently of live READs.
        # Standalone compatibility retains its original cancellation policy.
        if self._pdf_process is None:
            self._invalidate_pdf_export()
        self.pdf_button.setText("Exportando…" if self._pdf_busy() else "Exportar PDF")
        self.all_data = []
        self.current_page = 0
        self.current_filter = None
        self._history_snapshot = None
        self._history_graph_ready = False
        self._drawn_history_snapshot = None
        self._read_owner = None
        self.pdf_button.setEnabled(False)
        self.pdf_button.setCursor(Qt.ForbiddenCursor)
        self.table.clearContents()
        self.table.setRowCount(0)
        self.table.hide()
        self.table_title.hide()
        self.empty_table_state.show()
        self.previous_button.hide()
        self.next_button.hide()
        self.graphics_container.hide()
        for axis in (self.ax1, self.ax1_orp, self.ax2, self.ax3):
            if axis is None:
                continue
            try:
                axis.clear()
            except Exception as error:
                log_event(LOGGER, logging.ERROR, "desktop.history.clear.failed",
                          component="history", operation="clear_snapshot",
                          exception_type=type(error).__name__, outcome="failed")

    def _history_notice(self, status, title, message):
        self._clear_history_snapshot()
        self._load_status = status
        self.empty_table_state.title_label.setText(title)
        self.empty_table_state.message_label.setText(message)
        self.graphics_empty_state.title_label.setText(title)
        self.graphics_empty_state.message_label.setText(message)
        self.graphics_empty_state.show()
        self.pdf_button.setToolTip(message)
        self.read_progress.setVisible(status == "loading")
        self.history_refresh_button.setText("Cargando…" if status == "loading" else "Actualizar")
        self.history_refresh_button.setEnabled(status != "loading")

    def load_history_async(self, force=False, *, automatic=False):
        if not self._accept_reads:
            return False
        try:
            if not automatic:
                self._invalidate_pdf_export()
            owner = self._history_user_id()
            filter_name = self.filter_combo.currentText().strip()
            if (not force and self._load_status == "ready" and self.current_filter == filter_name
                    and self._read_owner == owner and self._pdf_read_session_current()):
                return False
            self._api_history_timer.stop()
            if self._read_cancelled is not None:
                self._read_cancelled.set()
            keep_live = (self._api_source is not None and automatic and self._load_status == "ready"
                         and self._read_owner == owner and self.current_filter == filter_name)
            self._read_page = self.current_page if keep_live else 0
            self._read_generation += 1
            generation = self._read_generation
            self._reader.cancel_delivery()
            if keep_live:
                self._load_status = "loading"
                self.read_progress.show()
                self.history_refresh_button.setEnabled(False)
                self.pdf_button.setEnabled(False)
            else:
                self._history_notice("loading", "Cargando historial…", "Consultando mediciones y promedios del periodo seleccionado.")
            self._read_pdf_session = self._issued_pdf_session() if self._pdf_process is not None else None
            if self._reader.running:
                self._read_again = True
                self._read_again_automatic = automatic
                return False
            self._read_again = False
            # Capture plain adapter ports on Qt; no bound QWidget in the worker.
            if self._api_source is not None:
                source, cancelled = self._api_source, Event()
                self._read_cancelled = cancelled
                operation = lambda: source.history(filter_name, expected_generation=owner[0], cancelled=cancelled)
            else:
                query, aggregate, labels, months = self._history_read_ports(filter_name)
                operation = lambda: read_history_snapshot(filter_name, query, aggregate, labels, months)
            return self._reader.start(
                operation,
                lambda snapshot: self._apply_history_snapshot(snapshot, owner, generation),
                lambda error: self._history_read_failed(error, owner, generation),
            )
        except Exception as error:
            self._history_unavailable(error)
            self._schedule_api_history()
            return False

    def _schedule_api_history(self):
        if self._api_source is not None and self._accept_reads:
            self._api_history_timer.start()

    def _poll_api_history(self):
        if self._api_source is not None and self._accept_reads and not self._reader.running:
            self.load_history_async(force=True, automatic=True)

    def _history_context_current(self, owner, generation):
        return (self._accept_reads and generation == self._read_generation
                and owner == self._history_user_id() and self._pdf_read_session_current())

    def _apply_history_snapshot(self, snapshot, owner, generation):
        try:
            if not self._history_context_current(owner, generation):
                self._history_expired()
                return
            if snapshot["filter"] != self.filter_combo.currentText().strip():
                self._history_expired()
                return
            self.all_data = snapshot["rows"]
            self.current_filter = snapshot["filter"]
            self.current_page = min(self._read_page, max(0, (len(self.all_data) - 1) // self.records_per_page))
            self._history_snapshot = snapshot
            self._read_owner = owner
            self.show_page()
            self.empty_table_state.title_label.setText("No hay mediciones en este periodo")
            self.empty_table_state.message_label.setText("Los registros aparecerán aquí cuando HydroBox reciba datos para el filtro seleccionado.")
            values = snapshot["values"]
            graph_ready = bool(values) and (
                all(value is not None for value in values) if snapshot["filter"] == "Todo"
                else all(all(value is not None for value in row) for row in values)
            )
            if self._api_source is not None:
                cells = values if snapshot["filter"] == "Todo" else (v for row in values for v in row)
                graph_ready = any(value is not None for value in cells)
            self._history_graph_ready = graph_ready
            if graph_ready:
                self.update_graphs(self.all_data, snapshot=snapshot)
                if self.current_filter is None:
                    raise ValueError("History rendering failed")
            else:
                self.graphics_empty_state.title_label.setText("No hay mediciones para graficar")
                self.graphics_container.hide()
                self.graphics_empty_state.message_label.setText("No hay datos suficientes para graficar este periodo.")
                self.graphics_empty_state.show()
            self._load_status = "ready"
            self.read_progress.hide()
            self.pdf_button.setEnabled(bool(self.all_data) and graph_ready and not self._pdf_exporting)
            self.pdf_button.setCursor(Qt.PointingHandCursor if graph_ready else Qt.ForbiddenCursor)
            self.pdf_button.setToolTip("Exportar el periodo visible a PDF" if graph_ready else "No hay datos suficientes para exportar este periodo.")
        except Exception as error:
            self._history_unavailable(error)

    def _history_read_failed(self, error, owner, generation):
        try:
            if self._history_context_current(owner, generation):
                self._history_unavailable(error)
            else:
                self._history_expired()
        except Exception as context_error:
            self._history_unavailable(context_error)

    def _history_unavailable(self, error):
        log_event(LOGGER, logging.ERROR, "desktop.history.read.failed",
                  component="history", operation="read_snapshot",
                  exception_type=type(error).__name__, outcome="failed")
        message = ("Se reintentará automáticamente mientras Historial esté visible."
                   if self._api_source is not None else "Comprueba la conexión y pulsa Actualizar para reintentar.")
        self._history_notice("error", "No se pudo cargar el historial", message)

    def _history_expired(self):
        self._invalidate_pdf_export()
        self._read_generation += 1
        self._reader.cancel_delivery()
        self._read_again = False
        self._history_notice("idle", "Historial no disponible", "La sesión o la vista cambió. Actualiza el historial para continuar.")

    def _history_read_finished(self):
        self.history_refresh_button.setText("Actualizar")
        self.history_refresh_button.setEnabled(True)
        if self._read_again and self._accept_reads:
            self._read_again = False
            self.load_history_async(force=True, automatic=self._read_again_automatic)
        else:
            self._schedule_api_history()

    def _can_export_history_snapshot(self):
        try:
            return (self._accept_reads and self._load_status == "ready" and not self._reader.running
                    and self._history_graph_ready
                    and self._history_snapshot is not None
                    and self._pdf_read_session_current()
                    and self._read_owner == self._history_user_id()
                    and self.current_filter == self.filter_combo.currentText().strip())
        except Exception:
            return False

    def stop_reads(self):
        self._invalidate_pdf_export()
        self._accept_reads = False
        self._read_generation += 1
        self._read_again = False
        self._reader.cancel_delivery()
        if self._read_cancelled is not None:
            self._read_cancelled.set()
        self._api_history_timer.stop()
        self._refresh_timer.stop()
        self._refresh_pending = False
        self._history_notice("idle", "Historial no disponible", "Selecciona Historial para consultar el periodo actual.")

    def _stop_history_reads_safely(self):
        try:
            self.stop_reads()
        except Exception as error:
            log_event(LOGGER, logging.ERROR, "desktop.history.stop.failed",
                      component="history", operation="stop_reads",
                      exception_type=type(error).__name__, outcome="failed")

    def showEvent(self, event):
        self._accept_reads = True
        if self._defer_load and self._load_status == "idle":
            self.load_history_async(force=True)
        super().showEvent(event)

    def hideEvent(self, event):
        self._stop_history_reads_safely()
        super().hideEvent(event)

    def closeEvent(self, event):
        self._stop_history_reads_safely()
        super().closeEvent(event)
