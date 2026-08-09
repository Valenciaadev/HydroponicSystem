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
from models.database import connect_db

WATER_PUMP_ACTIVE_LOW = True

class ActuatorView(QWidget):
    def __init__(self, parent_app, embed=False, allow_dose_management=False):
        super().__init__(parent_app)
        self.parent_app = parent_app
        self.allow_dose_management = allow_dose_management
        self._hardware_controls = []

        self.conn = connect_db()
        self.cursor = None
        if self.conn:
            self.cursor = self.conn.cursor(dictionary=True)
        else:
            print("No se pudo establecer la conexión a la base de datos.")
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

    def add_actuator_card(self, actuator_id, name, actuator_type, current_state):
        actuator_icons = {
            "Bomba FloraGro": "assets/img/floragro_pump.png",
            "Bomba FloraMicro": "assets/img/floramicro_pump.png",
            "Bomba FloraBloom": "assets/img/florabloom_pump.png",
            "Bomba de Agua": "assets/img/water_pump.png",
            "Lámpara LED": "assets/img/led_lamp.png",
            "Ventilador": "assets/img/fan.png"
        }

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

        icon_path = actuator_icons.get(name, "assets/img/logo.png")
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
        features_button.clicked.connect(lambda _, sid=actuator_id: self.show_actuator_info(sid))

        if actuator_type == "Bomba peristáltica":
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
                    lambda _, actuator_id=actuator_id: self.open_dose_management(actuator_id)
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

            confirmed_state = (current_state == 1)
            update_toggle_style(confirmed_state)

            # El toggle representa una acción física real.
            self._register_hardware_control(toggle_button)

            def toggle_state():
                nonlocal confirmed_state

                new_state = toggle_button.isChecked()

                # Segunda barrera, incluso si el estado cambió
                # entre el último refresh y el clic.
                if not self._hardware_available():
                    toggle_button.setChecked(confirmed_state)
                    update_toggle_style(confirmed_state)
                    print(
                        "🛡️ Cambio cancelado: Arduino Nano no disponible."
                    )
                    return

                is_fan = "ventilador" in name.lower()
                is_lamp = (
                    "lampara" in name.lower()
                    or "lámpara" in name.lower()
                )
                is_water_pump = "bomba de agua" in name.lower()

                command = None


                if is_fan:
                    command = "EN" if new_state else "AP"

                elif is_lamp:
                    command = "ON" if new_state else "OFF"

                elif is_water_pump:
                    if new_state:
                        command = (
                            "BAOFF"
                            if WATER_PUMP_ACTIVE_LOW
                            else "BAON"
                        )
                    else:
                        command = (
                            "BAON"
                            if WATER_PUMP_ACTIVE_LOW
                            else "BAOFF"
                        )


                if command is None:
                    toggle_button.setChecked(confirmed_state)
                    update_toggle_style(confirmed_state)
                    print(
                        f"⚠️ Actuador sin comando asociado: {name}"
                    )
                    return

                # Primero se intenta la acción física.
                command_sent = self._send_command(command)

                if not command_sent:
                    toggle_button.setChecked(confirmed_state)
                    update_toggle_style(confirmed_state)
                    print(
                        "❌ Cambio cancelado: "
                        "el comando no pudo enviarse."
                    )
                    return

                # Solo después de aceptar el comando actualizamos
                # interfaz y estado persistido.
                confirmed_state = new_state
                update_toggle_style(confirmed_state)

                self.update_state(
                    actuator_id,
                    1 if confirmed_state else 0
                )

            toggle_button.clicked.connect(toggle_state)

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
        if not self.conn or not self.cursor:
            print("No se pudo conectar a la base de datos para cargar actuadores.")
            return

        self.cursor.execute("SELECT id_actuador, nombre, tipo, estado_actual FROM actuadores")
        actuators = self.cursor.fetchall()

        for actuator in actuators:
            self.add_actuator_card(
                actuator['id_actuador'],
                actuator['nombre'],
                actuator['tipo'],
                actuator['estado_actual']
            )

    def show_actuator_info(self, actuator_id):
        dialog = ActuatorInfoDialog(self.parent_app, actuator_id)
        dialog.exec_()

    def open_dose_management(self, actuator_id):
        dialog = ActuatorManagementDialog(self.parent_app, actuator_id)
        dialog.exec_()

    def update_state(self, actuator_id, new_state):
        try:
            self.cursor.execute(
                "UPDATE actuadores SET estado_actual = %s WHERE id_actuador = %s",
                (new_state, actuator_id)
            )
            self.conn.commit()
            print(f"Estado del actuador {actuator_id} actualizado a {new_state}")
        except Exception as e:
            print("Error al actualizar el estado del actuador:", e)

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
