"""Process-scoped pending/error presentation survives page/modal changes."""
from PyQt5.QtCore import Qt, pyqtSlot
from PyQt5.QtWidgets import QFrame, QHBoxLayout, QLabel, QPushButton

from views.control_errors import control_result_failure_message


class ControlStatusPanel(QFrame):
    def __init__(self, controller, parent=None):
        super().__init__(parent)
        self.controller = controller
        self.session = controller.state.session
        self._retired = False
        self._message = ""
        root = QHBoxLayout(self)
        self.message = QLabel()
        self.message.setWordWrap(True)
        root.addWidget(self.message, 1)
        self.retry = QPushButton("Volver a consultar")
        self.retry.setProperty("variant", "outline")
        self.retry.clicked.connect(self._retry)
        root.addWidget(self.retry, alignment=Qt.AlignVCenter)
        controller.state_changed.connect(self._state)
        controller.write_finished.connect(self._write)
        controller.reconciled.connect(self._reconciled)
        self._state(controller.state)

    def retire(self):
        self._retired = True
        self.hide()

    def _current(self):
        return (not self._retired and self.session is not None
                and self.session is self.controller.state.session
                and not self.controller.state.closing)

    def _retry(self):
        if self._current():
            self.controller.retry_reconciliation(self.session)  # READ only

    @pyqtSlot(object)
    def _write(self, value):
        if (not self._current() or value.session is not self.session
                or value.control.result.request_id != self.controller.bridge.state.manual_request_id):
            return
        result = value.control.result
        if result.outcome != "accepted":
            self._message = control_result_failure_message(result.code)
        elif result.tracking_warning:
            self._message = "Orden aceptada con seguimiento no confirmado. Su ejecución física no está confirmada."
        else:
            self._message = "Solicitud aceptada por control. La ejecución física sigue sin confirmar."
        self._state(self.controller.state)

    @pyqtSlot(object)
    def _reconciled(self, value):
        if self._current() and value.session is self.session:
            self._state(self.controller.state)

    @pyqtSlot(object)
    def _state(self, state):
        if not self._current():
            self.hide()
            return
        if state.read_phase == "failed":
            message = (self._message + " No se pudo consultar el estado guardado. "
                       "El control sigue bloqueado. Volver a consultar no repite la orden.")
        elif state.busy:
            message = "Solicitud en curso. Espera la lectura de su estado antes de enviar otra."
        elif state.executor.barrier:
            message = "Esperando el apagado solicitado por el cambio de sesión."
        elif state.executor.state == "failed":
            message = "No se pudo iniciar el control. No se enviarán órdenes desde este panel."
        else:
            message = self._message
        self.message.setText(message)
        self.retry.setVisible(state.read_phase == "failed")
        self.setVisible(bool(message))
