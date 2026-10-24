"""Limited local recovery screen; never exposes API administration or control."""
from PyQt5.QtCore import Qt, pyqtSignal
from PyQt5.QtWidgets import (QAbstractItemView, QDialog, QFormLayout, QHBoxLayout,
    QLabel, QLineEdit, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout, QHeaderView, QWidget)

from views.display import available_screen_size
from views.title_bar import TitleBar
from views.ui_components import configure_modal_window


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
        self._active_layout = None
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 12, 20, 20)
        layout.addWidget(TitleBar(self))
        title = QLabel("Recuperación local — solo lectura")
        title.setTextFormat(Qt.PlainText)
        layout.addWidget(title)
        note = QLabel("Este acceso no usa Internet ni concede permisos de administrador Web.\n"
                      "Cerrar esta pantalla no apaga el cultivo ni la cámara de otros usuarios.")
        note.setWordWrap(True)
        layout.addWidget(note)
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
        self.submit.setProperty("variant", "outline")
        self.submit.clicked.connect(self._submit)
        self.password.returnPressed.connect(self.submit.click)
        login_layout.addWidget(self.submit, alignment=Qt.AlignRight)
        layout.addWidget(self.login_area)
        self.feedback = QLabel()
        self.feedback.setTextFormat(Qt.PlainText)
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)
        self.readings = QTableWidget(12, 3)
        self.readings.setHorizontalHeaderLabels(("Sensor / actuador", "Valor / estado reportado", "Evidencia al recibir"))
        self.readings.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.readings.verticalHeader().hide()
        self.readings.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        self.readings.setAccessibleName("Lecturas locales y estados reportados")
        layout.addWidget(self.readings)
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
        if active != self._active_layout:
            self._active_layout = active
            size = available_screen_size(self.parentWidget())
            self.resize(min(1040, size.width() - 40),
                        min(740 if active else 360, size.height() - 40))
        self.login_area.setVisible(not active)
        self.password.setEnabled(not self.controller.busy)
        self.submit.setEnabled(not self.controller.busy and self.controller.phase != "closed")
        self.feedback.setText(self.controller.message)
        snapshot = self.controller.snapshot
        self.readings.setVisible(active)
        self.timestamp.setVisible(active)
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
        for row, (name, value, evidence) in enumerate(rows):
            age = (f" · {evidence.age_ms // 1000}.{evidence.age_ms % 1000:03d} s"
                   if evidence.age_ms is not None else "")
            for column, text in enumerate((name, value, FRESHNESS[evidence.freshness] + age)):
                self.readings.setItem(row, column, QTableWidgetItem(text))
        self.timestamp.setText("Última respuesta local: " + snapshot.generated_at.isoformat()
            + "\nLa evidencia corresponde a esa respuesta; la antigüedad no se reinicia al leer.")

    def reject(self):
        self._retire()
        super().reject()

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
        self._retire()
        super().hideEvent(event)
