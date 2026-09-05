import atexit
import signal
import sys
import time

import serial
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QPalette
from PyQt5.QtWidgets import (
    QApplication,
    QDialog,
    QStackedWidget,
    QVBoxLayout,
)

from config.runtime import DEVELOPMENT_MODE, HARDWARE_ENABLED, HYDROBOX_MODE
from config.logging_config import configure_logging, get_logger
from models.repositories.actuator_repository import ActuatorRepository
from services.application_lifecycle import ApplicationInstanceLock
from services.automation_engine import AutomationEngine
from views.admin_login_view import AdminLoginView
from views.user_selection_view import UserSelectionView
from views.worker_login_view import WorkerLoginView
from views.home_view import HomeView
from views.title_bar import TitleBar


LOGGER = get_logger(__name__)

# La capa física solo se carga cuando realmente está habilitada.
# En development y en PCs Windows/Linux normales este módulo
# ni siquiera se importa.
HydroBoxHardwareThread = None

if HARDWARE_ENABLED:
    from models.hardware_thread import HydroBoxHardwareThread

DEFAULT_ENVIRONMENT_SERIAL_PORT = '/dev/ttyUSB0'
DEFAULT_SERIAL_BAUDRATE = 9600
WATER_PUMP_ACTUATOR_KEY = "water_pump"
WATER_PUMP_ACTIVE_LOW = True

ACTUATOR_REPOSITORY = ActuatorRepository()

_app_closing = False  # evita limpieza duplicada


def _water_pump_serial_command(turn_on: bool) -> bytes:
    if WATER_PUMP_ACTIVE_LOW:
        return b'BAOFF' if turn_on else b'BAON'
    else:
        return b'BAON' if turn_on else b'BAOFF'


def _get_desired_actuator_state(
    actuator_key,
):
    """
    Return HydroBox desired_state for an actuator.

    This is not a physical confirmation. The confirmed state
    belongs to actuator_states.reported_state.
    """
    try:
        actuator = (
            ACTUATOR_REPOSITORY
            .get_by_key(
                actuator_key
            )
        )

        if actuator is None:
            return None

        return int(
            actuator[
                "desired_state"
            ]
        )

    except Exception as error:
        print(
            "⚠️ _get_desired_actuator_state:",
            error,
        )

        return None


def _create_set_state_request(
    actuator_key,
    target_state,
):
    """
    Persist one desired-state request.

    Returns:
        (command_uuid, previous_desired_state)

    DB failure must never prevent a physical safety command.
    """
    previous_state = (
        _get_desired_actuator_state(
            actuator_key
        )
    )

    try:
        command = (
            ACTUATOR_REPOSITORY
            .create_set_state_command(
                actuator_key,
                target_state,
            )
        )

        return (
            command[
                "command_uuid"
            ],
            previous_state,
        )

    except Exception as error:
        print(
            "⚠️ No se pudo registrar "
            f"comando para {actuator_key}: "
            f"{error}"
        )

        return (
            None,
            previous_state,
        )


def _finish_state_request(
    command_uuid,
    *,
    sent,
    error_message=None,
    restore_desired_state_to=None,
):
    """
    Persist transport outcome.

    sent means the command was accepted by the current output
    channel. It does not mean physical acknowledgement.
    """
    if command_uuid is None:
        return False

    try:
        if sent:
            (
                ACTUATOR_REPOSITORY
                .mark_sent(
                    command_uuid
                )
            )

        else:
            (
                ACTUATOR_REPOSITORY
                .mark_failed(
                    command_uuid,
                    error_message,
                    restore_desired_state_to=(
                        restore_desired_state_to
                    ),
                )
            )

        return True

    except Exception as error:
        print(
            "⚠️ No se pudo actualizar "
            "el estado del comando "
            f"{command_uuid}: {error}"
        )

        return False


