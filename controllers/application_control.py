"""Application-owned runtime: the only active control owner and quit barrier."""
import logging

from PyQt5.QtCore import QObject, QTimer, Qt, pyqtSignal, pyqtSlot
from PyQt5.QtWidgets import QApplication, QDialog, QLabel, QPushButton, QVBoxLayout

from config.logging_config import get_logger, log_event
from controllers.control_controller import ControlController
from models.repositories.actuator_repository import ActuatorRepository
from services.control_executor import ControlExecutor
from services.control_ports_factory import CoreControlPortsFactory
from views.ui_components import configure_modal_window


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
    def __init__(self, window, *, development, ports_factory=None,
                 repository_factory=ActuatorRepository):
        super().__init__(window)
        self.window = window
        self.repository_factory = repository_factory
        self.controller = ControlController(
            ControlExecutor(CoreControlPortsFactory(development) if ports_factory is None else ports_factory),
            repository_factory, development=development, parent=self,
        )
        self.wait_dialog = None
        self.exit_result = None
        self._quitting = False
        self._inserted_id = None
        self._telemetry_errors = None
        self.controller.telemetry_changed.connect(self._telemetry)
        self.controller.bridge.telemetry_changed.connect(self._telemetry_status)
        self.controller.state_changed.connect(self._state)
        self.controller.shutdown_ready.connect(self._closed)
        app = QApplication.instance()
        app.setQuitOnLastWindowClosed(False)
        self.controller.start()  # factory/start/subscribe/recovery happen in owner

    def activate(self, actor_id, role_key):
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
        if self.wait_dialog is not None:
            self.wait_dialog.raise_()
            return
        self.window.current_user = None
        self.window.alert_timer.stop()
        # Show BEFORE invalidation/signals/cleanup; no exec_ or blocking wait.
        self.wait_dialog = ShutdownWaitDialog()
        self.wait_dialog.close_button.clicked.connect(self._finish_quit)
        self.wait_dialog.close_requested.connect(self._finish_quit)
        self.wait_dialog.show()
        self.controller.request_exit()
        self.window.release_control_views()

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
        telemetry = self.controller.bridge.telemetry.state
        control = result.control.result
        uncertain = (control.outcome != "accepted" or bool(control.failed_keys)
                     or control.tracking_warning or result.read_failed
                     or telemetry.unconfirmed > 0 or telemetry.rejected > 0)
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
            return
        self.wait_dialog.finished_waiting = True
        if uncertain:
            self.wait_dialog.message.setText(
                "El cierre del ejecutor terminó, pero hubo resultados no confirmados. "
                f"Apagados sin confirmar: {len(control.failed_keys)}. "
                f"Mediciones sin confirmar: {telemetry.unconfirmed}; rechazadas: {telemetry.rejected}. "
                + ("La consulta del estado guardado no pudo confirmarse. " if result.read_failed else "")
                + ("El seguimiento o el cierre de la conexión no pudo confirmarse. "
                   if control.tracking_warning or control.code else "")
                + "Aceptar una orden no confirma su ejecución física. No se hicieron reintentos automáticos."
            )
            self.wait_dialog.close_button.show()
        else:
            QTimer.singleShot(0, self._finish_quit)

    @pyqtSlot()
    def _finish_quit(self):
        if not self.controller.state.closed:
            return
        self._quitting = True
        if self.wait_dialog is not None:
            self.wait_dialog.hide()
        QApplication.instance().quit()
