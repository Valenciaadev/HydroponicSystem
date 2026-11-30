from decimal import Decimal
from functools import partial

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QPixmap
from PyQt5.QtWidgets import (
    QComboBox,
    QDialog,
    QDoubleSpinBox,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpinBox,
    QVBoxLayout,
    QWidget,
)

from models.repositories.actuator_repository import ActuatorRepository
from models.repositories.sensor_repository import SensorRepository
from services.smart_rule_service import SmartRuleService
from controllers.api_smart_rule_controller import APISmartRuleController
from services.api_client import APIError
from services.api_smart_rules import _fields
from views.api_smart_rule import APISmartRuleViewMixin
from views.display import sharp_pixmap
from views.title_bar import TitleBar
from views.rule_errors import RuleInteractionExpired, public_rule_error, report_rule_failure
from views.ui_components import EmptyStateCard, configure_modal_window, exec_message_box
from views.display import available_screen_size
from views.rule_reads import RuleReadLifecycle, rule_list_mutation
from views.rule_writes import (
    SmartRuleCreateSnapshot, SmartRuleEditSnapshot,
    SmartRuleToggleSnapshot, SmartRuleDeleteSnapshot,
)


_ALLOWED_ACTUATOR_TYPES = {"water_pump", "light", "fan"}


class SmartRuleDialog(QDialog):
    """Compact editor for the choices an operator can meaningfully control."""

    def __init__(self, parent, sensors, actuators, rule=None, *, api_mode=False):
        super().__init__(parent)
        self._api_mode = api_mode
        self.rule = rule or {}
        configure_modal_window(self)
        self.setWindowTitle("Editar regla inteligente" if rule else "Nueva regla inteligente")
        self.setMinimumWidth(660)
        self.setMaximumWidth(760)

        root = QVBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(TitleBar(self))

        body = QVBoxLayout()
        body.setContentsMargins(28, 22, 28, 24)
        body.setSpacing(14)

        title = QLabel("Editar regla inteligente" if rule else "Crear regla inteligente")
        title.setProperty("uiRole", "pageTitle")
        body.addWidget(title)
        hint = QLabel(
            "Elige una medición, un umbral y la respuesta. HydroBox administra "
            "la ejecución segura y nunca dosifica nutrientes desde estas reglas."
        )
        hint.setProperty("uiRole", "muted")
        hint.setWordWrap(True)
        body.addWidget(hint)

        card = QFrame()
        card.setProperty("uiCard", True)
        form = QFormLayout(card)
        form.setContentsMargins(20, 18, 20, 18)
        form.setHorizontalSpacing(18)
        form.setVerticalSpacing(11)
        form.setLabelAlignment(Qt.AlignLeft | Qt.AlignVCenter)

        self.name = QLineEdit()
        self.name.setMaxLength(100)
        self.name.setPlaceholderText("Ej. Ventilar por temperatura alta")
        form.addRow("Nombre", self.name)

        self.sensor = QComboBox()
        for item in sensors:
            label = item["name"]
            if item.get("unit_symbol"):
                label += f" ({item['unit_symbol']})"
            self.sensor.addItem(label, item["sensor_key"])
        form.addRow("Medición", self.sensor)

        self.direction = QComboBox()
        self.direction.addItem("Sube hasta o supera", "above")
        self.direction.addItem("Baja hasta o queda por debajo", "below")
        form.addRow("Condición", self.direction)

        if api_mode:
            self.threshold = QLineEdit('0.0000')
            self.threshold.setMaxLength(64)  # Keep over-precision visible for validation, never trim to a valid prefix.
            self.threshold.setPlaceholderText('Hasta 4 decimales, con punto')
        else:
            self.threshold = QDoubleSpinBox()
            self.threshold.setRange(-99999999.9999, 99999999.9999)
            self.threshold.setDecimals(2)
            self.threshold.setSingleStep(0.5)
        form.addRow("Umbral", self.threshold)

        self.actuator = QComboBox()
        for item in actuators:
            if item["actuator_type"] in _ALLOWED_ACTUATOR_TYPES:
                self.actuator.addItem(item["name"], item["actuator_key"])
        form.addRow("Actuador", self.actuator)

        self.active_state = QComboBox()
        self.active_state.addItem("Encender", 1)
        self.active_state.addItem("Apagar", 0)
        form.addRow("Cuando se cumpla", self.active_state)
        self.form_pair = QHBoxLayout()
        self.form_pair.setSpacing(16)
        self.form_pair.addWidget(card, 1)
        body.addLayout(self.form_pair)

        self.advanced_button = QPushButton("Mostrar ajustes avanzados")
        self.advanced_button.setProperty("variant", "outline")
        self.advanced_button.clicked.connect(self._toggle_advanced)
        body.addWidget(self.advanced_button, alignment=Qt.AlignLeft)

        self.advanced_card = QFrame()
        self.advanced_card.setProperty("uiCard", True)
        advanced = QFormLayout(self.advanced_card)
        advanced.setContentsMargins(20, 16, 20, 16)
        advanced.setHorizontalSpacing(18)
        advanced.setVerticalSpacing(9)

        if api_mode:
            self.hysteresis = QLineEdit('0.5000')
            self.hysteresis.setMaxLength(64)
            self.hysteresis.setPlaceholderText('Hasta 4 decimales, con punto')
        else:
            self.hysteresis = QDoubleSpinBox()
            self.hysteresis.setRange(0, 99999999.9999)
            self.hysteresis.setDecimals(2)
            self.hysteresis.setValue(0.5)
        advanced.addRow("Margen anti-oscilación", self.hysteresis)
        self.debounce = self._seconds(0, 3600, 30)
        advanced.addRow("Persistencia de condición", self.debounce)
        self.cooldown = self._seconds(0, 86400, 300)
        advanced.addRow("Espera entre activaciones", self.cooldown)
        self.freshness = self._seconds(1, 3600, 120)
        advanced.addRow("Antigüedad máxima del dato", self.freshness)
        self.priority = QSpinBox()
        self.priority.setRange(0, 100)
        self.priority.setValue(50)
        advanced.addRow("Prioridad", self.priority)
        self.advanced_card.hide()
        self.form_pair.addWidget(self.advanced_card, 1)

        self.validation_message = QLabel()
        self.validation_message.setProperty("notice", "error")
        self.validation_message.setWordWrap(True)
        self.validation_message.hide()
        body.addWidget(self.validation_message)

        actions = QHBoxLayout()
        status = QLabel(
            "Los cambios se guardan pausados." if not rule else
            "Guardar no activa la regla." if api_mode else
            "Se conservará el estado actual al guardar."
        )
        status.setProperty("uiRole", "muted")
        actions.addWidget(status, 1)
        cancel = QPushButton("Cancelar")
        cancel.setProperty("variant", "outline")
        cancel.clicked.connect(self.reject)
        save = QPushButton("Guardar regla")
        save.setProperty("variant", "primary")
        save.clicked.connect(self._validate_and_accept)
        actions.addWidget(cancel)
        actions.addWidget(save)
        body.addLayout(actions)
        root.addLayout(body)

        if rule:
            self._load(rule)

    @staticmethod
    def _seconds(minimum, maximum, value):
        field = QSpinBox()
        field.setRange(minimum, maximum)
        field.setValue(value)
        field.setSuffix(" s")
        return field

    @staticmethod
    def _select(combo, value):
        index = combo.findData(value)
        if index >= 0:
            combo.setCurrentIndex(index)

    def _load(self, rule):
        self.name.setText(rule["name"])
        self._select(self.sensor, rule["sensor_key"])
        self._select(self.direction, rule["direction_key"])
        if self._api_mode:
            self.threshold.setText(format(rule['threshold_value'], 'f'))
        else:
            self.threshold.setValue(float(rule["threshold_value"]))
        self._select(self.actuator, rule["actuator_key"])
        self._select(self.active_state, int(rule["active_state"]))
        if self._api_mode:
            self.hysteresis.setText(format(rule['hysteresis'], 'f'))
        else:
            self.hysteresis.setValue(float(rule["hysteresis"]))
        self.debounce.setValue(int(rule["debounce_seconds"]))
        self.cooldown.setValue(int(rule["cooldown_seconds"]))
        self.freshness.setValue(int(rule["freshness_seconds"]))
        self.priority.setValue(int(rule["priority"]))

    def _toggle_advanced(self):
        visible = self.advanced_card.isHidden()
        width = available_screen_size(self).width() - 48
        self.setMinimumWidth(min(1100 if visible else 660, width))
        self.setMaximumWidth(min(1200 if visible else 760, width))
        self.advanced_card.setVisible(visible)
        self.advanced_button.setText(
            "Ocultar ajustes avanzados" if visible else "Mostrar ajustes avanzados"
        )
        self.adjustSize()

    def _validate_and_accept(self):
        message = None
        if not self.name.text().strip():
            message = "Escribe un nombre para identificar la regla."
        elif not self.sensor.currentData():
            message = "No hay sensores activos disponibles."
        elif not self.actuator.currentData():
            message = "No hay actuadores compatibles disponibles."
        elif self._api_mode:
            try:
                self.definition(None)
            except APIError:
                message = 'Revisa los valores: usa punto y hasta cuatro decimales, sin exponentes ni redondeo.'
        if message:
            self.validation_message.setText(message)
            self.validation_message.show()
            return
        self.validation_message.hide()
        self.accept()

    def definition(self, created_by_user_id):
        active = int(self.active_state.currentData())
        if self._api_mode:
            return _fields(dict(name=self.name.text().strip(), sensor_key=self.sensor.currentData(),
                                direction=self.direction.currentData(), threshold=self.threshold.text(),
                                hysteresis=self.hysteresis.text(), debounce_seconds=self.debounce.value(),
                                cooldown_seconds=self.cooldown.value(), freshness_seconds=self.freshness.value(),
                                priority=self.priority.value(), actuator_key=self.actuator.currentData(),
                                active_state=active, inactive_state=1 - active), partial=False)
        return {
            "name": self.name.text().strip(),
            "sensor_key": self.sensor.currentData(),
            "direction_key": self.direction.currentData(),
            "threshold_value": Decimal(str(self.threshold.value())),
            "hysteresis": Decimal(str(self.hysteresis.value())),
            "debounce_seconds": self.debounce.value(),
            "cooldown_seconds": self.cooldown.value(),
            "freshness_seconds": self.freshness.value(),
            "priority": self.priority.value(),
            "actuator_key": self.actuator.currentData(),
            "active_state": active,
            "inactive_state": 1 - active,
            "is_enabled": bool(self.rule.get("is_enabled", False)),
            "created_by_user_id": created_by_user_id,
        }