# --- Fallback legado (solo si NO hay hilo): abre/cierra serial de forma segura (sin reset) ---
def _send_serial_commands(commands):
    if not HARDWARE_ENABLED:
        print("🛡️ Hardware deshabilitado: envío serial omitido.")
        return False

    try:
        serial_connection = serial.Serial(
            DEFAULT_ENVIRONMENT_SERIAL_PORT, DEFAULT_SERIAL_BAUDRATE, timeout=1,
            rtscts=False, dsrdtr=False
        )
        try:
            # Evitar reset por DTR/RTS
            try:
                serial_connection.setDTR(False)
                serial_connection.setRTS(False)
            except Exception:
                pass
            time.sleep(0.3)  # breve estabilización
            for cmd in commands:
                data = cmd.encode('utf-8') if isinstance(cmd, str) else cmd
                if not data.endswith(b'\n'):
                    data += b'\n'
                serial_connection.write(data)
                serial_connection.flush()
                time.sleep(0.08)  # pequeño espaciamiento
        finally:
            serial_connection.close()
        return True
    except Exception as e:
        print("⚠️ _send_serial_commands:", e)
        return False


# Helper central para TX (prioriza el hilo; si no hay, usa serial directo)
def send_command(cmd):
    # cmd puede ser str o bytes
    try:
        hardware_thread = getattr(window, 'hardware_thread', None)
    except NameError:
        hardware_thread = None
    data = cmd.encode('utf-8') if isinstance(cmd, str) else cmd
    if hardware_thread and hasattr(hardware_thread, 'tx_command') and hardware_thread.isRunning():
        hardware_thread.tx_command.emit(data)
        return True
    else:
        # Fallback: serial directo
        return _send_serial_commands([data])


def turn_on_water_pump_safely():
    """
    Request and transmit the startup state of the water pump.

    Automatic startup commands have no requesting user.

    The startup request is retransmitted even when desired_state
    is already 1. desired_state expresses persisted intent and
    is not evidence that the physical pump is currently ON.
    """
    (
        command_uuid,
        recorded_previous_state,
    ) = _create_set_state_request(
        WATER_PUMP_ACTUATOR_KEY,
        1,
    )

    serial_ok = send_command(
        _water_pump_serial_command(
            True
        )
    )

    if serial_ok:
        _finish_state_request(
            command_uuid,
            sent=True,
        )

        print(
            "✅ Solicitud de encendido "
            "de bomba enviada."
        )

        return True

    _finish_state_request(
        command_uuid,
        sent=False,
        error_message=(
            "No fue posible entregar "
            "el comando de encendido "
            "al canal de hardware."
        ),
        restore_desired_state_to=(
            recorded_previous_state
            if recorded_previous_state
            in (0, 1)
            else 0
        ),
    )

    print(
        "❌ No se pudo enviar "
        "el encendido de la bomba."
    )

    return False


