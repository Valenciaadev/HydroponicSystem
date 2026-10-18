"""Application-owned runtime: the only active control owner and quit barrier."""
import logging

from PyQt5.QtCore import QEventLoop, QObject, QTimer, Qt, pyqtSignal, pyqtSlot
from PyQt5.QtWidgets import QApplication, QDialog, QLabel, QPushButton, QVBoxLayout

from config.logging_config import get_logger, log_event
from controllers.control_controller import ControlController
from controllers.history_pdf_controller import HistoryPDFController
from models.repositories.actuator_repository import ActuatorRepository
from services.control_executor import ControlExecutor
from services.control_ports_factory import CoreControlPortsFactory
from views.ui_components import configure_modal_window
from views.history_pdf_export import compute_history_pdf


LOGGER = get_logger(__name__)


class ShutdownWaitDialog(QDialog):
    """No abort/timeout: DEC-082/083 require the owner and READ to finish."""
    close_requested = pyqtSignal()

    def __init__(self):
        super().__init__()
        configure_modal_window(self)
        self.setWindowModality(Qt.ApplicationModal)
        self.setWindowTitle("Cerrando HydroBox")
        self.setMinimumWidth(440)
        self.setMaximumWidth(560)
        self.finished_waiting = False
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        title = QLabel("Cerrando HydroBox de forma ordenada")
        title.setAlignment(Qt.AlignCenter)
        title.setWordWrap(True)
        root.addWidget(title)
        self.message = QLabel("Espera mientras termina la operación iniciada y se solicitan los seis apagados.")
        self.message.setWordWrap(True)
        root.addWidget(self.message)
        self.close_button = QPushButton("Cerrar")
        self.close_button.setProperty("variant", "outline")
        self.close_button.hide()
        root.addWidget(self.close_button, alignment=Qt.AlignRight)

    def reject(self):
        if self.finished_waiting:
            self.close_requested.emit()

    def closeEvent(self, event):
        if self.finished_waiting:
            self.close_requested.emit()
            event.ignore()
        else:
            event.ignore()


