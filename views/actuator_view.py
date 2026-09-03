from PyQt5.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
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


WATER_PUMP_ACTIVE_LOW = True


ACTUATOR_ICONS = {
    "flora_grow_pump": "assets/img/floragro_pump.png",
    "flora_micro_pump": "assets/img/floramicro_pump.png",
    "flora_bloom_pump": "assets/img/florabloom_pump.png",
    "water_pump": "assets/img/water_pump.png",
    "led_lamp": "assets/img/led_lamp.png",
    "fan": "assets/img/fan.png",
}


def _serial_command_for_state(
    actuator_key,
    turn_on,
):
    """
    Preserve the current firmware command contract.

    Physical protocol cleanup belongs to the Hardware/Edge phase.
    """
    if actuator_key == "fan":
        return (
            "EN"
            if turn_on
            else "AP"
        )

    if actuator_key == "led_lamp":
        return (
            "ON"
            if turn_on
            else "OFF"
        )

    if actuator_key == "water_pump":
        if WATER_PUMP_ACTIVE_LOW:
            return (
                "BAOFF"
                if turn_on
                else "BAON"
            )

        return (
            "BAON"
            if turn_on
            else "BAOFF"
        )

    return None

class ActuatorView(QWidget):
    def __init__(self, parent_app, embed=False, allow_dose_management=False):
        super().__init__(parent_app)
        self.parent_app = parent_app
        self.allow_dose_management = allow_dose_management
        self._hardware_controls = []

        self.actuator_repository = ActuatorRepository()

        # Compatibility placeholders for the existing closeEvent.
        # No legacy DB connection is opened anymore.
        self.conn = None
        self.cursor = None

        self.init_ui()

        # Revisa periódicamente si el Arduino Nano está realmente disponible.
        self._hardware_refresh_timer = QTimer(self)
        self._hardware_refresh_timer.setInterval(1000)
        self._hardware_refresh_timer.timeout.connect(
            self._refresh_hardware_controls
        )
        self._hardware_refresh_timer.start()
        self._refresh_hardware_controls()

    def _hardware_available(self):
        checker = getattr(
            self.parent_app,
            "hardware_available",
            None
        )

        try:
            return bool(checker and checker())
        except Exception:
            return False

    def _register_hardware_control(self, widget):
        self._hardware_controls.append(widget)
        self._refresh_hardware_controls()

    def _refresh_hardware_controls(self):
        available = self._hardware_available()
        valid_controls = []

        for widget in self._hardware_controls:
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
                    else "Arduino Nano no disponible. Control bloqueado."
                )
                valid_controls.append(widget)
            except RuntimeError:
                # El widget ya fue destruido por Qt.
                pass

        self._hardware_controls = valid_controls

    # ===== Helper central para enviar comandos =====
    def _send_command(self, command):
        """
        Envía únicamente mediante HydroBoxHardwareThread.

        La UI no abre puertos serial directamente. Si el Arduino Nano
        no está realmente disponible, la operación se cancela.
        """
        if not self._hardware_available():
            print(
                "🛡️ Comando omitido: Arduino Nano no disponible."
            )
            return False

        ht = getattr(
            self.parent_app,
            "hardware_thread",
            None
        )

        if ht is None or not ht.isRunning():
            return False

        try:
            data = (
                command.encode("utf-8")
                if isinstance(command, str)
                else command
            )
            ht.tx_command.emit(data)
            return True
        except Exception as e:
            print(
                f"❌ Error enviando comando al hilo HydroBox: {e}"
            )
            return False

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

            # El toggle representa una solicitud física.
            self._register_hardware_control(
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

                if not self._hardware_available():
                    toggle_button.setChecked(
                        previous_state
                    )

                    update_toggle_style(
                        previous_state
                    )

                    print(
                        "🛡️ Cambio cancelado: "
                        "Arduino Nano no disponible."
                    )

                    return

                serial_command = (
                    _serial_command_for_state(
                        actuator_key,
                        requested_state,
                    )
                )

                if serial_command is None:
                    toggle_button.setChecked(
                        previous_state
                    )

                    update_toggle_style(
                        previous_state
                    )

                    print(
                        "⚠️ Actuador sin comando "
                        f"asociado: {actuator_key}"
                    )

                    return

                try:
                    command_record = (
                        self.actuator_repository
                        .create_set_state_command(
                            actuator_key,
                            int(requested_state),
                        )
                    )

                except Exception as error:
                    toggle_button.setChecked(
                        previous_state
                    )

                    update_toggle_style(
                        previous_state
                    )

                    print(
                        "❌ No se pudo registrar "
                        "la solicitud del actuador: "
                        f"{error}"
                    )

                    return

                command_uuid = (
                    command_record[
                        "command_uuid"
                    ]
                )

                command_sent = (
                    self._send_command(
                        serial_command
                    )
                )

                if not command_sent:
                    try:
                        self.actuator_repository.mark_failed(
                            command_uuid,
                            (
                                "El comando no pudo "
                                "entregarse al canal "
                                "de hardware."
                            ),
                            restore_desired_state_to=(
                                int(previous_state)
                            ),
                        )

                    except Exception as error:
                        print(
                            "⚠️ No se pudo registrar "
                            "el fallo del comando: "
                            f"{error}"
                        )

                    toggle_button.setChecked(
                        previous_state
                    )

                    update_toggle_style(
                        previous_state
                    )

                    print(
                        "❌ Cambio cancelado: "
                        "el comando no pudo enviarse."
                    )

                    return

                try:
                    self.actuator_repository.mark_sent(
                        command_uuid
                    )

                except Exception as error:
                    # El comando ya fue entregado al canal físico.
                    # No debemos fingir que no ocurrió.
                    print(
                        "⚠️ El comando fue entregado "
                        "al hardware, pero no se pudo "
                        "marcar como sent en DB: "
                        f"{error}"
                    )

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
        dialog = ActuatorInfoDialog(
            self.parent_app,
            actuator_key,
        )

        dialog.exec_()

    def open_dose_management(
        self,
        actuator_key,
    ):
        dialog = ActuatorManagementDialog(
            self.parent_app,
            actuator_key,
        )

        dialog.exec_()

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
