"""Cooperative Qt-owned History drawing; never send widgets to workers."""
import logging
from dataclasses import dataclass

from PyQt5.QtCore import QTimer
from PyQt5 import sip
from matplotlib import rc_context

from config.logging_config import log_event


LOGGER = logging.getLogger('hydrobox.history_graphs')


@dataclass(eq=False)
class _GraphRequest:
    snapshot: dict
    owner: object
    generation: int
    stage: int = 0


class HistoryGraphLifecycle:
    def _init_history_graphs(self):
        self._graph_request = None
        self._graph_in_step = False
        self._graph_timer = QTimer(self)
        self._graph_timer.setSingleShot(True)
        self._graph_timer.setInterval(1)
        self._graph_timer.timeout.connect(self._step_history_graphs)

    def _cancel_history_graphs(self):
        if not sip.isdeleted(self._graph_timer):
            self._graph_timer.stop()
        self._graph_request = None

    def _queue_history_graphs(self, snapshot):
        if self.content_frames['Datos con gráficas'].isHidden() or not self._accept_reads:
            return
        if snapshot is None or snapshot is not self._history_snapshot:
            self._history_expired()
            return
        if snapshot is self._drawn_history_snapshot:
            return
        pending = self._graph_request
        if pending is not None and pending.snapshot is snapshot:
            return  # Reentrant opening/delivery cannot duplicate this work.
        self._cancel_history_graphs()
        self._graph_request = _GraphRequest(snapshot, self._read_owner, self._read_generation)
        self.graphics_container.hide()
        self.graphics_empty_state.title_label.setText('Preparando gráficas…')
        self.graphics_empty_state.message_label.setText('Dibujando los promedios del periodo seleccionado.')
        self.graphics_empty_state.show()
        if not self._graph_in_step:
            self._graph_timer.start()

    def _graph_context_current(self, request):
        return (request is self._graph_request
                and request.snapshot is self._history_snapshot
                and self._history_context_current(request.owner, request.generation)
                and request.snapshot['filter'] == self.current_filter
                and self.current_filter == self.filter_combo.currentText().strip())

    def _accept_history_graph_step(self, request):
        if request is not self._graph_request or sip.isdeleted(self):
            return False
        if not self._graph_context_current(request):
            self._history_expired()
            return False
        if self.content_frames['Datos con gráficas'].isHidden():
            self._cancel_history_graphs()
            return False  # Collapse preserves READ/PDF, not partial draw cache.
        return True

    def _step_history_graphs(self):
        request = self._graph_request
        if request is None or self._graph_in_step or sip.isdeleted(self):
            return
        self._graph_in_step = True
        try:
            if not self._accept_history_graph_step(request):
                return
            with rc_context(self._history_chart_style()):
                if request.stage == 0:
                    self._ensure_history_canvases()
                    self._prepare_history_graphs(request.snapshot)
                else:
                    (self.canvas1, self.canvas2, self.canvas3)[request.stage - 1].draw()
            # A draw/plugin may have run nested events or changed the session.
            if not self._accept_history_graph_step(request):
                return
            request.stage += 1
            if request.stage == 4:
                self.graphics_empty_state.hide()
                if not self._accept_history_graph_step(request):
                    return
                self.graphics_container.show()
                if not self._accept_history_graph_step(request):
                    return
                self._drawn_history_snapshot = request.snapshot
                self._graph_request = None
        except Exception as error:
            # Do not let an old draw invalidate a replacement READ/request.
            if request is self._graph_request:
                self._cancel_history_graphs()
                # Revoke export/data/cache before potentially failing presentation.
                self._history_snapshot = self._drawn_history_snapshot = None
                self._history_graph_ready = False
                self.current_filter = None
                self.all_data = []
                self._load_status = 'error'
                try:
                    if sip.isdeleted(self):
                        return
                    self.pdf_button.setEnabled(False)
                    self.graphics_container.hide()
                    self._history_unavailable(error)
                except Exception as presentation_error:
                    # The Qt timeout boundary must contain even cleanup faults.
                    log_event(LOGGER, logging.ERROR, 'desktop.history.graphs.cleanup.failed',
                              component='history', operation='draw_graphs',
                              exception_type=type(presentation_error).__name__, outcome='failed')
        finally:
            self._graph_in_step = False
            if sip.isdeleted(self):
                self._graph_request = None
            elif self._graph_request is not None:
                self._graph_timer.start()
