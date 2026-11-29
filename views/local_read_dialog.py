"""Local recovery readings and bounded manual control; no SaaS administration."""
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtWidgets import (QAbstractItemView, QAbstractScrollArea, QDialog, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QScrollArea, QTableWidget, QTableWidgetItem, QVBoxLayout, QHeaderView, QWidget, QComboBox, QSizePolicy)

from views.display import available_screen_size, center_on_available_screen
from views.title_bar import TitleBar
from views.ui_components import MODAL_WINDOW_FLAGS, configure_modal_window


SENSORS = {"air_humidity": "Humedad del aire", "air_temperature": "Temperatura del aire",
    "orp": "Potencial ORP", "ph": "pH del agua", "water_level": "Nivel del agua",
    "water_temperature": "Temperatura del agua"}
ACTUATORS = {"fan": "Ventilador", "flora_bloom_pump": "Bomba Flora Bloom",
    "flora_grow_pump": "Bomba Flora Grow", "flora_micro_pump": "Bomba Flora Micro",
    "led_lamp": "Lámpara LED", "water_pump": "Bomba de agua"}
UNITS = {"percent": "%", "degC": "°C", "mV": "mV", "pH": "pH", "cm": "cm"}
FRESHNESS = {"current": "Actual al recibir", "stale": "Antigua", "absent": "Sin lectura", "unverified": "No verificada"}


