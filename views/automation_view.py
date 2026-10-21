from datetime import datetime, timedelta, timezone
from functools import partial
from time import monotonic

import pytz
from PyQt5.QtCore import QDateTime, QTime, Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QCheckBox,
    QComboBox,
    QDateTimeEdit,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QHeaderView,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QTableWidget,
    QTableWidgetItem,
    QTimeEdit,
    QVBoxLayout,
    QWidget,
)

from models.repositories.actuator_repository import ActuatorRepository
from models.repositories.nutrient_repository import NutrientRepository
from services.automation_service import (
    DEFAULT_MISFIRE_SECONDS,
    DEFAULT_NUTRIENT_MISFIRE_SECONDS,
    DEFAULT_TIMEZONE,
    AutomationService,
)
from views.display import sharp_pixmap
from controllers.api_automation_controller import APIAutomationController
from services.api_client import APIError
from views.api_automation import APIAutomationViewMixin, definition_fields
from views.title_bar import TitleBar
from views.presentation_text import local_time, execution_action, execution_result
from views.rule_reads import RuleReadLifecycle, rule_list_mutation
from views.rule_writes import (
    AutomationCreateSnapshot, AutomationEditSnapshot,
    AutomationToggleSnapshot, AutomationDeleteSnapshot,
)
from views.rule_history import RuleExecutionHistoryDialog
from views.rule_errors import DST_ERROR, RuleInteractionExpired, public_rule_error, report_rule_failure
from views.ui_components import (
    EmptyStateCard,
    configure_modal_window,
    exec_message_box,
)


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
    """Focused editor that exposes product choices and hides engine details."""

    def __init__(self, parent, actuators, nutrients, rule=None, *, api_mode=False):
        super().__init__(parent)
        self.rule = rule or {}
        self._timezone_name = self.rule.get("timezone_name") or DEFAULT_TIMEZONE
        self._misfire_grace_seconds = self.rule.get("misfire_grace_seconds")
        self._enabled = bool(self.rule.get("is_enabled", False))

        self.setObjectName("AutomationDialog")
        self.setWindowTitle(
            "Editar automatización" if rule else "Nueva automatización"
        )
        configure_modal_window(self)
        self.setMinimumWidth(620)
        self.setMaximumWidth(720)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(TitleBar(self))

        body = QVBoxLayout()
        body.setContentsMargins(28, 24, 28, 24)
        body.setSpacing(18)

        title = QLabel(
            "Editar automatización" if rule else "Crear automatización"
        )
        title.setProperty("uiRole", "pageTitle")
        body.addWidget(title)

        subtitle = QLabel(
            "Define qué debe ocurrir y cuándo. HydroBox administra los "
            "detalles técnicos del calendario."
        )
        subtitle.setProperty("uiRole", "muted")
        subtitle.setWordWrap(True)
        body.addWidget(subtitle)

        action_card = QFrame()
        action_card.setProperty("uiCard", True)
        action_layout = QVBoxLayout(action_card)
        action_layout.setContentsMargins(20, 18, 20, 20)
        action_layout.setSpacing(12)
        action_title = QLabel("¿Qué quieres automatizar?")
        action_title.setProperty("uiRole", "sectionTitle")
        action_layout.addWidget(action_title)

        self.action_form = QFormLayout()
        self.action_form.setContentsMargins(0, 0, 0, 0)
        self.action_form.setHorizontalSpacing(18)
        self.action_form.setVerticalSpacing(12)
        self.action_form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        self.name = QLineEdit()
        self.name.setPlaceholderText("Ej. Ventilación de la mañana")
        self.name.setMaxLength(100)
        self.action_form.addRow("Nombre", self.name)

        self.action = QComboBox()
        self.action.addItem("Encender o apagar un actuador", "set_state")
        self.action.addItem("Activar un actuador por un tiempo", "run_for")
        self.action.addItem("Dosificar un nutriente", "nutrient_dose")
        self.action_form.addRow("Acción", self.action)

        self.actuator = QComboBox()
        for item in actuators:
            if item["actuator_type"] != "dosing_pump":
                self.actuator.addItem(item["name"], item["actuator_key"])
        self.action_form.addRow("Actuador", self.actuator)

        self.nutrient = QComboBox()
        for item in nutrients:
            self.nutrient.addItem(item["name"], item["nutrient_key"])
        self.action_form.addRow("Nutriente", self.nutrient)

        self.target_state = QComboBox()
        self.target_state.addItem("Apagar", 0)
        self.target_state.addItem("Encender", 1)
        self.action_form.addRow("Resultado", self.target_state)

        self.duration = QSpinBox()
        self.duration.setRange(1, 4294967)
        self.duration.setValue(60)
        self.duration.setSuffix(" segundos")
        self.action_form.addRow("Duración", self.duration)

        self.amount = QDoubleSpinBox()
        self.amount.setRange(0.1, 9999999.99)
        self.amount.setDecimals(2)
        self.amount.setSingleStep(0.5)
        self.amount.setValue(1.0)
        if api_mode:
            self.amount.setDecimals(3)
            self.amount.setRange(0.001, 9999999.999)
        self.amount.setSuffix(" ml")
        self.action_form.addRow("Cantidad", self.amount)
        action_layout.addLayout(self.action_form)
        body.addWidget(action_card)

        schedule_card = QFrame()
        schedule_card.setProperty("uiCard", True)
        schedule_layout = QVBoxLayout(schedule_card)
        schedule_layout.setContentsMargins(20, 18, 20, 20)
        schedule_layout.setSpacing(12)
        schedule_title = QLabel("¿Cuándo debe ocurrir?")
        schedule_title.setProperty("uiRole", "sectionTitle")
        schedule_layout.addWidget(schedule_title)

        self.schedule_form = QFormLayout()
        self.schedule_form.setContentsMargins(0, 0, 0, 0)
        self.schedule_form.setHorizontalSpacing(18)
        self.schedule_form.setVerticalSpacing(12)
        self.schedule_form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        self.schedule_type = QComboBox()
        self.schedule_type.addItem("Solo una vez", "once")
        self.schedule_type.addItem("Todos los días", "daily")
        self.schedule_type.addItem("Días específicos", "weekdays")
        self.schedule_form.addRow("Frecuencia", self.schedule_type)

        self.once_at = QDateTimeEdit(self._initial_local_datetime())
        self.once_at.setCalendarPopup(True)
        self.once_at.calendarWidget().setFirstDayOfWeek(Qt.Monday)
        self.once_at.calendarWidget().setVerticalHeaderFormat(0)
        self.once_at.setDisplayFormat("dd/MM/yyyy  HH:mm")
        self.schedule_form.addRow("Fecha y hora", self.once_at)

        self.time_of_day = QTimeEdit(QTime.currentTime())
        self.time_of_day.setDisplayFormat("HH:mm")
        if api_mode:
            self.time_of_day.setDisplayFormat("HH:mm:ss")
        self.schedule_form.addRow("Hora", self.time_of_day)

        weekday_widget = QWidget()
        weekday_layout = QHBoxLayout(weekday_widget)
        weekday_layout.setContentsMargins(0, 0, 0, 0)
        weekday_layout.setSpacing(8)
        self.weekday_checks = {}
        for number, label in WEEKDAY_NAMES:
            checkbox = QCheckBox(label)
            self.weekday_checks[number] = checkbox
            weekday_layout.addWidget(checkbox)
        self.schedule_form.addRow("Días", weekday_widget)
        schedule_layout.addLayout(self.schedule_form)

        timezone_hint = QLabel(
            (f"Zona horaria del calendario: {self._timezone_name}." if api_mode else
             "El horario corresponde a la hora local de este sistema.")
        )
        timezone_hint.setProperty("notice", "info")
        timezone_hint.setWordWrap(True)
        schedule_layout.addWidget(timezone_hint)
        body.addWidget(schedule_card)

        self.validation_message = QLabel()
        self.validation_message.setProperty("notice", "error")
        self.validation_message.setWordWrap(True)
        self.validation_message.hide()
        body.addWidget(self.validation_message)

        status_text = (
            "Conservará su estado actual al guardar."
            if rule
            else "Se guardará desactivada para que puedas revisarla antes de activarla."
        )
        status_hint = QLabel(status_text)
        status_hint.setProperty("uiRole", "muted")
        status_hint.setWordWrap(True)

        buttons = QHBoxLayout()
        buttons.addWidget(status_hint, 1)
        cancel_button = QPushButton("Cancelar")
        cancel_button.setObjectName("AutomationCancelButton")
        cancel_button.setProperty("variant", "outline")
        cancel_button.clicked.connect(self.reject)
        save_button = QPushButton("Guardar automatización")
        save_button.setProperty("variant", "primary")
        save_button.clicked.connect(self._validate_and_accept)
        buttons.addWidget(cancel_button)
        buttons.addWidget(save_button)
        body.addLayout(buttons)
        root.addLayout(body)

        self.action.currentIndexChanged.connect(self._refresh_fields)
        self.schedule_type.currentIndexChanged.connect(self._refresh_fields)

        if rule:
            self._load(rule)
        self._refresh_fields()

    def _initial_local_datetime(self):
        timezone_value = pytz.timezone(self._timezone_name)
        local_value = datetime.now(timezone_value) + timedelta(hours=1)
        return QDateTime(local_value.replace(tzinfo=None, second=0, microsecond=0))

    @staticmethod
    def _select_data(combo, value):
        index = combo.findData(value)
        if index >= 0:
            combo.setCurrentIndex(index)

    @staticmethod
    def _set_form_row_visible(form, field, visible):
        label = form.labelForField(field)
        if label is not None:
            label.setVisible(visible)
        field.setVisible(visible)

    def _load(self, rule):
        self.name.setText(rule["name"])
        self._select_data(self.action, rule["action_key"])
        self._select_data(self.actuator, rule["actuator_key"])
        self._select_data(self.nutrient, rule.get("nutrient_key"))
        self._select_data(self.target_state, rule.get("target_state"))
        self.duration.setValue(rule.get("duration_seconds") or 60)
        self.amount.setValue(float(rule.get("amount_ml") or 1.0))
        self._select_data(self.schedule_type, rule["schedule_type"])

        if rule.get("once_at_utc"):
            utc_value = rule["once_at_utc"]
            if utc_value.tzinfo is None:
                utc_value = pytz.utc.localize(utc_value)
            local_value = utc_value.astimezone(pytz.timezone(self._timezone_name))
            self.once_at.setDateTime(
                QDateTime(local_value.replace(tzinfo=None, microsecond=0))
            )
        if rule.get("time_of_day") is not None:
            value = rule["time_of_day"]
            if isinstance(value, timedelta):
                seconds = int(value.total_seconds())
                value = QTime(
                    seconds // 3600,
                    (seconds % 3600) // 60,
                    seconds % 60,
                )
            elif hasattr(value, "hour"):
                value = QTime(value.hour, value.minute, value.second)
            self.time_of_day.setTime(value)
        for day in rule.get("weekdays", []):
            self.weekday_checks[day].setChecked(True)

    def _refresh_fields(self):
        action = self.action.currentData()
        self._set_form_row_visible(
            self.action_form, self.target_state, action == "set_state"
        )
        self._set_form_row_visible(
            self.action_form, self.duration, action == "run_for"
        )
        self._set_form_row_visible(
            self.action_form, self.nutrient, action == "nutrient_dose"
        )
        self._set_form_row_visible(
            self.action_form, self.amount, action == "nutrient_dose"
        )
        self._set_form_row_visible(
            self.action_form, self.actuator, action != "nutrient_dose"
        )

        schedule_type = self.schedule_type.currentData()
        self._set_form_row_visible(
            self.schedule_form, self.once_at, schedule_type == "once"
        )
        recurring = schedule_type in ("daily", "weekdays")
        self._set_form_row_visible(self.schedule_form, self.time_of_day, recurring)
        weekday_widget = next(iter(self.weekday_checks.values())).parentWidget()
        self._set_form_row_visible(
            self.schedule_form,
            weekday_widget,
            schedule_type == "weekdays",
        )
        self.adjustSize()

    def _once_at_utc(self):
        local_value = self.once_at.dateTime().toPyDateTime().replace(tzinfo=None)
        timezone_value = pytz.timezone(self._timezone_name)
        try:
            localized = timezone_value.localize(local_value, is_dst=None)
        except pytz.AmbiguousTimeError:
            localized = timezone_value.localize(local_value, is_dst=False)
        except pytz.NonExistentTimeError as error:
            raise ValueError(
                "La hora seleccionada no existe por el cambio de horario. "
                "Elige una hora posterior."
            ) from error
        return localized.astimezone(timezone.utc).replace(tzinfo=None)

    def _validate_and_accept(self):
        message = None
        if not self.name.text().strip():
            message = "Escribe un nombre para identificar la automatización."
        elif (
            self.action.currentData() == "nutrient_dose"
            and not self.nutrient.currentData()
        ):
            message = "No hay un nutriente disponible para dosificar."
        elif (
            self.action.currentData() != "nutrient_dose"
            and not self.actuator.currentData()
        ):
            message = "No hay un actuador disponible para esta acción."
        elif (
            self.schedule_type.currentData() == "weekdays"
            and not any(item.isChecked() for item in self.weekday_checks.values())
        ):
            message = "Selecciona al menos un día de la semana."

        if message:
            self.validation_message.setText(message)
            self.validation_message.show()
            return

        try:
            if self.schedule_type.currentData() == "once":
                self._once_at_utc()
        except Exception as error:
            report_rule_failure(error, "automation", "dialog_validation")
            self.validation_message.setText(
                DST_ERROR if isinstance(error, ValueError) and str(error) == DST_ERROR
                else "No fue posible validar la fecha. Revisa el calendario y vuelve a intentar."
            )
            self.validation_message.show()
            return

        self.validation_message.hide()
        self.accept()

    def definition(self, created_by_user_id):
        action = self.action.currentData()
        schedule_type = self.schedule_type.currentData()
        misfire = self._misfire_grace_seconds
        if misfire is None:
            misfire = (
                DEFAULT_NUTRIENT_MISFIRE_SECONDS
                if action == "nutrient_dose"
                else DEFAULT_MISFIRE_SECONDS
            )
        return {
            "name": self.name.text().strip(),
            "actuator_key": (
                self.actuator.currentData() if action != "nutrient_dose" else None
            ),
            "nutrient_key": (
                self.nutrient.currentData() if action == "nutrient_dose" else None
            ),
            "action_key": action,
            "target_state": (
                self.target_state.currentData() if action == "set_state" else None
            ),
            "duration_seconds": (
                self.duration.value() if action == "run_for" else None
            ),
            "amount_ml": self.amount.value() if action == "nutrient_dose" else None,
            "schedule_type": schedule_type,
            "once_at_utc": self._once_at_utc() if schedule_type == "once" else None,
            "time_of_day": (
                self.time_of_day.time().toPyTime()
                if schedule_type != "once"
                else None
            ),
            "timezone_name": self._timezone_name if schedule_type != "once" else None,
            "weekdays": (
                [
                    day
                    for day, checkbox in self.weekday_checks.items()
                    if checkbox.isChecked()
                ]
                if schedule_type == "weekdays"
                else []
            ),
            "misfire_grace_seconds": misfire,
            "created_by_user_id": created_by_user_id,
            "enabled": self._enabled,
        }