def turn_off_all_actuators_safely(
    reason="salida",
    sync=False,
):
    """
    Request the logical safe state and transmit shutdown commands.

    Physical shutdown is attempted even when DB persistence fails.

    For safety shutdown failures desired_state is intentionally
    NOT restored: HydroBox must continue to desire the safe state.
    """
    shutdown_entries = [
        (
            "led_lamp",
            b"LAMPOFF",
        ),
        (
            "fan",
            b"FANOFF",
        ),
        (
            "flora_micro_pump",
            b"B1OFF",
        ),
        (
            "flora_grow_pump",
            b"B2OFF",
        ),
        (
            "flora_bloom_pump",
            b"B3OFF",
        ),
        (
            "water_pump",
            _water_pump_serial_command(
                False
            ),
        ),
    ]

    tracked_commands = {}

    for (
        actuator_key,
        _,
    ) in shutdown_entries:
        (
            command_uuid,
            _previous_state,
        ) = _create_set_state_request(
            actuator_key,
            0,
        )

        tracked_commands[
            actuator_key
        ] = command_uuid


    try:
        hardware_thread = getattr(
            window,
            "hardware_thread",
            None,
        )

    except NameError:
        hardware_thread = None


    # ALL_OFF remains an additional firmware-wide safety command.
    all_off_command = b"ALL_OFF"

    serial_ok = True


    if sync:
        if (
            hardware_thread
            and hasattr(
                hardware_thread,
                "tx_command",
            )
            and hardware_thread.isRunning()
        ):
            try:
                hardware_thread.tx_command.emit(
                    all_off_command
                )

                time.sleep(
                    0.15
                )

            except Exception as error:
                serial_ok = False

                print(
                    "⚠️ ALL_OFF no pudo "
                    f"encolarse: {error}"
                )


            for (
                actuator_key,
                serial_command,
            ) in shutdown_entries:

                sent = send_command(
                    serial_command
                )

                serial_ok = (
                    serial_ok
                    and sent
                )

                _finish_state_request(
                    tracked_commands.get(
                        actuator_key
                    ),
                    sent=sent,
                    error_message=(
                        "No fue posible entregar "
                        "el comando de apagado "
                        "al canal de hardware."
                    ),
                )

                time.sleep(
                    0.15
                )

        else:
            commands = [
                all_off_command,
                *[
                    serial_command
                    for (
                        _actuator_key,
                        serial_command,
                    )
                    in shutdown_entries
                ],
            ]

            serial_ok = (
                _send_serial_commands(
                    commands
                )
            )

            for (
                actuator_key,
                _serial_command,
            ) in shutdown_entries:

                _finish_state_request(
                    tracked_commands.get(
                        actuator_key
                    ),
                    sent=serial_ok,
                    error_message=(
                        "La secuencia de apagado "
                        "por serial directo "
                        "no se completó."
                    ),
                )

    else:
        QTimer.singleShot(
            0,
            lambda:
                send_command(
                    all_off_command
                )
        )

        def dispatch_shutdown(
            actuator_key,
            serial_command,
            command_uuid,
        ):
            sent = send_command(
                serial_command
            )

            _finish_state_request(
                command_uuid,
                sent=sent,
                error_message=(
                    "No fue posible entregar "
                    "el comando de apagado "
                    "al canal de hardware."
                ),
            )

        for index, (
            actuator_key,
            serial_command,
        ) in enumerate(
            shutdown_entries,
            start=1,
        ):
            command_uuid = (
                tracked_commands.get(
                    actuator_key
                )
            )

            QTimer.singleShot(
                120 * index,
                lambda key=actuator_key,
                       command=serial_command,
                       uuid=command_uuid:
                    dispatch_shutdown(
                        key,
                        command,
                        uuid,
                    ),
            )


    db_ok = all(
        command_uuid is not None
        for command_uuid
        in tracked_commands.values()
    )


    if db_ok:
        print(
            "✅ Estado seguro solicitado "
            "para todos los actuadores "
            "en DB v2."
        )

    else:
        print(
            "⚠️ Uno o más comandos "
            "de apagado no pudieron "
            "registrarse en DB v2."
        )


    return (
        serial_ok
        and db_ok
    )


# ===== Helper para cablear señales de sensores a CUANTOS widgets existan =====
def _wire_sensor_consumer(app_obj, home_view):
    """Connect the hardware sensor stream to the home summary view."""
    hardware_thread = getattr(app_obj, "hardware_thread", None)
    summary_view = getattr(home_view, "summary_widget", None)
    if not hardware_thread or summary_view is None:
        return

    try:
        hardware_thread.sensor_data.connect(summary_view.receive_sensor_data)
    except (AttributeError, TypeError):
        pass


def _release_home_camera(home_view):
    """Release the camera owned by a home summary view, if present."""
    if home_view is None:
        return

    summary_view = getattr(home_view, "summary_widget", None)
    if summary_view is None:
        return

    try:
        summary_view.release_camera()
    except Exception as error:
        print(f"⚠️ Error liberando cámara: {error}")