class SmartRuleView(APISmartRuleViewMixin, RuleReadLifecycle, QWidget):
    _rule_query_name = "list_rules"
    _rule_component = "smart_rules"

    def __init__(
        self,
        parent_app,
        embed=False,
        *,
        service=None,
        sensor_repository=None,
        actuator_repository=None,
        defer_load=False,
        api_source=None,
        api_controller=None,
    ):
        super().__init__(parent_app if not embed else None)
        self.parent_app = parent_app
        self._api_source, self._api_controller = api_source, api_controller
        if api_controller is not None and (api_source is None
                or not isinstance(api_controller, APISmartRuleController)
                or api_controller.session is not api_source.session):
            raise ValueError('Smart Rule reads and writes must share one API session.')
        self._api_write_context, self._api_write_notice = None, ''
        self.service = (service or SmartRuleService()) if api_source is None else None
        self.sensor_repository = (sensor_repository or SensorRepository()) if api_source is None else None
        self.actuator_repository = (actuator_repository or ActuatorRepository()) if api_source is None else None
        defer_load = defer_load or api_source is not None
        self.rules = []
        self._init_rule_reads(defer_load)

        root = QVBoxLayout(self)
        root.setContentsMargins(9, 9, 9, 9)
        self.page_card = QFrame()
        self.page_card.setProperty("uiCard", True)
        page = QVBoxLayout(self.page_card)
        page.setContentsMargins(20, 36, 20, 20)
        page.setSpacing(16)
        root.addWidget(self.page_card)

        header = QHBoxLayout()
        heading = QVBoxLayout()
        title_row = QHBoxLayout()
        icon = QLabel()
        pixmap = QPixmap("assets/icons/sensors-white.svg")
        if not pixmap.isNull():
            icon.setPixmap(sharp_pixmap("assets/icons/sensors-white.svg", 28, self))
        icon.setFixedSize(38, 32)
        title = QLabel("Reglas inteligentes")
        title.setProperty("uiRole", "pageTitle")
        title_row.addWidget(icon)
        title_row.addWidget(title)
        title_row.addStretch()
        heading.addLayout(title_row)
        read_only = api_source is not None and api_controller is None
        subtitle = QLabel("Consulta las condiciones y acciones configuradas para el sitio." if read_only else
                          "Enciende o apaga un equipo cuando una medición alcance el valor que elijas.")
        subtitle.setWordWrap(True)
        subtitle.setProperty("uiRole", "muted")
        heading.addWidget(subtitle)
        header.addLayout(heading, 1)
        refresh = QPushButton("Actualizar")
        self.refresh_button = refresh
        refresh.clicked.connect(self.refresh_async)
        create = QPushButton("Nueva regla")
        self.create_button = create
        create.setProperty("variant", "primary")
        # Keep the Qt checked flag out of the domain interaction arguments.
        create.clicked.connect(lambda _checked=False: self.create_rule())
        header.addWidget(refresh)
        header.addWidget(create)
        create.setVisible(not read_only)
        page.addLayout(header)

        self.notice = QLabel()
        self.notice.setWordWrap(True)
        self.notice.hide()
        page.addWidget(self.notice)

        self.scroll = QScrollArea()
        self.scroll.setWidgetResizable(True)
        self.scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.container = QWidget()
        self.rules_container = self.container
        self.container.setStyleSheet("background: transparent;")
        self.rules_layout = QVBoxLayout(self.container)
        self.rules_layout.setContentsMargins(0, 0, 8, 0)
        self.rules_layout.setSpacing(12)
        self.rules_layout.setAlignment(Qt.AlignTop)
        self.scroll.setWidget(self.container)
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

    def _user_id(self):
        if self._api_source is not None:
            return self._api_source.context()
        getter = getattr(self.parent_app, "get_authenticated_user_id", None)
        return getter() if callable(getter) else None

    def _clear_rules(self):
        while self.rules_layout.count():
            item = self.rules_layout.takeAt(0)
            if item.widget() is not None:
                item.widget().hide()
                item.widget().deleteLater()

    def _show_notice(self, text=None, *, error=False):
        if text is None:
            self.notice.hide()
            return
        self.notice.setProperty("notice", "error" if error else "info")
        self.notice.setText(text)
        self.notice.style().unpolish(self.notice)
        self.notice.style().polish(self.notice)
        self.notice.show()

    @staticmethod
    def _error(parent, error, operation="mutation"):
        if parent._api_source is not None and not isinstance(error, RuleInteractionExpired):
            parent._show_notice('No fue posible completar esta acción mediante la API. No se reintentó el guardado.', error=True)
            return
        if isinstance(error, RuleInteractionExpired):
            parent._notify_rule_context_expired(error)
            return
        report_rule_failure(error, "smart_rules", operation)
        exec_message_box(parent, "Reglas inteligentes", public_rule_error(error, "smart_rules", operation), icon=QMessageBox.Critical)

    def _loaded_rules(self, rules):
        self._read_status = "ready"
        self.refresh_button.setText("Actualizar")
        self.refresh_button.setEnabled(True)
        try:
            self._render_rules(rules)
        except Exception as error:
            self._failed_rules(error)

    def _render_rules(self, rules):
        if not isinstance(rules, (list, tuple)):
            raise ValueError("Invalid rule list format")
        self._clear_rules()
        self.rules = list(rules)
        self._show_notice()
        if not rules:
            self.rules_layout.addWidget(EmptyStateCard("Aún no hay reglas inteligentes",
                'Crea una regla; se guardará pausada. La activación por API aún no está disponible.'
                if self._api_source is not None else
                "Crea una regla; se guardará pausada hasta que decidas activarla."))
        for rule in rules:
            self.rules_layout.addWidget(self._rule_card(rule))

    def _failed_rules(self, error):
        if self._api_source is not None:
            return APISmartRuleViewMixin._failed_rules(self, error)
        self._read_status = "error"
        report_rule_failure(error, "smart_rules", "refresh")
        self.refresh_button.setText("Actualizar")
        self.refresh_button.setEnabled(True)
        self._clear_rules()
        self.rules = []
        self.rules_layout.addWidget(EmptyStateCard("Reglas no disponibles", "Reintenta con Actualizar; no se ha confirmado una lista vacía."))
        self._show_notice("No fue posible cargar las reglas. Comprueba la conexión y Core v7, y vuelve a intentar.", error=True)

    def _rule_card(self, rule):
        card = QFrame()
        card.setProperty("uiCard", True)
        card.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        layout = QVBoxLayout(card)
        layout.setContentsMargins(20, 16, 20, 16)
        layout.setSpacing(11)
        heading = QHBoxLayout()
        name = QLabel(rule["name"])
        name.setTextFormat(Qt.PlainText)
        name.setProperty("uiRole", "sectionTitle")
        status = QLabel("Activa" if rule["is_enabled"] else "Pausada")
        status.setProperty("status", "enabled" if rule["is_enabled"] else "disabled")
        heading.addWidget(name, 1)
        heading.addWidget(status)
        layout.addLayout(heading)

        direction = "≥" if rule["direction_key"] == "above" else "≤"
        sensor = rule.get("sensor_name") or rule["sensor_key"]
        unit = rule.get("unit_symbol") or ""
        actuator = rule.get("actuator_name") or rule["actuator_key"]
        action = "Encender" if rule["active_state"] else "Apagar"
        number = self._api_number if self._api_source is not None else self._number
        details = QLabel(
            f"Si {sensor} {direction} {number(rule['threshold_value'])} {unit} "
            f"→ {action.lower()} {actuator}"
        )
        details.setWordWrap(True)
        layout.addWidget(details)
        policy = QLabel(
            f"Margen {number(rule['hysteresis'])} · persistencia "
            f"{rule['debounce_seconds']} s · espera {rule['cooldown_seconds']} s · "
            f"prioridad {rule['priority']}"
        )
        policy.setProperty("uiRole", "muted")
        policy.setWordWrap(True)
        layout.addWidget(policy)

        if self._api_source is not None and self._api_controller is None:
            return card

        actions = QHBoxLayout()
        actions.addStretch()
        edit = QPushButton("Editar")
        edit.clicked.connect(lambda: self.edit_rule(rule))
        toggle = QPushButton("Pausar" if rule["is_enabled"] else "Activar")
        toggle.setProperty("variant", "primary")
        toggle.clicked.connect(lambda: self.toggle_rule(rule))
        delete = QPushButton("Eliminar")
        delete.setProperty("variant", "danger")
        delete.clicked.connect(lambda: self.delete_rule(rule))
        if self._api_source is not None:
            for button in (edit, delete):
                button.setProperty('apiDefinitionWrite', not rule['is_enabled'])
                if rule['is_enabled']:
                    button.setToolTip('Solo se pueden editar o eliminar reglas pausadas mediante la API.')
            toggle.setToolTip('La activación y pausa por API todavía no están disponibles.')
        actions.addWidget(edit)
        actions.addWidget(toggle)
        actions.addWidget(delete)
        layout.addLayout(actions)
        return card

    @staticmethod
    def _number(value):
        return f"{Decimal(str(value)):.2f}".rstrip("0").rstrip(".")

    @staticmethod
    def _api_number(value):
        return format(value, '.4f').rstrip('0').rstrip('.')

    def _save_api_definition(self, rule=None):
        controller = self._api_controller
        if controller is None or not controller.can_submit() or (rule is not None and rule['is_enabled']):
            return self._api_unavailable()
        try:
            context = self._interaction_context
            source, generation = self._api_source, context[0][0]
            catalogs = self._load_editor_catalogs(partial(source.editor_catalogs, expected_generation=generation), context)
            if catalogs is None:
                return
            self._require_rule_context(context)
            sensors, actuators = catalogs
            if rule is not None and (rule['sensor_key'] not in {s.sensor_key for s in sensors}
                                     or rule['actuator_key'] not in {a.actuator_key for a in actuators}):
                raise APIError('invalid_response')  # Never silently substitute inactive/missing choices.
            dialog = self._make_rule_dialog(lambda: SmartRuleDialog(
                self, [dict(name=s.name, sensor_key=s.sensor_key, unit_symbol=s.unit_symbol) for s in sensors],
                [dict(name=a.name, actuator_key=a.actuator_key, actuator_type=a.actuator_type) for a in actuators],
                rule, api_mode=True))
            initial = dialog.definition(None) if rule is not None else None
            value = self._run_rule_dialog(dialog, context, lambda _owner: dialog.definition(None))
            if value is None:
                return
            self._require_rule_context(context)
            self._api_write_context, self._api_write_notice = context, ''
            if rule is None:
                accepted = controller.request_create(value)
            else:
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

    def _dialog_data(self, rule=None):
        context = self._interaction_context or self._capture_rule_context()
        list_sensors = self.sensor_repository.list_sensors
        list_actuators = self.actuator_repository.list_actuators
        catalogs = self._load_editor_catalogs(
            lambda: (list_sensors(active_only=True), list_actuators(active_only=True)), context,
        )
        if catalogs is None:
            return None
        self._require_rule_context(context)
        dialog = self._make_rule_dialog(lambda: SmartRuleDialog(
            self,
            *catalogs,
            rule,
        ))
        return self._run_rule_dialog(dialog, context, dialog.definition)

    @rule_list_mutation
    def create_rule(self):
        if self._api_source is not None:
            return self._save_api_definition()
        try:
            definition = self._dialog_data()
            if definition is not None:
                self._require_rule_context()
                if self._defer_load:
                    self._start_smart_rule_creation(self.service.create_rule, SmartRuleCreateSnapshot.capture(definition))
                    return
                self.service.create_rule(**definition)
                self.refresh()
        except Exception as error:
            self._error(self, error, "create")

    @rule_list_mutation
    def edit_rule(self, rule):
        if self._api_source is not None:
            return self._save_api_definition(dict(rule))
        try:
            rule = dict(rule)  # Target/version/state belong to the opened editor, not a mutable card.
            definition = self._dialog_data(rule)
            if definition is not None:
                self._require_rule_context()
                if self._defer_load:
                    self._start_smart_rule_edit(self.service.update_rule, SmartRuleEditSnapshot.capture(rule, definition))
                    return
                self.service.update_rule(
                    rule["rule_uuid"], expected_version=rule["version"], **definition
                )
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
                self._start_smart_rule_toggle(self.service.set_enabled, SmartRuleToggleSnapshot.capture(rule))
                return
            self.service.set_enabled(
                rule["rule_uuid"], not rule["is_enabled"], expected_version=rule["version"]
            )
            self.refresh()
        except Exception as error:
            self._error(self, error, "toggle")

    @rule_list_mutation
    def delete_rule(self, rule):
        if self._api_source is not None and (self._api_controller is None
                or not self._api_controller.can_submit() or rule['is_enabled']):
            return self._api_unavailable()
        try:
            target = dict(rule)
            snapshot = SmartRuleDeleteSnapshot.capture(target) if self._defer_load and self._api_source is None else None
            answer = self._run_rule_confirmation(
                exec_message_box, self, "Eliminar regla inteligente",
                (f"¿Eliminar la definición pausada ‘{target['name']}’? No confirma la cancelación de acciones ya despachadas."
                 if self._api_source is not None else
                 f"¿Eliminar ‘{target['name']}’? El equipo dejará de usarla cuando reciba la siguiente actualización."),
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
                self._start_smart_rule_delete(self.service.delete, snapshot)
                return
            self.service.delete(target["rule_uuid"], expected_version=target["version"])
            self.refresh()
        except Exception as error:
            self._error(self, error, "delete")
