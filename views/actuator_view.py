from PyQt5 import sip
from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtCore import QTimer, Qt, pyqtSlot
from PyQt5.QtGui import QPixmap

from views.actuator_info_dialog import ActuatorInfoDialog, api_actuator_fields
from views.actuator_management_dialog import ActuatorManagementDialog
from models.repositories.actuator_repository import ActuatorRepository
from services.actuator_command_service import ActuatorCommandService
from services.operational_status import OperationalStatusService, StatusPresentation
from views.operational_status import (
    OperationalStatusBanner,
    OperationalStatusLabel,
)
from views.display import sharp_pixmap
from views.background import BackgroundCall
from views.ui_components import EmptyStateCard, exec_message_box
from views.control_errors import report_control_failure
from controllers.control_controller import ControlController
from controllers.api_control_controller import APIControlController
from services.control_catalog import read_control_catalog
from services.control_reads import read_control_state
from functools import partial


ACTUATOR_ICONS = {
    "flora_grow_pump": "assets/img/floragro_pump.png",
    "flora_micro_pump": "assets/img/floramicro_pump.png",
    "flora_bloom_pump": "assets/img/florabloom_pump.png",
    "water_pump": "assets/img/water_pump.png",
    "led_lamp": "assets/img/led_lamp.png",
    "fan": "assets/img/fan.png",
}

_INVALID_CONTROL_USER = object()


