from PyQt5.QtWidgets import *
from PyQt5.QtGui import *
from PyQt5.QtCore import *
from views.seleccion_usuario import TitleBar
from controllers.actuadores_serial import enviar_comando
from views.about_actuator_modal import AboutActuatorWidget
from views.actuator_managment_modal import ActuatorManagmentWidget
from models.database import connect_db

ACTIVE_LOW_BOMBA = True

class ActuatorsAppAdmin(QWidget):
    def __init__(self, ventana_login, embed=False):
        super().__init__(ventana_login)
        self.ventana_login = ventana_login
        self._hardware_controls = []

        self.conn = connect_db()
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
            self.ventana_login,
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
    def _send(self, s, dispositivo=None):
        """
        Envía únicamente mediante HydroBoxMainThread.

        La UI no abre puertos serial directamente. Si el Arduino Nano
        no está realmente disponible, la operación se cancela.
        """
        if not self._hardware_available():
            print(
                "🛡️ Comando omitido: Arduino Nano no disponible."
            )
            return False

        ht = getattr(
            self.ventana_login,
            "hydro_thread",
            None
        )

        if ht is None or not ht.isRunning():
            return False

        try:
            data = (
                s.encode("utf-8")
                if isinstance(s, str)
                else s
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

        title_actuadores = QLabel("Actuadores")
        title_actuadores.setObjectName("Title")

        top_layout = QHBoxLayout()
        top_layout.addWidget(icon_label)
        top_layout.addWidget(title_actuadores, alignment=Qt.AlignVCenter)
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

    def add_actuator_card(self, actuator_id, nombre, tipo, estado_actual):
        self.actuadores_icons = {
            "Bomba FloraGro": "assets/img/peris.png",
            "Bomba FloraMicro": "assets/img/peris2.png",
            "Bomba FloraBloom": "assets/img/peris3.png",
            "Bomba de Agua": "assets/img/boma.png",
            "Lámpara LED": "assets/img/luz.png",
            "Ventilador": "assets/img/ven.png"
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

        icon_path = self.actuadores_icons.get(nombre, "assets/img/logo.png")
        icon_label = QLabel()
        icon_pixmap = QPixmap(icon_path)
        if icon_pixmap.isNull():
            print(f"⚠️ No se pudo cargar el ícono: {icon_path}")
        icon_label.setPixmap(icon_pixmap.scaledToHeight(32, Qt.SmoothTransformation))
        icon_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Minimum)
        icon_label.setAlignment(Qt.AlignCenter)

        name_label = QLabel(nombre)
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
        features_button.clicked.connect(lambda _, sid=actuator_id: self.about_actuators(sid))

        if tipo == "Bomba peristáltica":
            gestionar_button = QPushButton("Gestionar dosis")
            gestionar_button.setStyleSheet("""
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
            gestionar_button.clicked.connect(lambda _, sid=actuator_id: self.actuators_managment(sid))
            buttons_layout = QHBoxLayout()
            buttons_layout.setSpacing(10)
            buttons_layout.addWidget(gestionar_button)
            buttons_layout.addWidget(features_button)

        else:
            toggle_button = QPushButton()
            toggle_button.setCheckable(True)

            def actualizar_estilo_toggle(estado):
                if estado:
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

            estado_confirmado = (estado_actual == 1)
            actualizar_estilo_toggle(estado_confirmado)

            # El toggle representa una acción física real.
            self._register_hardware_control(toggle_button)

            def toggle_state():
                nonlocal estado_confirmado

                nuevo_estado = toggle_button.isChecked()

                # Segunda barrera, incluso si el estado cambió
                # entre el último refresh y el clic.
                if not self._hardware_available():
                    toggle_button.setChecked(estado_confirmado)
                    actualizar_estilo_toggle(estado_confirmado)
                    print(
                        "🛡️ Cambio cancelado: Arduino Nano no disponible."
                    )
                    return

                is_vent = "ventilador" in nombre.lower()
                is_lamp = (
                    "lampara" in nombre.lower()
                    or "lámpara" in nombre.lower()
                )
                is_bomba = "bomba de agua" in nombre.lower()

                comando = None
                dispositivo = None

                if is_vent:
                    comando = "EN" if nuevo_estado else "AP"

                elif is_lamp:
                    comando = "ON" if nuevo_estado else "OFF"
                    dispositivo = "lampara"

                elif is_bomba:
                    if nuevo_estado:
                        comando = (
                            "BAOFF"
                            if ACTIVE_LOW_BOMBA
                            else "BAON"
                        )
                    else:
                        comando = (
                            "BAON"
                            if ACTIVE_LOW_BOMBA
                            else "BAOFF"
                        )

                    dispositivo = "bomba"

                if comando is None:
                    toggle_button.setChecked(estado_confirmado)
                    actualizar_estilo_toggle(estado_confirmado)
                    print(
                        f"⚠️ Actuador sin comando asociado: {nombre}"
                    )
                    return

                # Primero se intenta la acción física.
                enviado = self._send(
                    comando,
                    dispositivo=dispositivo
                )

                if not enviado:
                    toggle_button.setChecked(estado_confirmado)
                    actualizar_estilo_toggle(estado_confirmado)
                    print(
                        "❌ Cambio cancelado: "
                        "el comando no pudo enviarse."
                    )
                    return

                # Solo después de aceptar el comando actualizamos
                # interfaz y estado persistido.
                estado_confirmado = nuevo_estado
                actualizar_estilo_toggle(estado_confirmado)

                self.update_estado(
                    actuator_id,
                    1 if estado_confirmado else 0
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
        actuadores = self.cursor.fetchall()

        for actuador in actuadores:
            self.add_actuator_card(
                actuador['id_actuador'], 
                actuador['nombre'], 
                actuador['tipo'],
                actuador['estado_actual']
            )

    def about_actuators(self, actuador_id):
        dialog = AboutActuatorWidget(self.ventana_login, actuador_id)
        dialog.exec_()

    def actuators_managment(self, actuador_id):
        dialog = ActuatorManagmentWidget(self.ventana_login, actuador_id)
        dialog.exec_()

    def update_estado(self, actuator_id, nuevo_estado):
        try:
            self.cursor.execute(
                "UPDATE actuadores SET estado_actual = %s WHERE id_actuador = %s",
                (nuevo_estado, actuator_id)
            )
            self.conn.commit()
            print(f"Estado del actuador {actuator_id} actualizado a {nuevo_estado}")
        except Exception as e:
            print("Error al actualizar el estado del actuador:", e)

    def clear_layout(self, layout):
        while layout.count():
            child = layout.takeAt(0)
            if child.widget():
                child.widget().deleteLater()
