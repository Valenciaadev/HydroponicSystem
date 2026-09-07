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
from PyQt5.QtCore import QTimer, Qt
from PyQt5.QtGui import QPixmap

from views.actuator_info_dialog import ActuatorInfoDialog
from views.actuator_management_dialog import ActuatorManagementDialog
from models.repositories.actuator_repository import ActuatorRepository
from services.actuator_command_service import ActuatorCommandService
from views.ui_components import exec_message_box


ACTUATOR_ICONS = {
    "flora_grow_pump": "assets/img/floragro_pump.png",
    "flora_micro_pump": "assets/img/floramicro_pump.png",
    "flora_bloom_pump": "assets/img/florabloom_pump.png",
    "water_pump": "assets/img/water_pump.png",
    "led_lamp": "assets/img/led_lamp.png",
    "fan": "assets/img/fan.png",
}


class ActuatorView(QWidget):
    def __init__(self, parent_app, embed=False, allow_dose_management=False):
        super().__init__(parent_app)
        self.parent_app = parent_app
        self.allow_dose_management = allow_dose_management
        self._edge_controls = []

        self.actuator_repository = ActuatorRepository()
        self.actuator_command_service = ActuatorCommandService(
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

    def _edge_available(self):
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

    def _refresh_edge_controls(self):
        available = self._edge_available()
        valid_controls = []

        for widget in self._edge_controls:
            try:
                widget.setEnabled(available)
                widget.setCursor(
                    Qt.PointingHandCursor
                    if available
                    else Qt.ForbiddenCursor
                )
                widget.setToolTip(
                    ""
                    if available
                    else "Edge no disponible. Control bloqueado."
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
        actuators_layout.setContentsMargins(20, 40, 20, 20)

        icon_path = "assets/icons/actuators-white.svg"
        icon_label = QLabel()
        icon_pixmap = QPixmap(icon_path)
        if icon_pixmap.isNull():
            print(f"⚠️ No se pudo cargar el ícono: {icon_path}")
        icon_label.setPixmap(icon_pixmap.scaledToHeight(28, Qt.SmoothTransformation))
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
        space_between = QWidget()
        space_between.setFixedHeight(30)
        actuators_layout.addWidget(space_between)
        actuators_layout.addWidget(scroll_area)

        self.actuators_list_layout = QVBoxLayout(scroll_content)
        scroll_content.setContentsMargins(0, 0, 0, 0)
        scroll_area.setContentsMargins(0, 0, 0, 0)
        self.actuators_list_layout.setContentsMargins(10, 10, 10, 10)
        self.actuators_list_layout.setSpacing(30)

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
    ):

        outer_frame = QFrame()
        outer_frame.setFixedHeight(75)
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
        actuator_frame.setFixedHeight(70)
        actuator_layout = QHBoxLayout(actuator_frame)
        actuator_layout.setContentsMargins(20, 10, 20, 10)

        icon_path = ACTUATOR_ICONS.get(actuator_key, "assets/img/logo.png")
        icon_label = QLabel()
        icon_pixmap = QPixmap(icon_path)
        if icon_pixmap.isNull():
            print(f"⚠️ No se pudo cargar el ícono: {icon_path}")
        icon_label.setPixmap(icon_pixmap.scaledToHeight(32, Qt.SmoothTransformation))
        icon_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Minimum)
        icon_label.setAlignment(Qt.AlignCenter)

        name_label = QLabel(name)
        name_label.setStyleSheet("color: white; font-weight: bold; font-size: 16px;")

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
                buttons_layout.addWidget(manage_dose_button)

            buttons_layout.addWidget(features_button)

        else:
            toggle_button = QPushButton()
            toggle_button.setCheckable(True)

            def update_toggle_style(is_on):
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

                requested_state = (
                    toggle_button.isChecked()
                )

                previous_state = (
                    desired_state_is_on
                )

                if not self._edge_available():
                    toggle_button.setChecked(
                        previous_state
                    )

                    update_toggle_style(
                        previous_state
                    )

                    print(
                        "🛡️ Cambio cancelado: "
                        "Edge no disponible."
                    )

                    return

                try:
                    edge_gateway = getattr(
                        self.parent_app,
                        "edge_gateway",
                        None,
                    )
                    user_getter = getattr(
                        self.parent_app,
                        "get_authenticated_user_id",
                        None,
                    )
                    result = self.actuator_command_service.request_set_state(
                        actuator_key,
                        int(requested_state),
                        edge_gateway,
                        requested_by_user_id=(
                            user_getter() if callable(user_getter) else None
                        ),
                    )
                    if result["tracking_error"]:
                        print(
                            "⚠️ El comando fue aceptado, pero no pudo "
                            f"marcarse sent: {result['tracking_error']}"
                        )
                except Exception as error:
                    toggle_button.setChecked(
                        previous_state
                    )
                    update_toggle_style(
                        previous_state
                    )
                    print(
                        "❌ Cambio de actuador rechazado: "
                        f"{error}"
                    )
                    return

                desired_state_is_on = (
                    requested_state
                )

                update_toggle_style(
                    desired_state_is_on
                )

            toggle_button.clicked.connect(
                toggle_state
            )

            buttons_layout = QHBoxLayout()
            buttons_layout.setSpacing(10)
            buttons_layout.addWidget(toggle_button)
            buttons_layout.addWidget(features_button)

        actuator_layout.addWidget(icon_label)
        actuator_layout.addWidget(name_label)
        actuator_layout.addStretch()
        actuator_layout.addLayout(buttons_layout)

        outer_layout = QVBoxLayout(outer_frame)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.addWidget(actuator_frame)

        self.actuators_list_layout.addWidget(outer_frame)

    def populate_actuators(self):
        try:
            actuators = (
                self.actuator_repository
                .list_actuators(
                    active_only=True
                )
            )

        except Exception as error:
            print(
                "No se pudieron cargar "
                "los actuadores DB v2: "
                f"{error}"
            )

            return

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
            )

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
        self._active_dialog = None
        try:
            self._active_dialog = dialog_type(
                self,
                actuator_key,
            )
            self._active_dialog.exec_()
        except Exception as error:
            exec_message_box(
                self,
                "No fue posible abrir la ventana",
                f"Ocurrió un error al abrir {label}.\n\nDetalle: {error}",
                icon=QMessageBox.Critical,
            )
        finally:
            if self._active_dialog is not None:
                self._active_dialog.deleteLater()
            self._active_dialog = None

    def closeEvent(self, event):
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
