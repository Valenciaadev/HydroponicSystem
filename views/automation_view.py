from datetime import datetime, timezone

from PyQt5.QtCore import QDateTime, QTime, Qt
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QDialogButtonBox,
    QDoubleSpinBox,
    QFormLayout,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from models.repositories.actuator_repository import ActuatorRepository
from models.repositories.nutrient_repository import NutrientRepository
from services.automation_service import AutomationService, DEFAULT_TIMEZONE


WEEKDAY_NAMES = (
    (1, "Lun"),
    (2, "Mar"),
    (3, "Mié"),
    (4, "Jue"),
    (5, "Vie"),
    (6, "Sáb"),
    (7, "Dom"),
)


class AutomationDialog(QDialog):
    def __init__(self, parent, actuators, nutrients, rule=None):
        super().__init__(parent)
        self.rule = rule
        self.setWindowTitle(
            "Editar automatización" if rule else "Nueva automatización"
        )
        self.setMinimumWidth(520)

        form = QFormLayout()
        self.name = QLineEdit()
        form.addRow("Nombre", self.name)

        self.action = QComboBox()
        self.action.addItem("Establecer estado", "set_state")
        self.action.addItem("Ejecutar por tiempo", "run_for")
        self.action.addItem("Dosificar nutriente", "nutrient_dose")
        form.addRow("Acción", self.action)

        self.actuator = QComboBox()
        for item in actuators:
            if item["actuator_type"] != "dosing_pump":
                self.actuator.addItem(item["name"], item["actuator_key"])
        form.addRow("Actuador", self.actuator)

        self.nutrient = QComboBox()
        for item in nutrients:
            self.nutrient.addItem(item["name"], item["nutrient_key"])
        form.addRow("Nutriente", self.nutrient)

        self.target_state = QComboBox()
        self.target_state.addItem("Apagado", 0)
        self.target_state.addItem("Encendido", 1)
        form.addRow("Estado", self.target_state)

        self.duration = QSpinBox()
        self.duration.setRange(1, 4294967)
        self.duration.setSuffix(" s")
        form.addRow("Duración", self.duration)

        self.amount = QDoubleSpinBox()
        self.amount.setRange(0.001, 9999999.999)
        self.amount.setDecimals(3)
        self.amount.setSuffix(" ml")
        form.addRow("Cantidad", self.amount)

        self.schedule_type = QComboBox()
        self.schedule_type.addItem("Una vez (UTC)", "once")
        self.schedule_type.addItem("Diario", "daily")
        self.schedule_type.addItem("Días seleccionados", "weekdays")
        form.addRow("Calendario", self.schedule_type)

        self.once_at = QDateTimeEdit(QDateTime.currentDateTimeUtc())
        self.once_at.setCalendarPopup(True)
        self.once_at.setDisplayFormat("yyyy-MM-dd HH:mm:ss 'UTC'")
        form.addRow("Fecha/hora", self.once_at)

        self.time_of_day = QTimeEdit(QTime.currentTime())
        self.time_of_day.setDisplayFormat("HH:mm:ss")
        form.addRow("Hora local", self.time_of_day)

        self.timezone_name = QLineEdit(DEFAULT_TIMEZONE)
        form.addRow("Timezone IANA", self.timezone_name)

        weekday_widget = QWidget()
        weekday_layout = QHBoxLayout(weekday_widget)
        weekday_layout.setContentsMargins(0, 0, 0, 0)
        self.weekday_checks = {}
        for number, label in WEEKDAY_NAMES:
            checkbox = QCheckBox(label)
            self.weekday_checks[number] = checkbox
            weekday_layout.addWidget(checkbox)
        form.addRow("Días", weekday_widget)

        self.misfire = QSpinBox()
        self.misfire.setRange(1, 3600)
        self.misfire.setValue(300)
        self.misfire.setSuffix(" s")
        form.addRow("Gracia misfire", self.misfire)

        self.enabled = QCheckBox("Habilitada")
        form.addRow("Estado", self.enabled)

        buttons = QDialogButtonBox(
            QDialogButtonBox.Save | QDialogButtonBox.Cancel
        )
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)

        layout = QVBoxLayout(self)
        layout.addLayout(form)
        layout.addWidget(buttons)

        self.action.currentIndexChanged.connect(self._refresh_fields)
        self.schedule_type.currentIndexChanged.connect(self._refresh_fields)
        self.action.currentIndexChanged.connect(self._apply_default_grace)

        if rule:
            self._load(rule)
        self._refresh_fields()

    @staticmethod
    def _select_data(combo, value):
        index = combo.findData(value)
        if index >= 0:
            combo.setCurrentIndex(index)

    def _load(self, rule):
        self.name.setText(rule["name"])
        self._select_data(self.action, rule["action_key"])
        self._select_data(self.actuator, rule["actuator_key"])
        self._select_data(self.nutrient, rule.get("nutrient_key"))
        self._select_data(self.target_state, rule.get("target_state"))
        self.duration.setValue(rule.get("duration_seconds") or 1)
        self.amount.setValue(float(rule.get("amount_ml") or 0.001))
        self._select_data(self.schedule_type, rule["schedule_type"])

        if rule.get("once_at_utc"):
            once_value = QDateTime(rule["once_at_utc"])
            once_value.setTimeSpec(Qt.UTC)
            self.once_at.setDateTime(once_value)
        if rule.get("time_of_day") is not None:
            seconds = int(rule["time_of_day"].total_seconds())
            self.time_of_day.setTime(
                QTime(seconds // 3600, (seconds % 3600) // 60, seconds % 60)
            )
        if rule.get("timezone_name"):
            self.timezone_name.setText(rule["timezone_name"])
        for day in rule.get("weekdays", []):
            self.weekday_checks[day].setChecked(True)
        self.misfire.setValue(rule["misfire_grace_seconds"])
        self.enabled.setChecked(bool(rule["is_enabled"]))

    def _apply_default_grace(self):
        self.misfire.setValue(
            30 if self.action.currentData() == "nutrient_dose" else 300
        )

    def _refresh_fields(self):
        action = self.action.currentData()
        self.target_state.setEnabled(action == "set_state")
        self.duration.setEnabled(action == "run_for")
        self.nutrient.setEnabled(action == "nutrient_dose")
        self.amount.setEnabled(action == "nutrient_dose")
        self.actuator.setEnabled(action != "nutrient_dose")

        schedule_type = self.schedule_type.currentData()
        self.once_at.setEnabled(schedule_type == "once")
        recurring = schedule_type in ("daily", "weekdays")
        self.time_of_day.setEnabled(recurring)
        self.timezone_name.setEnabled(recurring)
        for checkbox in self.weekday_checks.values():
            checkbox.setEnabled(schedule_type == "weekdays")

    def definition(self, created_by_user_id):
        action = self.action.currentData()
        schedule_type = self.schedule_type.currentData()
        once_value = self.once_at.dateTime().toPyDateTime().replace(
            tzinfo=timezone.utc
        )
        return {
            "name": self.name.text(),
            "actuator_key": (
                self.actuator.currentData()
                if action != "nutrient_dose"
                else None
            ),
            "nutrient_key": (
                self.nutrient.currentData()
                if action == "nutrient_dose"
                else None
            ),
            "action_key": action,
            "target_state": (
                self.target_state.currentData()
                if action == "set_state"
                else None
            ),
            "duration_seconds": (
                self.duration.value() if action == "run_for" else None
            ),
            "amount_ml": (
                self.amount.value() if action == "nutrient_dose" else None
            ),
            "schedule_type": schedule_type,
            "once_at_utc": once_value if schedule_type == "once" else None,
            "time_of_day": (
                self.time_of_day.time().toPyTime()
                if schedule_type != "once"
                else None
            ),
            "timezone_name": (
                self.timezone_name.text()
                if schedule_type != "once"
                else None
            ),
            "weekdays": (
                [
                    day
                    for day, checkbox in self.weekday_checks.items()
                    if checkbox.isChecked()
                ]
                if schedule_type == "weekdays"
                else []
            ),
            "misfire_grace_seconds": self.misfire.value(),
            "created_by_user_id": created_by_user_id,
            "enabled": self.enabled.isChecked(),
        }


class AutomationView(QWidget):
    def __init__(self, parent_app, embed=False):
        super().__init__(parent_app if not embed else None)
        self.parent_app = parent_app
        self.service = AutomationService()
        self.actuator_repository = ActuatorRepository()
        self.nutrient_repository = NutrientRepository()
        self.rules = []

        layout = QVBoxLayout(self)
        title = QLabel("Automation & Scheduling")
        title.setStyleSheet("font-size: 24px; font-weight: bold;")
        layout.addWidget(title)

        toolbar = QHBoxLayout()
        actions = (
            ("Nueva", self.create_rule),
            ("Editar", self.edit_rule),
            ("Habilitar/Deshabilitar", self.toggle_rule),
            ("Duplicar", self.duplicate_rule),
            ("Eliminar", self.delete_rule),
            ("Historial", self.show_history),
            ("Actualizar", self.refresh),
        )
        for label, callback in actions:
            button = QPushButton(label)
            button.clicked.connect(callback)
            toolbar.addWidget(button)
        toolbar.addStretch()
        layout.addLayout(toolbar)

        self.table = QTableWidget(0, 6)
        self.table.setHorizontalHeaderLabels(
            ("Nombre", "Acción", "Actuador", "Calendario", "Próxima", "Estado")
        )
        self.table.setSelectionBehavior(QTableWidget.SelectRows)
        self.table.setSelectionMode(QTableWidget.SingleSelection)
        self.table.setEditTriggers(QTableWidget.NoEditTriggers)
        self.table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        layout.addWidget(self.table)
        self.refresh()

    def _user_id(self):
        getter = getattr(self.parent_app, "get_authenticated_user_id", None)
        return getter() if callable(getter) else None

    def _selected(self):
        row = self.table.currentRow()
        if row < 0 or row >= len(self.rules):
            QMessageBox.information(self, "Automation", "Selecciona una regla.")
            return None
        return self.rules[row]

    def _error(self, error):
        QMessageBox.critical(self, "Automation", str(error))

    @staticmethod
    def _schedule_label(rule):
        if rule["schedule_type"] == "once":
            return f"Una vez: {rule['once_at_utc']} UTC"
        days = ""
        if rule["schedule_type"] == "weekdays":
            labels = dict(WEEKDAY_NAMES)
            days = " " + ",".join(labels[day] for day in rule["weekdays"])
        return f"{rule['schedule_type']} {rule['time_of_day']} {rule['timezone_name']}{days}"

    def refresh(self):
        try:
            self.rules = self.service.list_automations()
            self.table.setRowCount(len(self.rules))
            for row, rule in enumerate(self.rules):
                values = (
                    rule["name"],
                    rule["action_key"],
                    rule["actuator_name"],
                    self._schedule_label(rule),
                    str(rule["next_run_at"] or "—"),
                    "Habilitada" if rule["is_enabled"] else "Deshabilitada",
                )
                for column, value in enumerate(values):
                    self.table.setItem(row, column, QTableWidgetItem(str(value)))
        except Exception as error:
            self.rules = []
            self.table.setRowCount(0)
            self._error(error)

    def _dialog_data(self, rule=None):
        dialog = AutomationDialog(
            self,
            self.actuator_repository.list_actuators(active_only=True),
            self.nutrient_repository.list_nutrients(active_only=True),
            rule,
        )
        if dialog.exec_() != QDialog.Accepted:
            return None
        return dialog.definition(self._user_id())

    def create_rule(self):
        try:
            definition = self._dialog_data()
            if definition is not None:
                self.service.create_automation(**definition)
                self.refresh()
        except Exception as error:
            self._error(error)

    def edit_rule(self):
        rule = self._selected()
        if rule is None:
            return
        try:
            definition = self._dialog_data(rule)
            if definition is not None:
                self.service.update_automation(rule["rule_uuid"], **definition)
                self.refresh()
        except Exception as error:
            self._error(error)

    def toggle_rule(self):
        rule = self._selected()
        if rule is None:
            return
        try:
            self.service.set_enabled(rule["rule_uuid"], not rule["is_enabled"])
            self.refresh()
        except Exception as error:
            self._error(error)

    def duplicate_rule(self):
        rule = self._selected()
        if rule is None:
            return
        try:
            self.service.duplicate(rule["rule_uuid"])
            self.refresh()
        except Exception as error:
            self._error(error)

    def delete_rule(self):
        rule = self._selected()
        if rule is None:
            return
        answer = QMessageBox.question(
            self,
            "Eliminar automatización",
            f"¿Eliminar '{rule['name']}'? El historial se conservará.",
        )
        if answer != QMessageBox.Yes:
            return
        try:
            self.service.delete(rule["rule_uuid"])
            self.refresh()
        except Exception as error:
            self._error(error)

    def show_history(self):
        rule = self._selected()
        try:
            rows = self.service.list_history(
                rule_uuid=rule["rule_uuid"] if rule else None,
                limit=200,
            )
        except Exception as error:
            self._error(error)
            return

        dialog = QDialog(self)
        dialog.setWindowTitle("Historial de Automation")
        dialog.resize(900, 480)
        layout = QVBoxLayout(dialog)
        table = QTableWidget(len(rows), 6)
        table.setHorizontalHeaderLabels(
            ("Programada", "Regla", "Acción", "Actuador", "Estado", "Command")
        )
        table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
        for row_index, execution in enumerate(rows):
            values = (
                execution["scheduled_for"],
                execution["rule_name"],
                execution["action_key"],
                execution["actuator_name"],
                execution["status_key"],
                execution["command_uuid"] or "—",
            )
            for column, value in enumerate(values):
                table.setItem(row_index, column, QTableWidgetItem(str(value)))
        layout.addWidget(table)
        close_button = QPushButton("Cerrar")
        close_button.clicked.connect(dialog.accept)
        layout.addWidget(close_button, alignment=Qt.AlignRight)
        dialog.exec_()