class AuthenticationWindow(QDialog):
    hardware_ready = pyqtSignal(object)

    def __init__(self):
        super().__init__()

        self.setWindowTitle("Sistema Hidropónico")
        self.setGeometry(660, 200, 500, 500)
        self.setStyleSheet("background-color: #1E1B2E;")
        self.setWindowFlags(Qt.FramelessWindowHint)

        self.stack = QStackedWidget()

        # Sesión autenticada actual del Desktop.
        #
        # Nunca guardar password ni password hash aquí.
        self.current_user = None

        self.worker_login_view = WorkerLoginView(parent_app=self)
        self.user_selection_view = UserSelectionView(self.switch_to_admin, self.switch_to_worker)
        self.admin_login_view = AdminLoginView(parent_app=self)

        self.stack.addWidget(self.user_selection_view)
        self.stack.addWidget(self.admin_login_view)
        self.stack.addWidget(self.worker_login_view)

        layout = QVBoxLayout()
        self.title_bar = TitleBar(
            self,
            height=40,
            allow_maximize=True,
            contents_margins=(10, 0, 0, 10),
        )
        layout.addWidget(self.title_bar)
        layout.addWidget(self.stack)
        layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(layout)
        self.stack.setCurrentWidget(self.user_selection_view)

        self.hardware_thread = None
        self.automation_engine = AutomationEngine(
            lambda: self.hardware_thread
        )
        self.automation_timer = QTimer(self)
        self.automation_timer.setInterval(5000)
        self.automation_timer.timeout.connect(
            self._run_automation_tick
        )
        self.automation_timer.start()
        QTimer.singleShot(
            0,
            self._recover_automation_executions,
        )

    def _recover_automation_executions(self):
        try:
            recovered = self.automation_engine.recover_abandoned()
            if recovered:
                LOGGER.warning(
                    "Automation recuperó %s ejecución(es) abandonada(s).",
                    recovered,
                )
        except Exception as error:
            LOGGER.warning(
                "Automation recovery no disponible: %s",
                error,
                exc_info=True,
            )

    def _run_automation_tick(self):
        # La arquitectura transicional solo despacha cuando el Arduino
        # está disponible. No se reclaman ocurrencias sin adaptador físico.
        if not self.hardware_available():
            return
        try:
            summary = self.automation_engine.tick()
            if summary["claimed"]:
                LOGGER.info("Automation tick: %s", summary)
        except Exception as error:
            LOGGER.warning(
                "Automation tick falló: %s",
                error,
                exc_info=True,
            )

    def set_authenticated_user(
        self,
        user_data,
    ):
        """
        Store the current authenticated Desktop session.

        Only non-sensitive identity/authorization fields are
        retained. Password data must never enter this object.
        """
        if not isinstance(
            user_data,
            dict,
        ):
            raise ValueError(
                "user_data debe ser un diccionario."
            )

        try:
            user_id = int(
                user_data.get("id")
            )

        except (
            TypeError,
            ValueError,
        ) as error:
            raise ValueError(
                "El usuario autenticado no tiene "
                "un id válido."
            ) from error

        if user_id <= 0:
            raise ValueError(
                "El id del usuario autenticado "
                "debe ser mayor a 0."
            )

        name = str(
            user_data.get("name") or ""
        ).strip()

        role = str(
            user_data.get("role") or ""
        ).strip()

        role_key = str(
            user_data.get("role_key") or ""
        ).strip()

        if not name:
            raise ValueError(
                "El usuario autenticado no tiene nombre."
            )

        if role_key not in {
            "administrator",
            "operator",
        }:
            raise ValueError(
                "El usuario autenticado tiene "
                "un role_key inválido."
            )

        self.current_user = {
            "id": user_id,
            "name": name,
            "role": role,
            "role_key": role_key,
        }

        return dict(
            self.current_user
        )

    def clear_authenticated_user(self):
        """
        Clear the current Desktop session.
        """
        self.current_user = None

    def get_authenticated_user_id(self):
        """
        Return the authenticated DB v2 user id, or None.
        """
        user = self.current_user

        if not isinstance(
            user,
            dict,
        ):
            return None

        user_id = user.get(
            "id"
        )

        try:
            user_id = int(
                user_id
            )

        except (
            TypeError,
            ValueError,
        ):
            return None

        return (
            user_id
            if user_id > 0
            else None
        )

    def _start_hardware_thread_if_needed(self):
        """Arranca el hilo una sola vez y cablea señales a los widgets existentes."""
        if not HARDWARE_ENABLED:
            print("🛡️ Hardware deshabilitado: HydroBoxHardwareThread no se iniciará.")
            return
        if (self.hardware_thread is None) or (not self.hardware_thread.isRunning()):
            self.hardware_thread = HydroBoxHardwareThread(
                poolkit_port='/dev/ttyUSB99',     # ESP32 (TEMP_agua/PH/ORP)
                environment_port=DEFAULT_ENVIRONMENT_SERIAL_PORT,       # Arduino (TEMP_aire/HUM/Nivel + bombas)
                baudrate=DEFAULT_SERIAL_BAUDRATE,
                trig_pin=8, echo_pin=10, tank_height=45,
                tz_name='America/Mexico_City',
                pump1_duration_ms=3452, pump2_duration_ms=3452, pump3_duration_ms=1708,
                parent=self
            )
            # Logs y eventos
            self.hardware_thread.log.connect(lambda m: print(m))
            self.hardware_thread.error.connect(lambda m: print("ERR:", m))
            self.hardware_thread.started_dose.connect(lambda m: print(m))
            self.hardware_thread.finished_dose.connect(lambda m: print(m))
            # Arranca
            self.hardware_thread.start()
            self.hardware_ready.emit(self.hardware_thread)

        # Si ya existen vistas Home, conecta ahora a sus consumidores
        if hasattr(self, 'admin_home'):
            _wire_sensor_consumer(self, self.admin_home)
        if hasattr(self, 'worker_home'):
            _wire_sensor_consumer(self, self.worker_home)

    def hardware_available(self):
        """
        Devuelve True únicamente cuando el hardware real está permitido
        y el Arduino Nano está conectado mediante HydroBoxHardwareThread.
        """
        if not HARDWARE_ENABLED:
            return False

        hardware_thread = self.hardware_thread

        if hardware_thread is None or not hardware_thread.isRunning():
            return False

        serial_connection = getattr(hardware_thread, "environment_serial", None)

        return bool(
            serial_connection is not None
            and getattr(serial_connection, "is_open", False)
        )

    def show_admin_panel(self):
        if hasattr(self, 'admin_home'):
            _release_home_camera(self.admin_home)
            self.admin_home.close()
            del self.admin_home

        self.admin_home = HomeView(self, is_admin=True)
        # Asegura hilo y conecta sensores a todos los widgets relevantes
        self._start_hardware_thread_if_needed()
        _wire_sensor_consumer(self, self.admin_home)

        self.admin_home.showFullScreen()
        self.hide()

    def show_worker_panel(self):
        if hasattr(self, 'worker_home'):
            _release_home_camera(self.worker_home)
            self.worker_home.close()
            del self.worker_home

        self.worker_home = HomeView(self, is_admin=False)
        # Asegura hilo y conecta sensores a todos los widgets relevantes
        self._start_hardware_thread_if_needed()
        _wire_sensor_consumer(self, self.worker_home)

        self.worker_home.showFullScreen()
        self.hide()

    def switch_to_admin(self):
        self.stack.setCurrentWidget(self.admin_login_view)

    def switch_to_worker(self):
        self.stack.setCurrentWidget(self.worker_login_view)

    def switch_to_user_selection(self):
        # ✅ Cerrar cámaras y ventanas abiertas (admin/worker)
        try:
            if hasattr(self, "admin_home"):
                _release_home_camera(self.admin_home)
                self.admin_home.close()
                del self.admin_home
            if hasattr(self, "worker_home"):
                _release_home_camera(self.worker_home)
                self.worker_home.close()
                del self.worker_home
        except Exception as e:
            print("⚠️ Error cerrando vistas principales/cámara en logout:", e)

        try:
            # 🔴 Apaga en modo bloqueante (estamos cambiando de vista)
            turn_off_all_actuators_safely(reason="cerrar_sesion", sync=True)
        except Exception as e:
            print("⚠️ Error apagando al cerrar sesión:", e)

        try:
            if hasattr(self, "hardware_thread") and self.hardware_thread is not None:
                self.hardware_thread.stop()
        except Exception as e:
            print("⚠️ No se pudo detener HydroBoxHardwareThread al cerrar sesión:", e)

        # La identidad del usuario no debe sobrevivir al logout.
        self.clear_authenticated_user()

        self.stack.setCurrentWidget(self.user_selection_view)