class ApplicationControlRuntime(QObject):
    """Retained by Main until owner join AND the last reconciliation READ.

    Factories are explicit inert worker factories, never an existing gateway or
    application/view/connection closure. Default production transport is disabled.
    """
    shutdown_ready = pyqtSignal(object)

    def __init__(self, window, *, development, ports_factory=None,
                 repository_factory=ActuatorRepository):
        super().__init__(window)
        self.window = window
        self.repository_factory = repository_factory
        self.controller = ControlController(
            ControlExecutor(CoreControlPortsFactory(development) if ports_factory is None else ports_factory),
            repository_factory, development=development, parent=self,
        )
        # Separate worker, never on the control/alerts executor. Outlives Home.
        self.pdf = HistoryPDFController(self._pdf_session, compute_history_pdf, parent=self)
        self.wait_dialog = None
        self.exit_result = None
        self._quitting = False
        self._exit_presented = False
        self._exit_starting = False
        self._inserted_id = None
        self._telemetry_errors = None
        self.controller.telemetry_changed.connect(self._telemetry)
        self.controller.bridge.telemetry_changed.connect(self._telemetry_status)
        self.controller.state_changed.connect(self._state)
        self.controller.shutdown_ready.connect(self._closed)
        self.window.alert_controller.state_changed.connect(self._alerts_state)
        self.window.alert_controller.shutdown_ready.connect(self._alerts_closed)
        self.pdf.state_changed.connect(self._pdf_state)
        self.pdf.shutdown_ready.connect(self._pdf_closed)
        app = QApplication.instance()
        app.setQuitOnLastWindowClosed(False)
        self.controller.start()  # factory/start/subscribe/recovery happen in owner

    @property
    def closed(self):
        return (self.controller.state.closed and self.window.alert_controller.state.closed
                and self.pdf.state.closed)

    def _pdf_session(self):
        state = self.controller.state
        return None if state.closing else state.session

    def wait_for_shutdown(self):
        if self.closed:
            return
        wait = QEventLoop()
        self.shutdown_ready.connect(wait.quit)
        try:
            if not self.closed:
                wait.exec_()
        finally:
            self.shutdown_ready.disconnect(wait.quit)

    @pyqtSlot(object)
    def _alerts_state(self, state):
        self._waiting_components()

    @pyqtSlot(object)
    def _pdf_state(self, state):
        self._waiting_components()

    def _waiting_components(self):
        if self.wait_dialog is None or self.closed or not self.controller.state.closed:
            return
        pending = []
        if not self.window.alert_controller.state.closed:
            pending.append("el guardado de avisos")
        if not self.pdf.state.closed:
            pending.append("el selector, guardado, limpieza y diagnóstico del PDF")
        self.wait_dialog.message.setText(
            "Esperando a que termine " + " y ".join(pending) + ". No cierres el proceso.")

    @pyqtSlot(object)
    def _pdf_closed(self, result):
        self._complete_exit()

    @pyqtSlot(object)
    def _alerts_closed(self, result):
        self._complete_exit()

    def activate(self, actor_id, role_key):
        self.pdf.invalidate_current()
        self._inserted_id = None
        return self.controller.activate_session(actor_id, role_key)

    @pyqtSlot(object)
    def _telemetry(self, update):
        session = update.session
        if session is not self.controller.state.session or self.controller.state.closing:
            return
        inserted = update.delivery.state.latest_inserted
        if inserted is None or inserted.request_id == self._inserted_id:
            return
        self._inserted_id = inserted.request_id
        snapshot = inserted.snapshot
        if snapshot is None:
            return
        payload = dict(snapshot.payload()["readings"])
        payload.update(timestamp=snapshot.captured_at.isoformat(), event_uuid=snapshot.event_uuid,
                       source_key="edge", source_record_key=snapshot.source_record_key)
        # Coalesced presentation only; all admitted snapshots were attempted by
        # the owner. No reinsertion and no fictional per-frame signal guarantee.
        self.window.edge_telemetry_received.emit(payload)
        if session is self.controller.state.session and not self.controller.state.closing:
            self.window.edge_measurement_saved.emit({"event_uuid": snapshot.event_uuid,
                                                      "measurement_batch_id": inserted.measurement_batch_id})

    @pyqtSlot(object)
    def _telemetry_status(self, delivery):
        value = delivery.state
        errors = (value.unconfirmed, value.rejected)
        if errors != self._telemetry_errors and any(errors):
            log_event(LOGGER, logging.WARNING, "desktop.control.telemetry.unconfirmed",
                      component="application_control", failed=value.unconfirmed,
                      rejected=value.rejected, outcome="unconfirmed")
        self._telemetry_errors = errors

    def request_exit(self):
        if self._exit_starting:
            return
        if self.wait_dialog is not None:
            self.wait_dialog.raise_()
            return
        self._exit_starting = True
        try:
            # Cut PDF admission BEFORE any nested signal can admit a rename.
            self.pdf.request_exit()
            self.window.current_user = None
            self.wait_dialog = ShutdownWaitDialog()
            self.wait_dialog.close_button.clicked.connect(self._finish_quit)
            self.wait_dialog.close_requested.connect(self._finish_quit)
            self.wait_dialog.show()
            self.window.alert_controller.request_exit()
            self.controller.request_exit()
            self.window.release_control_views()
        finally:
            self._exit_starting = False
            self._waiting_components()
            self._complete_exit()

    @pyqtSlot(object)
    def _state(self, state):
        if self.wait_dialog is None or state.closed:
            return
        if state.executor.active == "safe_off" or state.executor.state == "closed":
            message = "Terminando de guardar las mediciones admitidas y de cerrar la conexión."
        elif state.executor.active in {"set_state", "dose"}:
            message = "Esperando a que termine la orden ya iniciada. No se repetirá automáticamente."
        else:
            message = "Esperando los apagados, las mediciones admitidas y las consultas pendientes."
        self.wait_dialog.message.setText(message + " Esta espera puede demorar; no cierres el proceso.")

    @pyqtSlot(object)
    def _closed(self, result):
        self.exit_result = result
        self._waiting_components()
        self._complete_exit()

    def _complete_exit(self):
        if self._exit_starting or not self.closed or self.exit_result is None or self._exit_presented:
            return
        self._exit_presented = True
        result = self.exit_result
        alerts = self.window.alert_controller.state
        pdf = self.pdf.state
        telemetry = self.controller.bridge.telemetry.state
        control = result.control.result
        uncertain = (control.outcome != "accepted" or bool(control.failed_keys)
                     or control.tracking_warning or result.read_failed
                     or telemetry.unconfirmed > 0 or telemetry.rejected > 0
                     or alerts.unconfirmed > 0 or alerts.notification_failed > 0
                     or pdf.unconfirmed > 0 or pdf.cleanup_failed > 0 or pdf.diagnostic_failed > 0)
        log_event(LOGGER, logging.WARNING if alerts.unconfirmed or alerts.notification_failed else logging.INFO,
                  "desktop.alert.shutdown.completed", component="alerts",
                  failed=alerts.unconfirmed, notification_failed=alerts.notification_failed,
                  outcome="unconfirmed" if alerts.unconfirmed or alerts.notification_failed else "completed")
        log_event(LOGGER, logging.WARNING if uncertain else logging.INFO,
                  "desktop.control.shutdown.completed", component="application_control",
                  outcome="unconfirmed" if uncertain else "completed",
                  failed=len(control.failed_keys), error_code=control.code,
                  status="read_unconfirmed" if result.read_failed else "read_finished")
        log_event(LOGGER, logging.WARNING if telemetry.unconfirmed or telemetry.rejected else logging.INFO,
                  "desktop.control.telemetry.final", component="application_control",
                  accepted=telemetry.admitted, dispatched=telemetry.inserted,
                  duplicate=telemetry.duplicates, failed=telemetry.unconfirmed,
                  rejected=telemetry.rejected, outcome="unconfirmed" if uncertain else "completed")
        if self.wait_dialog is None:
            self.shutdown_ready.emit(result)
            return
        self.wait_dialog.finished_waiting = True
        if uncertain:
            self.wait_dialog.message.setText(
                "El cierre del ejecutor terminó, pero hubo resultados no confirmados. "
                f"Apagados sin confirmar: {len(control.failed_keys)}. "
                f"Mediciones sin confirmar: {telemetry.unconfirmed}; rechazadas: {telemetry.rejected}. "
                f"Evaluaciones/revisiones de avisos sin confirmar: {alerts.unconfirmed}; "
                f"intentos de notificación fallidos: {alerts.notification_failed}. "
                f"PDF sin confirmar: {pdf.unconfirmed}; limpieza sin confirmar: {pdf.cleanup_failed}; "
                f"diagnósticos PDF sin confirmar: {pdf.diagnostic_failed}. "
                + ("La consulta del estado guardado no pudo confirmarse. " if result.read_failed else "")
                + ("El seguimiento o el cierre de la conexión no pudo confirmarse. "
                   if control.tracking_warning or control.code else "")
                + "Aceptar una orden no confirma su ejecución física. No se hicieron reintentos automáticos."
            )
            self.wait_dialog.close_button.show()
        else:
            QTimer.singleShot(0, self._finish_quit)
        self.shutdown_ready.emit(result)

    @pyqtSlot()
    def _finish_quit(self):
        if not self.closed or not self._exit_presented:
            return
        self._quitting = True
        if self.wait_dialog is not None:
            self.wait_dialog.hide()
        QApplication.instance().quit()