class ActuatorView(QWidget):
    def __init__(
        self,
        parent_app,
        embed=False,
        allow_dose_management=False,
        can_control=True,
        actuator_repository=None,
        status_service=None,
        *, api_source=None, api_controller=None,
    ):
        super().__init__(parent_app)
        self.parent_app = parent_app
        self._api_source = api_source
        if api_controller is not None and (api_source is None
                or not isinstance(api_controller, APIControlController)
                or api_controller.session is not api_source.session):
            raise ValueError('API control and monitoring must share one session.')
        self._api_controller = api_controller
        self._api_intent = self._api_intent_context = None
        self._api_read_ready = False
        self._api_context = None
        self._api_catalog = None
        self.allow_dose_management = allow_dose_management and (api_source is None or api_controller is not None)
        self.can_control = bool(can_control) and (api_source is None or api_controller is not None)
        controller = getattr(parent_app, "control_controller", None) if api_source is None else None
        self.control_controller = controller if isinstance(controller, ControlController) else None
        self._control_session = controller.state.session if self.control_controller else None
        self._active_catalog_loaded = False
        self._control_read_ready = False
        self._control_user_id = self._capture_control_user_id()
        self._control_expired = False
        self._control_page_active = True
        self._control_revision = 0
        self._toggle_pending = False
        self._edge_controls = []
        self._actuator_widgets = {}
        self._toggle_buttons = {}
        self._toggle_updaters = {}
        self._active_dialog = None
        self._status_reader = BackgroundCall(self)
        self._catalog_reader = BackgroundCall(self)

        self.actuator_repository = (actuator_repository or ActuatorRepository()) if api_source is None else None
        self.status_service = status_service or OperationalStatusService()
        self.actuator_command_service = None if api_source is not None else ActuatorCommandService(
            self.actuator_repository
        )

        # Compatibility placeholders for the existing closeEvent.
        # No legacy DB connection is opened anymore.
        self.conn = None
        self.cursor = None

        self.init_ui()

        # Edge availability may change while this view is open.
        self._edge_refresh_timer = QTimer(self)
        self._edge_refresh_timer.setInterval(1000)
        self._edge_refresh_timer.timeout.connect(
            self._refresh_edge_controls
        )
        self._edge_refresh_timer.start()
        self._refresh_edge_controls()

        self._operational_refresh_timer = QTimer(self)
        self._operational_refresh_timer.setInterval(5000)
        self._operational_refresh_timer.timeout.connect(
            self.refresh_operational_status_async
        )
        self._operational_refresh_timer.start()
        if self._api_controller is not None:
            self._api_controller.changed.connect(self._api_control_changed)
            self._api_controller.completed.connect(self._api_control_completed)
        if self.control_controller is not None:
            self.control_controller.state_changed.connect(self._control_state_changed)
            self.control_controller.reconciled.connect(self._control_reconciled)
            self.refresh_operational_status_async()
        else:
            self.refresh_operational_status()

    def _edge_available(self):
        if self._api_source is not None:
            return False
        checker = getattr(
            self.parent_app,
            "edge_available",
            None
        )

        try:
            return bool(checker and checker())
        except Exception:
            return False

    def _register_edge_control(self, widget):
        self._edge_controls.append(widget)
        self._refresh_edge_controls()

    def _capture_control_user_id(self):
        if self._api_source is not None:
            return _INVALID_CONTROL_USER
        try:
            getter = getattr(self.parent_app, "get_authenticated_user_id", None)
            user_id = getter() if callable(getter) else None
        except Exception:
            return _INVALID_CONTROL_USER
        # Preserve the existing anonymous development toggle contract. Unlike
        # a dose, set_state also permits None; never invent a Core identity.
        if user_id is None or (type(user_id) is int and user_id > 0):
            return user_id
        return _INVALID_CONTROL_USER

    def _control_context_current(self):
        if sip.isdeleted(self) or self._control_expired:
            return False
        if (self._control_user_id is _INVALID_CONTROL_USER
                or self._capture_control_user_id() != self._control_user_id
                or (self.control_controller is not None and (
                    self._control_session is not self.control_controller.state.session
                    or self.control_controller.state.closing))):
            self._control_expired = True
            self._control_revision += 1
            return False
        return self._control_page_active

    def _toggle_context_current(self, actuator_key, button, revision):
        return (self._control_context_current()
                and revision == self._control_revision
                and not sip.isdeleted(button)
                and self._toggle_buttons.get(actuator_key) is button)

    def _refresh_edge_controls(self):
        if self._api_source is not None:
            # API capability does not consult a Core actor or physical gateway.
            for widget in self._edge_controls:
                scope = 'command:write' if widget in self._toggle_buttons.values() else 'dosing:write'
                enabled = self._api_write_ready(scope)
                widget.setEnabled(enabled)
                widget.setCursor(Qt.PointingHandCursor if enabled else Qt.ForbiddenCursor)
                widget.setToolTip('' if enabled else 'Control API no disponible: revisando sesión, permisos o solicitud en curso.')
            if self._api_context is not None:
                try:
                    current = self._api_source.context() == self._api_context
                except Exception:
                    current = False
                if not current:
                    self._clear_api_actuators(close_dialog=True)
            return
        available = self._edge_available()
        current = self._control_context_current()
        busy = self._toggle_pending
        if self.control_controller is not None:
            state = self.control_controller.state
            busy = busy or state.busy or state.executor.barrier or state.closing or not self._control_read_ready
            current = current and self._control_session is not None
            if current:
                current = self._control_session.role_key == "administrator"
        enabled = available and self.can_control and current and not busy
        valid_controls = []

        for widget in self._edge_controls:
            try:
                widget.setEnabled(enabled)
                widget.setCursor(
                    Qt.PointingHandCursor
                    if enabled
                    else Qt.ForbiddenCursor
                )
                widget.setToolTip(
                    ""
                    if enabled
                    else (
                        "Hay una solicitud en curso."
                        if busy
                        else "La sesión o la vista cambió. Vuelve a abrir el panel."
                        if not current
                        else "Tu rol no permite mutaciones físicas."
                        if not self.can_control
                        else "No hay conexión con el equipo. Control deshabilitado."
                    )
                )
                valid_controls.append(widget)
            except RuntimeError:
                # El widget ya fue destruido por Qt.
                pass

        self._edge_controls = valid_controls

    def init_ui(self):
        self.setStyleSheet("""
            QLabel#Title {
                font-size: 28px;
                font-weight: bold;
                color: white;
                margin-left: 3px;
            }
            QLabel#Subtitle {
                font-size: 16px;
                font-weight: bold;
                color: white;
            }
            QPushButton {
                padding: 8px 16px;
                border-radius: 20px;
                background-color: #7FD1B9;
                color: black;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #6fc9a9;
            }
        """)

        main_layout = QVBoxLayout(self)

        actuators_frame = QFrame()
        actuators_frame.setStyleSheet("background-color: #28243C; border-radius: 15px;")
        actuators_layout = QVBoxLayout(actuators_frame)
        actuators_layout.setContentsMargins(20, 20, 20, 20)

        icon_path = "assets/icons/actuators-white.svg"
        icon_label = QLabel()
        icon_pixmap = QPixmap(icon_path)
        if icon_pixmap.isNull():
            print(f"⚠️ No se pudo cargar el ícono: {icon_path}")
        icon_label.setPixmap(sharp_pixmap(icon_path, 28, self))
        icon_label.setContentsMargins(10, 0, 0, 0)
        icon_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Minimum)
        icon_label.setAlignment(Qt.AlignCenter)

        actuators_title = QLabel("Actuadores")
        actuators_title.setObjectName("Title")

        top_layout = QHBoxLayout()
        top_layout.addWidget(icon_label)
        top_layout.addWidget(actuators_title, alignment=Qt.AlignVCenter)
        top_layout.addStretch()

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setStyleSheet("""
            QScrollArea {
                border: none;
            }
            QScrollBar:vertical {
                width: 12px;
                background: #252535;
            }
            QScrollBar::handle:vertical {
                background: #4a4a5a;
                min-height: 20px;
                border-radius: 6px;
            }
        """)
        scroll_content = QWidget()
        scroll_content.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)

        actuators_layout.addLayout(top_layout)
        self.edge_status_banner = OperationalStatusBanner(
            "Conectividad de control"
        )
        actuators_layout.addWidget(self.edge_status_banner)
        if self._api_source is not None:
            self._api_notice = QLabel('Las solicitudes se registran en la API; no equivalen a ejecución física.')
            self._api_notice.setTextFormat(Qt.PlainText)
            self._api_notice.setWordWrap(True)
            actuators_layout.addWidget(self._api_notice)
        if not self.can_control:
            permission_notice = QLabel(
                "Modo lectura API: este panel solo permite consultas."
                if self._api_source is not None else
                "Modo lectura: tu cuenta puede consultar el sistema. Solo un administrador puede realizar cambios."
            )
            permission_notice.setProperty("notice", "info")
            permission_notice.setWordWrap(True)
            actuators_layout.addWidget(permission_notice)
        actuators_layout.addSpacing(12)
        actuators_layout.addWidget(scroll_area)

        self.actuators_list_layout = QVBoxLayout(scroll_content)
        scroll_content.setContentsMargins(0, 0, 0, 0)
        scroll_area.setContentsMargins(0, 0, 0, 0)
        self.actuators_list_layout.setContentsMargins(10, 10, 10, 10)
        self.actuators_list_layout.setSpacing(10)

        scroll_area.setWidget(scroll_content)
        actuators_layout.addWidget(scroll_area)
        main_layout.addWidget(actuators_frame)

        self.populate_actuators()

    def add_actuator_card(
        self,
        actuator_id,
        actuator_key,
        name,
        actuator_type,
        desired_state,
        actuator=None,
        command=None,
    ):

        outer_frame = QFrame()
        outer_frame.setFixedHeight(94)
        outer_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #60D4B8, stop:1 #1E2233);
                border-radius: 35px;
                padding: 2px;
            }
        """)

        actuator_frame = QFrame()
        actuator_frame.setStyleSheet("background-color: #1f2232; border-radius: 35px;")
        actuator_frame.setFixedHeight(90)
        actuator_layout = QHBoxLayout(actuator_frame)
        actuator_layout.setContentsMargins(20, 10, 20, 10)

        icon_path = ACTUATOR_ICONS.get(actuator_key, "assets/img/logo.png")
        icon_label = QLabel()
        icon_pixmap = QPixmap(icon_path)
        if icon_pixmap.isNull():
            print(f"⚠️ No se pudo cargar el ícono: {icon_path}")
        icon_label.setPixmap(sharp_pixmap(icon_path, 32, self))
        icon_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Minimum)
        icon_label.setAlignment(Qt.AlignCenter)

        name_label = QLabel(name)
        name_label.setTextFormat(Qt.PlainText)
        name_label.setStyleSheet("color: white; font-weight: bold; font-size: 16px;")

        status_layout = QVBoxLayout()
        status_layout.setContentsMargins(0, 0, 0, 0)
        status_layout.setSpacing(3)
        availability_label = OperationalStatusLabel("Conexión: ")
        state_label = OperationalStatusLabel()
        command_label = OperationalStatusLabel("Última orden: ")
        availability_label.hide()
        status_layout.addWidget(name_label)
        status_layout.addWidget(availability_label)
        status_layout.addWidget(state_label)
        status_layout.addWidget(command_label)

        features_button = QPushButton("Características")
        features_button.setStyleSheet("""
            QPushButton {
                background-color: #0D2B23;
                color: white;
                font-weight: bold;
                border-radius: 14px;
                padding: 6px 14px;
                border: 1px solid #10B981;
            }
            QPushButton:hover {
                background-color: #218463;
            }
        """)
        features_button.clicked.connect(
            lambda _, key=actuator_key:
                self.show_actuator_info(key)
        )

        if actuator_type == "dosing_pump":
            buttons_layout = QHBoxLayout()
            buttons_layout.setSpacing(10)

            if self.allow_dose_management:
                manage_dose_button = QPushButton("Gestionar dosis")
                manage_dose_button.setStyleSheet("""
                    QPushButton {
                        background-color: #2B2300;
                        color: white;
                        font-weight: bold;
                        border-radius: 14px;
                        padding: 6px 14px;
                        border: 1px solid #F59E0B;
                    }
                    QPushButton:hover {
                        background-color: #B88417;
                    }
                """)
                manage_dose_button.clicked.connect(
                    lambda _, key=actuator_key:
                        self.open_dose_management(
                            key
                        )
                )
                self._register_edge_control(manage_dose_button)
                buttons_layout.addWidget(manage_dose_button)

            buttons_layout.addWidget(features_button)

        else:
            toggle_button = QPushButton()
            toggle_button.setCheckable(True)

            def update_toggle_style(is_on):
                toggle_button.setProperty("confirmedDesired", bool(is_on))
                if is_on:
                    toggle_button.setText("Apagar")
                    toggle_button.setChecked(True)
                    toggle_button.setStyleSheet("""
                        QPushButton {
                            background-color: #3A1212;
                            color: white;
                            font-weight: bold;
                            border-radius: 14px;
                            padding: 6px 14px;
                            width: 98px;
                            border: 1px solid #DC2626;
                        }
                        QPushButton:hover {
                            background-color: #8B1E1E;
                        }
                    """)
                else:
                    toggle_button.setText("Encender")
                    toggle_button.setChecked(False)
                    toggle_button.setStyleSheet("""
                        QPushButton {
                            background-color: #1E1B2E;
                            color: white;
                            font-weight: bold;
                            border-radius: 14px;
                            padding: 6px 14px;
                            width: 98px;
                            border: 1px solid #2563EB;
                        }
                        QPushButton:hover {
                            background-color: #1A3699;
                        }
                    """)

            desired_state_is_on = (
                desired_state == 1
            )

            update_toggle_style(
                desired_state_is_on
            )

            # El toggle crea una intención durable para Edge.
            self._register_edge_control(
                toggle_button
            )

            def toggle_state():
                nonlocal desired_state_is_on
                revision = self._control_revision
                if self._api_source is not None:
                    self._submit_api_toggle(actuator_key, toggle_button, revision)
                    return
                if self.control_controller is not None:
                    self._submit_control_toggle(actuator_key, toggle_button, revision)
                    return
                if (self._toggle_pending or not self.can_control
                        or not self._toggle_context_current(actuator_key, toggle_button, revision)):
                    if not sip.isdeleted(toggle_button):
                        update_toggle_style(desired_state_is_on)
                    if not sip.isdeleted(self):
                        self._refresh_edge_controls()
                    return
                requested_state = toggle_button.isChecked()
                previous_state = desired_state_is_on
                self._toggle_pending = True
                try:
                    self._refresh_edge_controls()
                    if (not self._edge_available() or not self.can_control
                            or not self._toggle_context_current(actuator_key, toggle_button, revision)):
                        if not sip.isdeleted(toggle_button):
                            update_toggle_style(previous_state)
                        return
                    edge_gateway = getattr(
                        self.parent_app,
                        "edge_gateway",
                        None,
                    )
                    try:
                        result = self.actuator_command_service.request_set_state(
                            actuator_key,
                            int(requested_state),
                            edge_gateway,
                            requested_by_user_id=self._control_user_id,
                        )
                    except Exception as error:
                        report_control_failure(error, "command_request")
                        if not self._toggle_context_current(actuator_key, toggle_button, revision):
                            return
                        update_toggle_style(previous_state)
                        exec_message_box(
                            self, "Resultado no confirmado",
                            "No se pudo confirmar el resultado de la solicitud. "
                            "Revisa el estado antes de volver a intentarlo; no se ha reintentado automáticamente.",
                            icon=QMessageBox.Critical,
                        )
                        if self._toggle_context_current(actuator_key, toggle_button, revision):
                            self.refresh_operational_status()
                        return
                    # A submitted command is not cancelled/restored/retried by
                    # navigation, logout or SAFE_OFF. Only its stale UI is dropped.
                    if not self._toggle_context_current(actuator_key, toggle_button, revision):
                        return
                    desired_state_is_on = requested_state
                    update_toggle_style(desired_state_is_on)
                    if result["tracking_error"]:
                        report_control_failure(result["tracking_error"], "command_tracking")
                        exec_message_box(
                            self, "Orden aceptada con advertencia",
                            "El sistema de control aceptó la solicitud, pero no se pudo actualizar "
                            "su seguimiento. La ejecución física no está confirmada. "
                            "Revisa su estado antes de repetirla.", icon=QMessageBox.Warning,
                        )
                    if self._toggle_context_current(actuator_key, toggle_button, revision):
                        self.refresh_operational_status()
                except Exception as error:
                    # Keep unexpected presentation/preflight failures bounded
                    # too; never let a Qt signal exception terminate Desktop.
                    report_control_failure(error, "command_request")
                    if self._toggle_context_current(actuator_key, toggle_button, revision):
                        update_toggle_style(desired_state_is_on)
                        exec_message_box(
                            self, "Resultado no confirmado",
                            "No se pudo confirmar el resultado de la solicitud. "
                            "Revisa el estado antes de volver a intentarlo; no se ha reintentado automáticamente.",
                            icon=QMessageBox.Critical,
                        )
                finally:
                    self._toggle_pending = False
                    if not sip.isdeleted(self):
                        self._refresh_edge_controls()

            toggle_button.clicked.connect(
                toggle_state
            )

            buttons_layout = QHBoxLayout()
            buttons_layout.setSpacing(10)
            buttons_layout.addWidget(toggle_button)
            buttons_layout.addWidget(features_button)

        actuator_layout.addWidget(icon_label)
        actuator_layout.addLayout(status_layout, 1)
        actuator_layout.addStretch()
        actuator_layout.addLayout(buttons_layout)

        outer_layout = QVBoxLayout(outer_frame)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.addWidget(actuator_frame)

        self.actuators_list_layout.addWidget(outer_frame)
        self._actuator_widgets[actuator_key] = {
            "availability": availability_label,
            "state": state_label,
            "command": command_label,
        }
        if actuator_type != "dosing_pump":
            self._toggle_buttons[actuator_key] = toggle_button
            self._toggle_updaters[actuator_key] = update_toggle_style
        self._apply_actuator_status(
            actuator_key,
            actuator or {
                "desired_state": desired_state,
                "reported_state": None,
                "availability_key": "unknown",
            },
            command,
        )

    def populate_actuators(self):
        try:
            self._populate_actuators()
        except Exception as error:
            self._clear_actuator_cards()
            self._catalog_unavailable(error)

    def _catalog_unavailable(self, error):
        report_control_failure(error, "actuator_catalog")
        self.actuators_list_layout.addWidget(EmptyStateCard(
            "No se pudo cargar el catálogo",
            "Cierra y vuelve a abrir la aplicación para intentarlo de nuevo.",
        ))

    def _clear_actuator_cards(self):
        self._control_revision += 1
        while self.actuators_list_layout.count():
            widget = self.actuators_list_layout.takeAt(0).widget()
            if widget is not None:
                widget.hide()
                widget.deleteLater()
        self._edge_controls.clear()
        self._actuator_widgets.clear()
        self._toggle_buttons.clear()
        self._toggle_updaters.clear()

    def _populate_actuators(self):
        if self._api_source is not None:
            return self._refresh_api_status()
        self._clear_actuator_cards()
        if self.control_controller is not None:
            factory = self.parent_app.control_runtime.repository_factory
            self._catalog_reader.start(partial(read_control_catalog, factory),
                                       self._control_catalog_ready, self._catalog_unavailable)
            return
        try:
            actuators = (
                self.actuator_repository
                .list_actuators(
                    active_only=True
                )
            )

        except Exception as error:
            self._catalog_unavailable(error)
            return

        if not actuators:
            self.actuators_list_layout.addWidget(EmptyStateCard(
                "No hay actuadores disponibles", "Todavía no existen actuadores activos para mostrar.",
            ))
            return
        command_error = None
        try:
            commands = self.actuator_repository.list_latest_commands_by_actuator()
        except Exception as error:
            command_error = error
            commands = {}

        for actuator in actuators:
            self.add_actuator_card(
                actuator[
                    "actuator_id"
                ],
                actuator[
                    "actuator_key"
                ],
                actuator[
                    "name"
                ],
                actuator[
                    "actuator_type"
                ],
                actuator[
                    "desired_state"
                ],
                actuator=actuator,
                command=commands.get(actuator["actuator_key"]),
            )
        if command_error is not None:
            self._operational_unavailable(command_error)

    def _gateway_snapshot(self):
        getter = getattr(self.parent_app, "edge_status", None)
        if callable(getter):
            return getter()
        gateway = getattr(self.parent_app, "edge_gateway", None)
        getter = getattr(gateway, "status_snapshot", None)
        return getter() if callable(getter) else None

    def _apply_actuator_status(self, actuator_key, actuator, command):
        widgets = self._actuator_widgets.get(actuator_key)
        if widgets is None:
            return
        widgets["availability"].set_status(
            self.status_service.actuator(actuator)
        )
        desired = "Encendido" if actuator.get("desired_state") == 1 else "Apagado"
        reported = self.status_service.reported(actuator)
        reported = type(reported)(
            reported.key,
            reported.label,
            f"Última solicitud: {desired}. {reported.detail}",
            reported.tone,
            reported.observed_at,
            reported.age_seconds,
        )
        widgets["state"].set_status(reported)
        widgets["command"].set_status(
            self.status_service.command(command)
        )
        widgets["command"].setVisible(command is not None)

    def refresh_operational_status_async(self):
        if self._api_source is not None:
            return self._refresh_api_status()
        if self.control_controller is not None:
            if (not self._active_catalog_loaded or not self._control_context_current()
                    or self.control_controller.state.busy):
                return
            factory = self.parent_app.control_runtime.repository_factory
            self._status_reader.start(partial(read_control_state, factory),
                                      self._apply_control_read, self._operational_unavailable)
            return
        actuators = self.actuator_repository.list_actuators
        commands = self.actuator_repository.list_latest_commands_by_actuator
        self._status_reader.start(lambda: (actuators(active_only=True), commands()),
                                  lambda value: self._apply_operational_data(*value),
                                  self._operational_unavailable)

    def _apply_operational_data(self, actuators, commands):
        try:
            self._set_operational_data(actuators, commands)
        except Exception as error:
            self._operational_unavailable(error)

    def _set_operational_data(self, actuators, commands):
        self.edge_status_banner.set_status(self.status_service.gateway(self._gateway_snapshot()))
        for actuator in actuators:
            key = actuator["actuator_key"]
            self._apply_actuator_status(key, actuator, commands.get(key))

    def _operational_unavailable(self, error):
        report_control_failure(error, "actuator_status")
        fallback = StatusPresentation("unknown", "Estado no disponible", "No fue posible actualizar el estado del equipo.", "muted")
        self.edge_status_banner.set_status(fallback)
        for widgets in self._actuator_widgets.values():
            for widget in widgets.values():
                widget.set_status(fallback)
            widgets["command"].setVisible(True)

    def refresh_operational_status(self):
        if self._api_source is not None:
            return self._refresh_api_status()
        if self.control_controller is not None:
            self.refresh_operational_status_async()
            return
        try:
            actuators = self.actuator_repository.list_actuators(active_only=True)
            commands = self.actuator_repository.list_latest_commands_by_actuator()
        except Exception as error:
            self._operational_unavailable(error)
            return
        self._apply_operational_data(actuators, commands)

    def _clear_api_actuators(self, *, close_dialog=False):
        self._api_read_ready = False
        if close_dialog:
            self._api_intent = self._api_intent_context = None
            self._api_notice.clear()
        self._api_context = self._api_catalog = None
        self._clear_actuator_cards()
        if close_dialog and self._active_dialog is not None:
            self._active_dialog.reject()
        self.edge_status_banner.set_status(StatusPresentation(
            "unknown", "Estado no disponible", "Se consultará de nuevo automáticamente.", "muted"))

    def _refresh_api_status(self):
        if not self.isVisible() or not self._control_page_active or self._control_expired:
            return False
        if self._active_dialog is not None:
            self._active_dialog.load_actuator_data_async()
        if self._api_controller is not None and self._api_controller.busy:
            return False
        if self._status_reader.running:
            return False
        try:
            context = self._api_source.context()
            if self._api_context is not None and self._api_context != context:
                self._clear_api_actuators(close_dialog=True)
            revision, source = self._control_revision, self._api_source
            def current():
                if not self._control_page_active or self._control_expired or revision != self._control_revision:
                    return False
                try:
                    return (context == source.context()
                            and (self._api_controller is None or not self._api_controller.busy))
                except Exception:
                    return False
            def failed(error):
                owned = current()
                self._clear_api_actuators(close_dialog=not owned)
                if owned:
                    report_control_failure(error, "actuator_catalog")
                    self.actuators_list_layout.addWidget(EmptyStateCard(
                        "No se pudo cargar el catálogo", "Se volverá a intentar automáticamente."))
            def loaded(items):
                nonlocal revision
                if not current():
                    self._clear_api_actuators(close_dialog=True)
                    return
                try:
                    catalog = tuple((item.actuator_key, item.name, item.actuator_type) for item in items)
                    if catalog != self._api_catalog:
                        self._clear_actuator_cards()
                        revision = self._control_revision
                        for item in items:
                            self.add_actuator_card(None, item.actuator_key, item.name, item.actuator_type,
                                                   item.state.desired_state, actuator=api_actuator_fields(item))
                        if not items:
                            self.actuators_list_layout.addWidget(EmptyStateCard(
                                "No hay actuadores disponibles", "Todavía no existen actuadores activos para mostrar."))
                        self._api_catalog = catalog
                    for item in items:
                        key = item.actuator_key
                        self._apply_actuator_status(key, api_actuator_fields(item), None)
                        self._actuator_widgets[key]["availability"].show()
                        updater = self._toggle_updaters.get(key)
                        if updater is not None:
                            updater(item.state.desired_state == 1)
                    self._api_context = context
                    self._api_read_ready = True
                    # GET success is not gateway connectivity or a physical ACK.
                    self.edge_status_banner.set_status(StatusPresentation(
                        "unknown", "Consulta API" if self._api_controller is not None else "Consulta API · solo lectura",
                        "Estado reportado por el servidor. No confirma conexión directa ni ejecución de órdenes.", "info"))
                    self._refresh_edge_controls()
                except Exception as error:
                    failed(error)
            return self._status_reader.start(
                lambda: source.actuators(expected_generation=context[0]), loaded, failed)
        except Exception as error:
            self._clear_api_actuators(close_dialog=True)
            report_control_failure(error, "actuator_catalog")
            return False

    def _api_write_ready(self, scope):
        if (not self.can_control or self._api_controller is None or not self._api_read_ready
                or not self._control_page_active or self._control_expired or not self.isVisible()):
            return False
        try:
            return (self._api_context == self._api_source.context()
                    and self._api_controller.can_submit(scope))
        except Exception:
            return False

    def _submit_api_toggle(self, key, button, revision):
        requested = int(button.isChecked())
        updater = self._toggle_updaters.get(key)
        if updater is not None:
            updater(bool(button.property('confirmedDesired')))
        if (not self._api_write_ready('command:write') or revision != self._control_revision
                or self._toggle_buttons.get(key) is not button):
            return
        context = self._api_context
        admitted = self._api_controller.request_set_state(key, requested, expires_at=self._api_controller.manual_expiry())
        # Admission emits signals synchronously: navigation/logout may detach us.
        if sip.isdeleted(self):
            return
        try:
            current = self._api_source.context() == context
        except Exception:
            current = False
        if (admitted and self._control_page_active and not self._control_expired
                and revision == self._control_revision and context == self._api_context
                and current):
            self._api_intent = self._api_controller.intent
            self._api_intent_context = context, revision
            self._api_notice.setText(self._api_controller.message)
        self._refresh_edge_controls()

    @pyqtSlot()
    def _api_control_changed(self):
        self._api_control_completed(self._api_controller.result)
        if self._api_controller.busy:
            self._status_reader.cancel_delivery()  # Discard only pre-WRITE presentation.
            self._api_read_ready = False
        elif not self._api_read_ready:
            self._refresh_api_status()  # Existing read slot, no new poller or WRITE retry.
        self._refresh_edge_controls()

    @pyqtSlot(object)
    def _api_control_completed(self, result):
        if (self._api_intent is None or self._api_intent is not self._api_controller.intent
                or not self._control_page_active or self._control_expired):
            return
        try:
            current = self._api_intent_context == (self._api_source.context(), self._control_revision)
        except Exception:
            current = False
        if current:
            self._api_notice.setText(self._api_controller.message)

    def _control_catalog_ready(self, items):
        try:
            self._render_control_catalog(items)
        except Exception as error:
            self._active_catalog_loaded = self._control_read_ready = False
            self._clear_actuator_cards()
            self._catalog_unavailable(error)
            self._refresh_edge_controls()

    def _render_control_catalog(self, items):
        if (self._control_expired or self._control_session is not self.control_controller.state.session
                or self.control_controller.state.closing):
            return
        self._active_catalog_loaded = True
        for item in items:
            self.add_actuator_card(item.actuator_id, item.actuator_key, item.name,
                                   item.actuator_type, 0)
        if not items:
            self.actuators_list_layout.addWidget(EmptyStateCard(
                "No hay actuadores disponibles", "Todavía no existen actuadores activos para mostrar.",
            ))
        self.refresh_operational_status_async()

    def _apply_control_read(self, read):
        try:
            self._set_control_read(read)
        except Exception as error:
            self._control_read_ready = False
            self._operational_unavailable(error)
            self._refresh_edge_controls()

    def _set_control_read(self, read):
        if not self._control_context_current() or self.control_controller.state.busy:
            return
        if read.code:
            self._control_read_ready = False
            self._operational_unavailable(RuntimeError(read.code))
            return
        self.edge_status_banner.set_status(self.status_service.gateway(self._gateway_snapshot()))
        for item in read.actuators:
            self._apply_actuator_status(item.actuator_key, {
                "desired_state": item.desired_state, "reported_state": item.reported_state,
                "availability_key": item.availability_key, "reported_at": item.reported_at,
                "last_seen_at": item.last_seen_at,
            }, None)
            widgets = self._actuator_widgets.get(item.actuator_key)
            if widgets is not None:
                widgets["command"].set_status(item.command)
                widgets["command"].setVisible(item.command_uuid is not None)
            updater = self._toggle_updaters.get(item.actuator_key)
            if updater is not None:
                updater(item.desired_state == 1)
        self._control_read_ready = True
        self._refresh_edge_controls()

    @pyqtSlot(object)
    def _control_state_changed(self, state):
        if state.busy or state.closing or state.session is not self._control_session:
            # Discard a pre-WRITE READ, never let it overwrite reconciliation.
            self._status_reader.cancel_delivery()
            self._control_read_ready = False
        self._refresh_edge_controls()

    @pyqtSlot(object)
    def _control_reconciled(self, value):
        if value.session is self._control_session and self._control_context_current():
            self._apply_control_read(value.read)

    def _submit_control_toggle(self, key, button, revision):
        requested = int(button.isChecked())
        # A click is not persisted state. Hold the previous presentation until READ.
        updater = self._toggle_updaters.get(key)
        if updater is not None:
            updater(bool(button.property("confirmedDesired")))
        if (not self._toggle_context_current(key, button, revision)
                or not self.can_control or not self._edge_available()):
            return
        admission = self.control_controller.set_state(self._control_session, key, requested)
        if (not admission.admitted and self._toggle_context_current(key, button, revision)):
            self.edge_status_banner.set_status(StatusPresentation(
                "busy", "Solicitud no admitida",
                "El control está ocupado o no está listo. No se envió otra orden; espera antes de volver a intentarlo.",
                "warning",
            ))
        self._refresh_edge_controls()

    def show_actuator_info(
        self,
        actuator_key,
    ):
        self._open_dialog(
            ActuatorInfoDialog,
            actuator_key,
            "características del actuador",
        )

    def open_dose_management(
        self,
        actuator_key,
    ):
        self._open_dialog(
            ActuatorManagementDialog,
            actuator_key,
            "gestión de dosis",
        )

    def _open_dialog(self, dialog_type, actuator_key, label):
        if self._active_dialog is not None:
            return
        if dialog_type is ActuatorManagementDialog:
            if self._api_source is not None:
                if not self.allow_dose_management or not self._api_write_ready('dosing:write'):
                    return
            elif (self._toggle_pending or not self._control_context_current()
                    or (self.control_controller is not None and self.control_controller.state.busy)):
                return
        try:
            options = {"defer_load": True}
            if self._api_source is not None:
                options["api_source"] = self._api_source
            if dialog_type is ActuatorManagementDialog:
                if self._api_source is not None:
                    options['api_controller'] = self._api_controller
                options.update(
                    control_owner=self.parent_app,
                    can_control=self.can_control and self.allow_dose_management,
                )
            self._active_dialog = dialog_type(
                self,
                actuator_key,
                **options,
            )
            self._active_dialog.exec_()
        except Exception as error:
            report_control_failure(error, "actuator_dialog")
            exec_message_box(
                self,
                "No fue posible abrir la ventana",
                f"Ocurrió un error al abrir {label}. Puedes volver a intentarlo.",
                icon=QMessageBox.Critical,
            )
        finally:
            if self._active_dialog is not None:
                self._active_dialog.deleteLater()
            self._active_dialog = None

    def hideEvent(self, event):
        self._api_intent = self._api_intent_context = None
        if self._api_source is not None:
            self._api_notice.clear()
        self._control_page_active = False
        self._control_revision += 1
        self._status_reader.cancel_delivery()
        self._refresh_edge_controls()
        if self._active_dialog is not None:
            self._active_dialog.reject()
        if self._api_source is not None:
            self._clear_api_actuators()
        super().hideEvent(event)

    def showEvent(self, event):
        self._control_page_active = True
        self._refresh_edge_controls()
        if self.control_controller is not None or self._api_source is not None:
            self.refresh_operational_status_async()
        super().showEvent(event)

    def closeEvent(self, event):
        self._api_intent = self._api_intent_context = None
        self._control_expired = True
        self._control_revision += 1
        self._status_reader.cancel_delivery()
        self._catalog_reader.cancel_delivery()
        self._operational_refresh_timer.stop()
        self._edge_refresh_timer.stop()
        if self._active_dialog is not None:
            self._active_dialog.reject()
        self._refresh_edge_controls()
        try:
            if self.cursor is not None:
                self.cursor.close()
            if self.conn is not None and self.conn.is_connected():
                self.conn.close()
        finally:
            super().closeEvent(event)

    def clear_layout(self, layout):
        while layout.count():
            child = layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