def _start_water_pump():
    if not HARDWARE_ENABLED:
        print("🛡️ Hardware deshabilitado: encendido inicial de bomba omitido.")
        return

    try:
        turn_on_water_pump_safely()
    except Exception as e:
        print("❌ Error en encendido inicial de bomba:", e)


def _shutdown_safely(window: AuthenticationWindow, reason="aboutToQuit/atexit/signal"):
    global _app_closing
    if _app_closing:
        return
    _app_closing = True

    print(f"🔻 Cierre ordenado invocado ({reason})")

    # ✅ Liberar cámara si hay ventanas abiertas
    try:
        if hasattr(window, "admin_home"):
            _release_home_camera(window.admin_home)
        if hasattr(window, "worker_home"):
            _release_home_camera(window.worker_home)
    except Exception as e:
        print("⚠️ Error liberando cámara en cierre ordenado:", e)

    try:
        # 1) Apagar TODO de forma BLOQUEANTE para asegurar OFF aunque el loop muera
        turn_off_all_actuators_safely(reason=reason, sync=True)
        # 2) Si el hilo existe, darle un respiro para drenar TX y luego detener
        if hasattr(window, "hardware_thread") and window.hardware_thread is not None and window.hardware_thread.isRunning():
            time.sleep(0.3)
            window.hardware_thread.stop()
    except Exception as e:
        print("⚠️ Problema durante cierre ordenado:", e)