class AutomationView(APIAutomationViewMixin, RuleReadLifecycle, QWidget):
    _rule_query_name = "list_automations"
    _rule_component = "automation"

    def __init__(
        self,
        parent_app,
        embed=False,
        *,
        service=None,
        actuator_repository=None,
        nutrient_repository=None,
        defer_load=False,
        api_source=None,
        api_controller=None,
    ):
        super().__init__(parent_app if not embed else None)
        self.setObjectName("AutomationPage")
        self.parent_app = parent_app
        self._api_source, self._api_controller = api_source, api_controller
        if api_controller is not None and (api_source is None
                or not isinstance(api_controller, APIAutomationController)
                or api_controller.session is not api_source.session):
            raise ValueError('Automation reads and writes must share one API session.')
        self._api_write_context = None
        self._api_write_notice = ''
        self.service = (service or AutomationService()) if api_source is None else None
        self.actuator_repository = (actuator_repository or ActuatorRepository()) if api_source is None else None
        self.nutrient_repository = (nutrient_repository or NutrientRepository()) if api_source is None else None
        defer_load = defer_load or api_source is not None
        self.rules = []
        self._last_refresh = None
        self._init_rule_reads(defer_load)

        root = QVBoxLayout(self)
        root.setContentsMargins(9, 9, 9, 9)

        self.page_card = QFrame()
        self.page_card.setObjectName("AutomationPageCard")
        self.page_card.setProperty("uiCard", True)
        self.page_card.setStyleSheet(
            "QFrame#AutomationPageCard {"
            "background-color: #28243C; border: none; border-radius: 15px;"
            "}"
        )
        page = QVBoxLayout(self.page_card)
        page.setContentsMargins(20, 40, 20, 20)
        page.setSpacing(18)
        root.addWidget(self.page_card)

        header = QHBoxLayout()
        heading = QVBoxLayout()
        heading.setSpacing(4)
        title_row = QHBoxLayout()
        title_row.setSpacing(10)
        icon = QLabel()
        icon.setObjectName("AutomationTitleIcon")
        icon_pixmap = QPixmap("assets/icons/actuators-white.svg")
        if not icon_pixmap.isNull():
            icon.setPixmap(sharp_pixmap("assets/icons/actuators-white.svg", 28, self))
        icon.setFixedSize(38, 32)
        icon.setAlignment(Qt.AlignCenter)
        title = QLabel("Automatizaciones")
        title.setObjectName("AutomationTitle")
        title.setProperty("uiRole", "pageTitle")
        title_row.addWidget(icon)
        title_row.addWidget(title, alignment=Qt.AlignVCenter)
        title_row.addStretch()
        heading.addLayout(title_row)
        subtitle = QLabel(
            "Programa acciones del sistema y revisa claramente cuándo volverán a ejecutarse."
        )
        subtitle.setProperty("uiRole", "muted")
        subtitle.setWordWrap(True)
        heading.addWidget(subtitle)
        header.addLayout(heading, 1)

        history_button = QPushButton("Ver historial")
        self.history_button = history_button
        history_button.setEnabled(api_source is None)
        history_button.clicked.connect(lambda: self.show_history())
        self.refresh_button = QPushButton("Actualizar")
        self.refresh_button.clicked.connect(lambda _checked=False: self.refresh_async())
        create_button = QPushButton("Nueva automatización")
        self.create_button = create_button
        create_button.setProperty("variant", "primary")
        # clicked(bool) must not be forwarded by the mutation decorator.
        create_button.clicked.connect(lambda _checked=False: self.create_rule())
        header.addWidget(history_button)
        header.addWidget(self.refresh_button)
        header.addWidget(create_button)
        page.addLayout(header)

        stats = QHBoxLayout()
        stats.setSpacing(12)
        self.total_stat = self._stat_card("Consultadas" if api_source is not None else "Total", "0")
        self.enabled_stat = self._stat_card("Activas consultadas" if api_source is not None else "Activas", "0")
        self.next_stat = self._stat_card("Próxima ejecución", "Sin programar")
        stats.addWidget(self.total_stat)
        stats.addWidget(self.enabled_stat)
        stats.addWidget(self.next_stat, 2)
        page.addLayout(stats)

        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.hide()
        page.addWidget(self.notice)

        self.scroll = QScrollArea()
        self.scroll.setObjectName("AutomationRulesScroll")
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.rules_container = QWidget()
        self.rules_container.setObjectName("AutomationRulesContainer")
        self.rules_container.setStyleSheet("background: transparent;")
        self.scroll.setStyleSheet(
            "QScrollArea#AutomationRulesScroll { background: transparent; border: none; }"
        )
        self.scroll.viewport().setStyleSheet("background: transparent;")
        self.rules_layout = QVBoxLayout(self.rules_container)
        self.rules_layout.setContentsMargins(0, 0, 8, 0)
        self.rules_layout.setSpacing(12)
        self.rules_layout.setAlignment(Qt.AlignTop)
        self.scroll.setWidget(self.rules_container)
        page.addWidget(self.scroll, 1)

        if defer_load:
            self._pending_rules(loading=False)
        else:
            self.refresh()
        if api_source is not None:
            if api_controller is not None:
                api_controller.changed.connect(self._sync_api_actions)
                api_controller.completed.connect(self._api_completed)
            self._sync_api_actions()

    @staticmethod
    def _stat_card(label, value):
        card = QFrame()
        card.setProperty("uiCard", True)
        card.setMinimumHeight(88)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(16, 13, 16, 13)
        layout.setSpacing(3)
        caption = QLabel(label)
        caption.setProperty("uiRole", "muted")
        number = QLabel(value)
        number.setObjectName("value")
        number.setStyleSheet(
            "font-size: 20px; font-weight: 700; color: #F5F3FA; background: transparent;"
        )
        layout.addWidget(caption)
        layout.addWidget(number)
        card.value_label = number
        return card

    def _user_id(self):
        if self._api_source is not None:
            return self._api_source.context()
        getter = getattr(self.parent_app, "get_authenticated_user_id", None)
        return getter() if callable(getter) else None

    def _show_notice(self, text=None, *, error=False):
        if not text:
            self.notice.hide()
            return
        self.notice.setProperty("notice", "error" if error else "info")
        self.notice.setText(text)
        self.notice.style().unpolish(self.notice)
        self.notice.style().polish(self.notice)
        self.notice.show()

    @staticmethod
    def _error(parent, error, operation="mutation"):
        if isinstance(error, RuleInteractionExpired):
            parent._notify_rule_context_expired(error)
            return
        report_rule_failure(error, "automation", operation)
        exec_message_box(
            parent,
            "Automatizaciones",
            public_rule_error(error, "automation", operation),
            icon=QMessageBox.Critical,
        )

    @staticmethod
    def _schedule_label(rule):
        if rule["schedule_type"] == "once":
            value = rule.get("once_at_utc")
            if isinstance(value, datetime):
                value = local_time(value, rule.get("timezone_name") or DEFAULT_TIMEZONE)
            return f"Una vez · {value or 'sin fecha'}"

        value = rule.get("time_of_day")
        if isinstance(value, timedelta):
            seconds = int(value.total_seconds())
            value = f"{seconds // 3600:02d}:{(seconds % 3600) // 60:02d}"
        elif hasattr(value, "strftime"):
            value = value.strftime("%H:%M")
        else:
            value = str(value or "—")[:5]

        if rule["schedule_type"] == "daily":
            return f"Todos los días · {value}"
        labels = dict(WEEKDAY_NAMES)
        days = ", ".join(labels[day] for day in rule.get("weekdays", []))
        return f"{days or 'Sin días'} · {value}"

    @staticmethod
    def _action_label(rule):
        if rule["action_key"] == "set_state":
            verb = "Encender" if rule.get("target_state") else "Apagar"
            return f"{verb} · {rule.get('actuator_name') or rule.get('actuator_key')}"
        if rule["action_key"] == "run_for":
            return (
                f"Activar {rule.get('actuator_name') or rule.get('actuator_key')} "
                f"durante {rule.get('duration_seconds')} s"
            )
        return (
            f"Dosificar {rule.get('amount_ml')} ml · "
            f"{rule.get('nutrient_name') or rule.get('nutrient_key')}"
        )

    @staticmethod
    def _next_label(rule):
        value = rule.get("next_run_at")
        if not value:
            return "Sin ejecución pendiente"
        if isinstance(value, datetime):
            return local_time(value)
        return str(value)

    def _clear_rules(self):
        while self.rules_layout.count():
            item = self.rules_layout.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()

    def _rule_card(self, rule):
        card = QFrame()
        card.setProperty("uiCard", True)
        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 17, 20, 17)
        layout.setSpacing(12)

        heading = QHBoxLayout()
        name = QLabel(rule["name"])
        name.setProperty("uiRole", "sectionTitle")
        status = QLabel("Activa" if rule["is_enabled"] else "Pausada")
        status.setProperty(
            "status", "enabled" if rule["is_enabled"] else "disabled"
        )
        heading.addWidget(name, 1)
        heading.addWidget(status)
        layout.addLayout(heading)

        details = QHBoxLayout()
        details.setSpacing(16)
        for caption, value in (
            ("Acción", self._action_label(rule)),
            ("Calendario", self._schedule_label(rule)),
            ("Próxima", "No informada por API" if self._api_source is not None and not rule.get('next_run_at')
             else self._next_label(rule)),
        ):
            block = QVBoxLayout()
            block.setSpacing(3)
            label = QLabel(caption)
            label.setProperty("uiRole", "muted")
            content = QLabel(value)
            content.setWordWrap(True)
            block.addWidget(label)
            block.addWidget(content)
            details.addLayout(block, 1)
        layout.addLayout(details)

        actions = QHBoxLayout()
        actions.addStretch()
        for text, callback, variant in (
            ("Historial", lambda: self.show_history(rule), "outline"),
            ("Duplicar", lambda: self.duplicate_rule(rule), "outline"),
            ("Editar", lambda: self.edit_rule(rule), None),
            (
                "Pausar" if rule["is_enabled"] else "Activar",
                lambda: self.toggle_rule(rule),
                "primary",
            ),
            ("Eliminar", lambda: self.delete_rule(rule), "danger"),
        ):
            button = QPushButton(text)
            button.setObjectName(
                "AutomationToggleButton"
                if text in ("Pausar", "Activar")
                else ""
            )
            if variant:
                button.setProperty("variant", variant)
            button.setProperty("automationAction", True)
            if self._api_source is not None:
                button.setProperty('apiDefinitionWrite', text in ('Editar', 'Duplicar', 'Eliminar'))
                button.setProperty('apiExecutionHistory', text == 'Historial')
                button.setEnabled(False)
                if text not in ('Editar', 'Historial', 'Duplicar', 'Eliminar'):
                    button.setToolTip('Pendiente de integración API; no se usará el Core local.')
            button.clicked.connect(lambda _checked=False, cb=callback: cb())
            actions.addWidget(button)
        layout.addLayout(actions)
        return card

    def _update_stats(self):
        self.total_stat.value_label.setText(str(len(self.rules)))
        enabled = [rule for rule in self.rules if rule["is_enabled"]]
        self.enabled_stat.value_label.setText(str(len(enabled)))
        next_values = [
            rule.get("next_run_at")
            for rule in enabled
            if rule.get("next_run_at")
        ]
        if next_values:
            next_value = min(next_values)
            if isinstance(next_value, datetime):
                next_value = local_time(next_value)
            self.next_stat.value_label.setText(str(next_value))
        else:
            self.next_stat.value_label.setText("No informada por API" if self._api_source is not None else "Sin programar")

    def refresh_if_needed(self):
        try:
            same_owner = self._read_owner == self._user_id()
        except Exception:
            same_owner = False
        if not same_owner or self._last_refresh is None or monotonic() - self._last_refresh >= 10:
            self.refresh_async()

    def _loaded_rules(self, rules):
        self._read_status = "ready"
        self.refresh_button.setText("Actualizar")
        self.refresh_button.setEnabled(True)
        try:
            self._render_rules(rules)
            self._last_refresh = monotonic()
        except Exception as error:
            self._failed_rules(error)

    def _render_rules(self, rules):
        if not isinstance(rules, (list, tuple)):
            raise ValueError("Invalid rule list format")
        self._clear_rules()
        self.rules = list(rules)
        self._show_notice()
        self._update_stats()
        if not self.rules:
            self.rules_layout.addWidget(EmptyStateCard("Aún no hay automatizaciones", "Crea la primera regla. Se guardará pausada hasta que decidas activarla."))
        for rule in self.rules:
            self.rules_layout.addWidget(self._rule_card(rule))

    def _failed_rules(self, error):
        if self._api_source is not None:
            return APIAutomationViewMixin._failed_rules(self, error)
        self._read_status = "error"
        report_rule_failure(error, "automation", "refresh")
        self.refresh_button.setText("Actualizar")
        self.refresh_button.setEnabled(True)
        self._last_refresh = None
        self._clear_rules()
        self.rules = []
        self.total_stat.value_label.setText("—")
        self.enabled_stat.value_label.setText("—")
        self.next_stat.value_label.setText("No disponible")
        self.rules_layout.addWidget(EmptyStateCard(
            "Automatizaciones no disponibles", "Reintenta con Actualizar; no se ha confirmado una lista vacía.",
        ))
        self._show_notice("No fue posible cargar las automatizaciones. Comprueba la conexión y vuelve a intentar.", error=True)

    def _dialog_data(self, rule=None):
        context = self._interaction_context or self._capture_rule_context()
        list_actuators = self.actuator_repository.list_actuators
        list_nutrients = self.nutrient_repository.list_nutrients
        catalogs = self._load_editor_catalogs(
            lambda: (list_actuators(active_only=True), list_nutrients(active_only=True)), context,
        )
        if catalogs is None:
            return None
        self._require_rule_context(context)
        dialog = self._make_rule_dialog(lambda: AutomationDialog(
            self,
            *catalogs,
            rule,
        ))
        return self._run_rule_dialog(dialog, context, dialog.definition)

    def _save_api_definition(self, rule=None):
        controller = self._api_controller
        if controller is None or not controller.can_submit():
            return self._api_unavailable()
        try:
            context = self._interaction_context
            source, generation = self._api_source, context[0][0]
            catalogs = self._load_editor_catalogs(
                partial(source.editor_catalogs, expected_generation=generation), context)
            if catalogs is None:
                return
            self._require_rule_context(context)
            actuators, nutrients = catalogs
            if rule is not None:
                choices = ({n.nutrient_key for n in nutrients} if rule['action_key'] == 'nutrient_dose' else
                           {a.actuator_key for a in actuators if a.actuator_type != 'dosing_pump'})
                if (rule.get('nutrient_key') if rule['action_key'] == 'nutrient_dose' else rule['actuator_key']) not in choices:
                    raise APIError('invalid_response')
                if rule.get('duration_seconds') is not None and rule['duration_seconds'] > 4294967:
                    raise APIError('invalid_response')
            dialog = self._make_rule_dialog(lambda: AutomationDialog(
                self, [dict(name=a.name, actuator_key=a.actuator_key, actuator_type=a.actuator_type) for a in actuators],
                [dict(name=n.name, nutrient_key=n.nutrient_key) for n in nutrients], rule, api_mode=True))
            initial = definition_fields(dialog.definition(None), nutrients) if rule is not None else None
            value = self._run_rule_dialog(dialog, context,
                                          lambda _owner: definition_fields(dialog.definition(None), nutrients))
            if value is None:
                return
            self._require_rule_context(context)
            self._api_write_context = context
            self._api_write_notice = ''
            if rule is None:
                accepted = controller.request_create(value['name'], value['action'], value['schedule'])
            else:
                # Unchanged rendered fields do not rewrite subsecond timestamps.
                patch = {key: field for key, field in value.items() if field != initial[key]}
                if not patch:
                    self._api_write_context = None
                    return
                accepted = controller.request_update(rule['rule_uuid'], rule['version'], patch)
            if not accepted:
                self._api_write_context = None
            self._sync_api_actions()
        except Exception as error:
            self._error(self, error, 'edit' if rule else 'create')

    @rule_list_mutation
    def create_rule(self):
        if self._api_source is not None:
            return self._save_api_definition()
        try:
            definition = self._dialog_data()
            if definition is not None:
                self._require_rule_context()
                if self._defer_load:
                    self._start_rule_creation(self.service.create_automation, AutomationCreateSnapshot.capture(definition))
                    return
                self.service.create_automation(**definition)
                self.refresh()
        except Exception as error:
            self._error(self, error, "create")

    @rule_list_mutation
    def edit_rule(self, rule):
        if self._api_source is not None:
            return self._save_api_definition(dict(rule))
        try:
            rule = dict(rule)  # Keep the opened target/state, not a mutable card alias.
            definition = self._dialog_data(rule)
            if definition is not None:
                self._require_rule_context()
                if self._defer_load:
                    self._start_rule_edit(self.service.update_automation, AutomationEditSnapshot.capture(rule, definition))
                    return
                self.service.update_automation(rule["rule_uuid"], **definition)
                self.refresh()
        except Exception as error:
            self._error(self, error, "edit")

    @rule_list_mutation
    def toggle_rule(self, rule):
        if self._api_source is not None:
            return self._api_unavailable()
        try:
            self._require_rule_context()
            if self._defer_load:
                self._start_rule_toggle(self.service.set_enabled, AutomationToggleSnapshot.capture(rule))
                return
            self.service.set_enabled(rule["rule_uuid"], not rule["is_enabled"])
            self.refresh()
        except Exception as error:
            self._error(self, error, "toggle")

    @rule_list_mutation
    def duplicate_rule(self, rule):
        try:
            self._require_rule_context()
            if self._api_source is not None:
                controller = self._api_controller
                if controller is None or not controller.can_submit():
                    return self._api_unavailable()
                value = definition_fields(dict(rule))
                name = value['name'][:92] + ' (copia)'
                self._api_write_context, self._api_write_notice = self._interaction_context, ''
                if not controller.request_create(name, value['action'], value['schedule']):
                    self._api_write_context = None
                self._sync_api_actions()
                return
            if self._defer_load:
                self._start_rule_duplicate(self.service.duplicate, str(rule["rule_uuid"]))
                return
            self.service.duplicate(rule["rule_uuid"])
            self.refresh()
        except Exception as error:
            self._error(self, error, "duplicate")

    @rule_list_mutation
    def delete_rule(self, rule):
        if self._api_source is not None and (self._api_controller is None or not self._api_controller.can_submit()):
            return self._api_unavailable()
        try:
            target = dict(rule)
            snapshot = AutomationDeleteSnapshot.capture(target) if self._defer_load and self._api_source is None else None
            answer = self._run_rule_confirmation(
                exec_message_box, self, "Eliminar automatización",
                f"¿Eliminar ‘{target['name']}’? El historial se conservará.",
                icon=QMessageBox.Question, buttons=QMessageBox.Yes | QMessageBox.No,
                default_button=QMessageBox.No,
            )
            if answer != QMessageBox.Yes:
                return
            self._require_rule_context()
            if self._api_source is not None:
                self._api_write_context, self._api_write_notice = self._interaction_context, ''
                if not self._api_controller.request_delete(target['rule_uuid'], target['version']):
                    self._api_write_context = None
                self._sync_api_actions()
                return
            if self._defer_load:
                self._start_rule_delete(self.service.delete, snapshot)
                return
            self.service.delete(target["rule_uuid"])
            self.refresh()
        except Exception as error:
            self._error(self, error, "delete")

    def show_history(self, rule=None):
        if self._api_source is not None and not self._api_history_allowed():
            return
        if self._active_rule_dialog is not None or self._mutation_active or self._rule_write_pending:
            return
        self._history_dialog = None
        try:
            context = self._capture_rule_context()
            self._show_history(rule, context)
        except Exception as error:
            self._error(self, error, "history")
        finally:
            if self._history_dialog is not None:
                self._cleanup_rule_dialog(self._history_dialog, delete=True)
            self._history_dialog = None

    def _show_history(self, rule, context):
        if self._api_source is not None:
            return self._show_api_history(rule, context)
        if self._defer_load:
            query = self.service.list_history
            rule_uuid = rule["rule_uuid"] if rule else None
            dialog = self._make_rule_dialog(lambda: RuleExecutionHistoryDialog(
                self, lambda: query(rule_uuid=rule_uuid, limit=200), context, rule,
            ))
            self._history_dialog = dialog
            self._run_rule_dialog(dialog, context)
            return
        rows = self.service.list_history(
            rule_uuid=rule["rule_uuid"] if rule else None, limit=200,
        )

        self._require_rule_context(context)

        dialog = QDialog(self)
        self._history_dialog = dialog
        configure_modal_window(dialog)
        dialog.setWindowTitle(
            f"Historial · {rule['name']}"
            if rule
            else "Historial de automatizaciones"
        )
        dialog.resize(960, 520)
        layout = QVBoxLayout(dialog)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(14)
        layout.addWidget(TitleBar(dialog))

        body = QVBoxLayout()
        body.setContentsMargins(24, 8, 24, 22)
        body.setSpacing(14)

        title = QLabel(
            f"Historial de {rule['name']}"
            if rule
            else "Historial de automatizaciones"
        )
        title.setProperty("uiRole", "pageTitle")
        body.addWidget(title)

        if rows:
            table = QTableWidget(len(rows), 4)
            table.setHorizontalHeaderLabels(
                (
                    "Programada",
                    "Regla",
                    "Acción",
                    "Resultado",
                )
            )
            table.horizontalHeader().setSectionResizeMode(QHeaderView.Stretch)
            table.setEditTriggers(QTableWidget.NoEditTriggers)
            for row_index, execution in enumerate(rows):
                values = (
                    local_time(execution["scheduled_for"]),
                    execution["rule_name"],
                    execution_action(execution),
                    execution_result(execution),
                )
                for column, value in enumerate(values):
                    item = QTableWidgetItem(str(value))
                    item.setToolTip("Orden enviada no significa ejecución confirmada." if column == 3 and execution["status_key"] == "dispatched" else str(value))
                    table.setItem(row_index, column, item)
            table.verticalHeader().hide()
            table.resizeRowsToContents()
            body.addWidget(table)
        else:
            body.addWidget(
                EmptyStateCard(
                    "Aún no hay ejecuciones",
                    "El historial aparecerá cuando una automatización llegue a su horario.",
                )
            )

        close_button = QPushButton("Cerrar")
        close_button.setProperty("variant", "primary")
        close_button.clicked.connect(dialog.accept)
        body.addWidget(close_button, alignment=Qt.AlignRight)
        layout.addLayout(body)
        self._run_rule_dialog(dialog, context)
