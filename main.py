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
from models.database import connect_db
from views.admin_login_view import AdminLoginView
from views.user_selection_view import UserSelectionView
from views.worker_login_view import WorkerLoginView
from views.home_view import HomeView
from views.title_bar import TitleBar

# La capa física solo se carga cuando realmente está habilitada.
# En development y en PCs Windows/Linux normales este módulo
# ni siquiera se importa.
HydroBoxHardwareThread = None

if HARDWARE_ENABLED:
    from models.hardware_thread import HydroBoxHardwareThread

DEFAULT_ENVIRONMENT_SERIAL_PORT = '/dev/ttyACM0'
DEFAULT_SERIAL_BAUDRATE = 9600
WATER_PUMP_NAME_PATTERN = "%Bomba de Agua%"
WATER_PUMP_ACTIVE_LOW = True

_app_closing = False  # evita limpieza duplicada


def _water_pump_serial_command(turn_on: bool) -> bytes:
    if WATER_PUMP_ACTIVE_LOW:
        return b'BAOFF' if turn_on else b'BAON'
    else:
        return b'BAON' if turn_on else b'BAOFF'


def _get_actuator_state(name_pattern: str):
    """Return 1/0 for an actuator, or None when the state cannot be read."""
    connection = None
    cursor = None
    try:
        connection = connect_db()
        if connection is None:
            return None
        cursor = connection.cursor()
        cursor.execute(
            "SELECT estado_actual FROM actuadores WHERE nombre LIKE %s LIMIT 1",
            (name_pattern,),
        )
        row = cursor.fetchone()
        if row is None:
            return None
        return int(row[0]) if row[0] is not None else None
    except Exception as error:
        print("⚠️ _get_actuator_state:", error)
        return None
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def _set_actuator_state(name_pattern: str, state: int):
    connection = None
    cursor = None
    try:
        connection = connect_db()
        if connection is None:
            return False
        cursor = connection.cursor()
        cursor.execute(
            "UPDATE actuadores SET estado_actual = %s WHERE nombre LIKE %s",
            (state, name_pattern),
        )
        connection.commit()
        return True
    except Exception as error:
        if connection is not None:
            connection.rollback()
        print("⚠️ _set_actuator_state:", error)
        return False
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


def _set_all_actuators_off():
    connection = None
    cursor = None
    try:
        connection = connect_db()
        if connection is None:
            return False
        cursor = connection.cursor()
        cursor.execute("UPDATE actuadores SET estado_actual = 0")
        connection.commit()
        return True
    except Exception as error:
        if connection is not None:
            connection.rollback()
        print("⚠️ _set_all_actuators_off:", error)
        return False
    finally:
        if cursor is not None:
            cursor.close()
        if connection is not None:
            connection.close()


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
    state = _get_actuator_state(WATER_PUMP_NAME_PATTERN)
    if state == 1:
        print("ℹ️ Bomba ya estaba encendida.")
        return False
    ok_serial = send_command(_water_pump_serial_command(True))
    if ok_serial:
        _set_actuator_state(WATER_PUMP_NAME_PATTERN, 1)  # DB = encendida
        print("✅ Bomba encendida (arranque).")
        return True
    print("❌ No se pudo encender la bomba por serial.")
    return False


def turn_off_all_actuators_safely(reason="salida", sync=False):
    commands = [
        b'ALL_OFF',   # Firmware-wide shutdown command when supported
        b'LAMPOFF', b'FANOFF',
        b'B1OFF', b'B2OFF', b'B3OFF',
        _water_pump_serial_command(False),  # ← BOMBA APAGADA físico
    ]

    try:
        hardware_thread = getattr(window, 'hardware_thread', None)
    except NameError:
        hardware_thread = None

    serial_ok = True

    if sync:
        if hardware_thread and hasattr(hardware_thread, 'tx_command') and hardware_thread.isRunning():
            # Enviar por el hilo, pero BLOQUEANTE (sin QTimer)
            for c in commands:
                hardware_thread.tx_command.emit(c)
                time.sleep(0.15)  # coincide con espaciamiento del hilo
        else:
            # Sin hilo: manda por serial directo (bloqueante)
            serial_ok = _send_serial_commands(commands)
    else:
        # Camino normal en ejecución (UI viva): programar con pequeños retardos
        for i, c in enumerate(commands):
            QTimer.singleShot(120 * i, lambda cc=c: send_command(cc))

    ok_db = _set_all_actuators_off()
    if ok_db:
        print("✅ Estados de actuadores = 0 en DB.")
    else:
        print("⚠️ No se pudo actualizar la DB al apagar todos.")

    return serial_ok and ok_db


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

    def _start_hardware_thread_if_needed(self):
        """Arranca el hilo una sola vez y cablea señales a los widgets existentes."""
        if not HARDWARE_ENABLED:
            print("🛡️ Hardware deshabilitado: HydroBoxHardwareThread no se iniciará.")
            return
        if (self.hardware_thread is None) or (not self.hardware_thread.isRunning()):
            self.hardware_thread = HydroBoxHardwareThread(
                poolkit_port='/dev/ttyUSB0',     # ESP32 (TEMP_agua/PH/ORP)
                environment_port=DEFAULT_ENVIRONMENT_SERIAL_PORT,       # Arduino (TEMP_aire/HUM/Nivel + bombas)
                baudrate=DEFAULT_SERIAL_BAUDRATE,
                trig_pin=8, echo_pin=10, tank_height=45,
                tz_name='America/Mexico_City',
                weekday=0, hour=10, minute=0,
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


if __name__ == "__main__":
    app = QApplication(sys.argv)

    palette = QPalette()
    palette.setColor(QPalette.Window, QColor("#1E1B2E"))
    palette.setColor(QPalette.WindowText, QColor("#FFFFFF"))
    app.setPalette(palette)

    # Launch the main authentication window.
    window = AuthenticationWindow()

    print(f"🧭 HYDROBOX_MODE={HYDROBOX_MODE}")

    if DEVELOPMENT_MODE:
        print("🧪 Modo development: entrando directamente al panel Admin.")
        print("🛡️ Hardware forzado a OFF en modo development.")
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
        signal.signal(signal.SIGINT, lambda s, f: _shutdown_safely(window, reason="SIGINT"))
        signal.signal(signal.SIGTERM, lambda s, f: _shutdown_safely(window, reason="SIGTERM"))
    except Exception:
        pass

    try:
        exit_code = app.exec_()
    finally:
        try:
            _shutdown_safely(window, reason="finally")
        except Exception:
            pass

    sys.exit(exit_code)