def run_desktop_application(
    argv=None,
    *,
    application_factory=QApplication,
    window_factory=AuthenticationWindow,
    instance_lock_factory=ApplicationInstanceLock,
    logging_configurator=configure_logging,
):
    """Run one guarded Desktop instance and return its exit code."""
    logging_configurator()
    app = application_factory(sys.argv if argv is None else argv)
    app.setOrganizationName("HydroBox")
    app.setApplicationName("HydroBox Desktop")

    instance_lock = instance_lock_factory()
    if not instance_lock.acquire():
        LOGGER.warning(
            "HydroBox Desktop ya está ejecutándose para este usuario."
        )
        return 2

    window = None
    try:
        palette = QPalette()
        palette.setColor(QPalette.Window, QColor("#1E1B2E"))
        palette.setColor(QPalette.WindowText, QColor("#FFFFFF"))
        app.setPalette(palette)

        # The lock is held before this constructor schedules Automation
        # recovery or creates any hardware-facing application state.
        window = window_factory()

        LOGGER.info("HYDROBOX_MODE=%s", HYDROBOX_MODE)

        if DEVELOPMENT_MODE:
            LOGGER.info("Modo development: entrada directa al panel Admin.")
            LOGGER.info("Hardware forzado a OFF en modo development.")
            window.show_admin_panel()
        else:
            window.show()

            # Enciende la bomba 3 s después (protegido además por HARDWARE_ENABLED)
            QTimer.singleShot(3000, _start_water_pump)

            # Arranca el hilo principal. Si HARDWARE_ENABLED=False, el guard lo bloquea.
            window._start_hardware_thread_if_needed()

        def _on_about_to_quit():
            _shutdown_safely(window, reason="aboutToQuit")

        app.aboutToQuit.connect(_on_about_to_quit)
        atexit.register(lambda: _shutdown_safely(window, reason="atexit"))

        try:
            signal.signal(
                signal.SIGINT,
                lambda s, f: _shutdown_safely(window, reason="SIGINT"),
            )
            signal.signal(
                signal.SIGTERM,
                lambda s, f: _shutdown_safely(window, reason="SIGTERM"),
            )
        except Exception:
            pass

        return app.exec_()
    finally:
        if window is not None:
            try:
                _shutdown_safely(window, reason="finally")
            except Exception:
                pass
        instance_lock.release()


if __name__ == "__main__":
    sys.exit(run_desktop_application())