class LocalReadDialog(QDialog):
    retired = pyqtSignal()

    def __init__(self, controller, parent=None):
        super().__init__(parent)
        configure_modal_window(self)
        self.setWindowTitle("HydroBox — Recuperación local")
        self.controller, self._bound, self._retired = controller, True, False
        self._access_owner = parent
        self._changing_window = False
        self._active_layout = None
        self.local_home = self._home_area = None
        self._camera_pixmap = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 12, 20, 20)
        layout.addWidget(TitleBar(self))
        self.title = QLabel("Recuperación local")
        self.title.setTextFormat(Qt.PlainText)
        layout.addWidget(self.title)
        self.login_form = QLineEdit()
        self.login_form.setEchoMode(QLineEdit.Password)
        self.login_form.setMaxLength(512)  # UTF-16 widget length; service validates Unicode code points
        self.login_form.setAccessibleName("Contraseña de recuperación local")
        self.login_form.setAttribute(Qt.WA_InputMethodEnabled, False)
        self.password = self.login_form
        self.login_area = QWidget()
        login_layout = QVBoxLayout(self.login_area)
        login_layout.setContentsMargins(0, 0, 0, 0)
        form = QFormLayout()
        form.addRow("Contraseña local", self.login_form)
        login_layout.addLayout(form)
        self.submit = QPushButton("Acceder localmente")
        self.submit.setAutoDefault(False)
        self.submit.setDefault(True)
        self.submit.setProperty("variant", "outline")
        self.submit.clicked.connect(self._submit)
        login_layout.addWidget(self.submit, alignment=Qt.AlignRight)
        layout.addWidget(self.login_area)
        self.feedback = QLabel()
        self.feedback.setTextFormat(Qt.PlainText)
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)
        self.readings = QTableWidget(12, 3)
        self.readings.setHorizontalHeaderLabels(("Sensor / actuador", "Valor / estado\nreportado", "Evidencia\nal recibir"))
        self.readings.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.readings.setSizeAdjustPolicy(QAbstractScrollArea.AdjustToContents)
        self.readings.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Preferred)
        self.readings.verticalHeader().hide()
        self.readings.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.readings.setAccessibleName("Lecturas locales y estados reportados")
        content = QHBoxLayout()
        content.addWidget(self.readings, 3, Qt.AlignTop)
        self.camera_area = self.camera_label = None
        if controller.camera is not None:
            self.camera_area = QWidget()
            camera_layout = QVBoxLayout(self.camera_area)
            camera_layout.setContentsMargins(0, 0, 0, 0)
            camera_layout.addWidget(QLabel('Cámara local del cultivo'))
            self.camera_label = QLabel()
            self.camera_label.setTextFormat(Qt.PlainText)
            self.camera_label.setAlignment(Qt.AlignHCenter | Qt.AlignTop)
            self.camera_label.setWordWrap(True)
            self.camera_label.setMinimumSize(160, 90)
            self.camera_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Expanding)
            self.camera_label.setAccessibleName('Vídeo de recuperación local')
            camera_layout.addWidget(self.camera_label, 1)
            content.addWidget(self.camera_area, 2)
            controller.camera.updated.connect(self._render_camera)
        self._content_slot = layout.count()
        layout.addLayout(content, 1)
        self.control_area = QWidget()
        control_layout = QVBoxLayout(self.control_area)
        control_layout.setContentsMargins(0, 0, 0, 0)
        row = QHBoxLayout()
        self.actuator_selector = QComboBox()
        self.actuator_selector.setAccessibleName('Actuador para control local')
        for key in ('fan', 'led_lamp', 'water_pump'):
            self.actuator_selector.addItem(ACTUATORS[key], key)
        self.actuator_selector.currentIndexChanged.connect(self._render_control)
        row.addWidget(self.actuator_selector, 1)
        self.turn_on, self.turn_off = QPushButton('Encender'), QPushButton('Apagar')
        for button, target in ((self.turn_on, 1), (self.turn_off, 0)):
            button.setProperty('variant', 'outline')
            button.setAutoDefault(False)
            button.clicked.connect(lambda checked=False, state=target: self.controller.set_state(self.actuator_selector.currentData(), state))
            row.addWidget(button)
        control_layout.addLayout(row)
        self.control_feedback = QLabel()
        self.control_feedback.setTextFormat(Qt.PlainText)
        self.control_feedback.setWordWrap(True)
        control_layout.addWidget(self.control_feedback)
        layout.addWidget(self.control_area)
        self.timestamp = QLabel()
        self.timestamp.setTextFormat(Qt.PlainText)
        self.timestamp.setWordWrap(True)
        layout.addWidget(self.timestamp)
        buttons = QHBoxLayout()
        buttons.addStretch()
        self.back = QPushButton("Volver")
        self.back.setProperty("variant", "outline")
        self.back.setAutoDefault(False)
        self.back.clicked.connect(self.reject)
        buttons.addWidget(self.back)
        layout.addLayout(buttons)
        controller.changed.connect(self._render)
        self.destroyed.connect(controller.close)
        self._render()

    def _submit(self):
        if not self._bound or self._retired or not self.isVisible():
            return
        password = self.password.text()
        self.password.clear()
        self.controller.submit(password)

    def _render(self):
        active = self.controller.phase == "active"
        if active and self.controller.policies_available:
            if self.local_home is None:
                from views.home_view import HomeView
                from views.local_home import LocalHomePorts
                ports = LocalHomePorts(self.controller, self.reject, self.camera_area, self.control_area)
                self.local_home = HomeView(self, local_ports=ports)
                self._home_area = QScrollArea()
                self._home_area.setFrameShape(QScrollArea.NoFrame)
                self._home_area.setWidgetResizable(True)
                self._home_area.setWidget(self.local_home)
                self.layout().setStretch(self._content_slot, 0)
                self.layout().insertWidget(self.layout().count()-1, self._home_area, 1)
            if self.local_home._local_context != self.controller.session_scope:
                self.local_home.bind_local_session()
        if self._home_area is not None:
            self._home_area.setVisible(active)
        home_active = active and self.local_home is not None
        self.back.setVisible(not home_active)
        self.login_area.setVisible(not active)
        self.password.setEnabled(not self.controller.operation_busy)
        self.submit.setEnabled(not self.controller.busy and self.controller.phase != "closed")
        self.feedback.setText(self.controller.message)
        self.feedback.setVisible(bool(self.controller.message))
        self.title.setText('Recuperación local')
        self._render_control()
        if self.controller.camera is not None:
            self.camera_area.setVisible(active)
        snapshot = self.controller.snapshot
        self.readings.setVisible(active and self.local_home is None)
        self.timestamp.setVisible(active and self.local_home is None)
        if active != self._active_layout:
            self._active_layout = active
            if home_active or self.windowType() == Qt.Window:
                self._switch_window(home_active)
            else:
                self._size_access_window(active)
        if self.controller.camera is not None:
            self.controller.camera.set_visible(self._camera_wanted())
        if self.local_home is not None:
            return  # Cards render from the same signal; keep the diagnostic table for V2/V3.
        if snapshot is None:
            self.readings.clearContents()
            self.timestamp.clear()
            return
        rows = []
        for sensor in snapshot.sensors:
            value = (f"{sensor.value:g} {UNITS[sensor.unit]}" if sensor.status == "ok" else
                     "Error de sensor" if sensor.status == "error" else "Sin lectura")
            rows.append((SENSORS[sensor.sensor_key], value, sensor.evidence))
        for actuator in snapshot.actuators:
            value = ("Desconocido" if actuator.reported_state is None else
                     "Encendido" if actuator.reported_state == 1 else "Apagado")
            rows.append((ACTUATORS[actuator.actuator_key], value, actuator.evidence))
        self.readings.setRowCount(len(rows))
        for row, (name, value, evidence) in enumerate(rows):
            age = (f" · {evidence.age_ms // 1000}.{evidence.age_ms % 1000:03d} s"
                   if evidence.age_ms is not None else "")
            for column, text in enumerate((name, value, FRESHNESS[evidence.freshness] + age)):
                self.readings.setItem(row, column, QTableWidgetItem(text))
        # End the table at its last record; a short window may still scroll.
        self.readings.setMaximumHeight(self.readings.horizontalHeader().sizeHint().height()
            + self.readings.verticalHeader().length() + self.readings.frameWidth() * 2)
        self.timestamp.setText("Última respuesta local: " + snapshot.generated_at.isoformat()
            + "\nLa evidencia corresponde a esa respuesta; la antigüedad no se reinicia al leer.")

    def _size_access_window(self, active):
        size = available_screen_size(self.parentWidget())
        self.resize(min(1040 if active else 480, size.width() - 40),
                    min(740 if active else 260, size.height() - 40))
        center_on_available_screen(self)

    def _switch_window(self, home_active):
        # Mutter only allows normal windows to enter fullscreen. The login is
        # modal, but the authenticated Home must be an independent window.
        # Replace the native surface so the compositor has no pending state
        # from the previous window type. Hiding it does not end the session.
        position = self.frameGeometry().topLeft()
        self._changing_window = True
        try:
            self.hide()
            self.destroy()
            if home_active:
                self.setParent(None, Qt.Window | Qt.FramelessWindowHint)
                self.setWindowModality(Qt.NonModal)
                self.move(position)
                self.showFullScreen()
            else:
                self.setParent(self._access_owner, MODAL_WINDOW_FLAGS)
                self.setWindowModality(Qt.WindowModal)
                self.setWindowState(Qt.WindowNoState)
                self._size_access_window(False)
                self.show()
        finally:
            self._changing_window = False

    def _render_control(self):
        if not hasattr(self, 'turn_on'):
            return
        available = self.controller.control_available
        self.control_area.setVisible(available)
        for widget in (self.turn_on, self.turn_off, self.actuator_selector):
            widget.setEnabled(available and not self.controller.operation_busy)
        selected = self.actuator_selector.currentData()
        snapshot = self.controller.snapshot
        lines = []
        if snapshot is not None:
            authority = next((a for a in snapshot.authority if a.actuator_key == selected), None)
            if authority is not None:
                if authority.mode == 'automatic':
                    lines.append('Sin intervención local vigente.')
                elif authority.remaining_ms is None:
                    lines.append('Prioridad local: tiempo pendiente de verificar.')
                else:
                    seconds = (authority.remaining_ms + 999) // 1000
                    lines.append(f'Prioridad local restante: {seconds // 60:02d}:{seconds % 60:02d}.')
        command = self.controller.last_command
        if command is not None:
            status = {'received': 'Registrada; esperando confirmación física.',
                      'accepted': 'Aceptada por el controlador; esperando resultado.',
                      'completed': 'Completada por el controlador.', 'failed': 'El controlador informó un fallo.',
                      'expired': 'Orden expirada.'}[command.status]
            lines.append(ACTUATORS[command.actuator_key] + ': ' + status)
        self.control_feedback.setText('\n'.join(lines))

    def reject(self):
        self._retire()
        super().reject()

    def _render_camera(self):
        camera = self.controller.camera
        if self.camera_label is None or camera is None:
            return
        receiver = camera.receiver
        frame, state = receiver.frames.take() if receiver is not None else (None, 'connecting')
        if self._retired or not self.controller.camera_available or state != 'live':
            self._camera_pixmap = None
            self.camera_label.clear()
            self.camera_label.setText('Cámara local\n\nSin imagen autorizada. La conexión se recupera automáticamente.'
                if self.controller.camera_available and not self._retired else 'Cámara local\n\nSin sesión local de vídeo activa.')
            return
        if frame is not None:
            image = QImage(frame.pixels, frame.width, frame.height, frame.stride, QImage.Format_RGB888).copy()
            self._camera_pixmap = QPixmap.fromImage(image)
        if self._camera_pixmap is not None:
            scaled = self._camera_pixmap.scaled(self.camera_label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            if (self._retired or not self.controller.camera_available or camera.receiver is not receiver
                    or receiver.frames.state != 'live'):
                self._camera_pixmap = None
                self.camera_label.clear()
                self.camera_label.setText('Cámara local\n\nVídeo en pausa. Intentando recuperar la conexión…')
            else:
                self.camera_label.setPixmap(scaled)

    def showEvent(self, event):
        super().showEvent(event)
        if self.controller.phase not in ('active', 'closed'):
            self.password.setFocus()
        if self.controller.camera is not None:
            self.controller.camera.set_visible(self._camera_wanted())

    def _camera_wanted(self):
        return (self.controller.phase == 'active' and not self._retired and self.isVisible()
                and (self.local_home is None or self.local_home.stacked_layout.currentIndex() == 0))

    def _retire(self):
        if self._retired:
            return
        self._retired = True
        self.password.clear()
        if self._bound:
            self.controller.changed.disconnect(self._render)
            self._bound = False
        self.controller.close()
        self.retired.emit()

    def hideEvent(self, event):
        if not self._changing_window:
            self._retire()
        super().hideEvent(event)
