# models/hardware_thread.py
from collections import deque
from threading import Lock
from PyQt5.QtCore import pyqtSignal, QThread, pyqtSlot

import os
import time
import serial
import re
import pytz
from datetime import datetime
from time import monotonic

from serial.tools import list_ports

# GPIO backend: Jetson primero, luego Raspberry. Si no hay, se desactiva ultrasónico.
GPIO = None
GPIO_BACKEND = None
try:
    import Jetson.GPIO as GPIO  # Jetson Nano / Xavier / Orin
    GPIO_BACKEND = "jetson"
except Exception:
    try:
        import RPi.GPIO as GPIO  # Raspberry Pi
        GPIO_BACKEND = "rpi"
    except Exception:
        GPIO = None
        GPIO_BACKEND = None

# Reuse the central database persistence function.
from models.database import save_measurements_every_6h


ACTUATOR_SERIAL_COMMANDS = {
    "fan": {0: "AP", 1: "EN"},
    "led_lamp": {0: "OFF", 1: "ON"},
    # La bomba de agua actual es active-low.
    "water_pump": {0: "BAON", 1: "BAOFF"},
}


class HydroBoxHardwareThread(QThread):

    # ---- Señales públicas ----
    tx_command     = pyqtSignal(bytes)   # ← ENVÍO CENTRALIZADO DE COMANDOS (UI → hilo)
    sensor_data = pyqtSignal(dict)
    log            = pyqtSignal(str)
    started_dose   = pyqtSignal(str)
    finished_dose  = pyqtSignal(str)
    error          = pyqtSignal(str)
    db_saved       = pyqtSignal(dict)

    def __init__(
        self,
        poolkit_port="/dev/ttyUSB0",   # ESP32 (PH/ORP/TEMP_agua)
        environment_port="/dev/ttyACM0",  # Arduino Nano (TEMP_aire/HUM + bombas)
        baudrate=9600,
        trig_pin=8, echo_pin=10, tank_height=45,
        tz_name="America/Mexico_City",
        weekday=0, hour=10, minute=0,
        pump1_duration_ms=3452, pump2_duration_ms=3452, pump3_duration_ms=1708,
        legacy_dosing_schedule_enabled=False,
        parent=None
    ):
        super().__init__(parent)

        # Permite override por variables de entorno (útil en Jetson)
        poolkit_port_env = os.environ.get("HYDROBOX_POOLKIT_PORT")
        environment_port_env = os.environ.get("HYDROBOX_ENVIRONMENT_PORT") or os.environ.get("HYDROBOX_AMBIENTE_PORT")
        if poolkit_port_env:
            poolkit_port = poolkit_port_env
        if environment_port_env:
            environment_port = environment_port_env

        # Puertos
        self.poolkit_port  = poolkit_port
        self.environment_port = environment_port
        self.baudrate      = baudrate

        # Ultrasónico
        self.trig = trig_pin
        self.echo = echo_pin
        self.tank_height = float(tank_height)

        # Dosis (scheduler)
        self._tz = pytz.timezone(tz_name)
        self.weekday = int(weekday)
        self.hour    = int(hour)
        self.minute  = int(minute)

        # Scheduler histórico de dosificación.
        #
        # Se conserva temporalmente para facilitar su retirada
        # durante Domain 7, pero queda DESACTIVADO por defecto.
        # Ninguna dosificación automática debe ocurrir de forma
        # invisible mientras se construye Automation & Scheduling.
        self.legacy_dosing_schedule_enabled = bool(
            legacy_dosing_schedule_enabled
        )

        # ms para compatibilidad con la UI
        self.pump1_duration_ms = int(pump1_duration_ms)
        self.pump2_duration_ms = int(pump2_duration_ms)
        self.pump3_duration_ms = int(pump3_duration_ms)
        # s internos
        self.pump1_duration_s = self.pump1_duration_ms / 1000.0
        self.pump2_duration_s = self.pump2_duration_ms / 1000.0
        self.pump3_duration_s = self.pump3_duration_ms / 1000.0

        # Flags
        self._running = True
        self._ran_today = False
        self._manual_trigger = False

        # Serial handlers
        self.poolkit_serial = None    # ESP32
        self.environment_serial  = None    # Arduino Nano

        # Cola TX para comandos UI → Arduino (sin reabrir serial)
        self.tx_queue = deque()
        self._tx_lock = Lock()          # ← acceso seguro entre hilos

        # Máquina de estados de dosificación
        self._dose_active = False
        self._dose_steps = []
        self._dose_idx = 0
        self._dose_next_ts = 0.0
        self._dose_label = ""
        self._dose_custom = None
        self._dose_request_lock = Lock()
        self._last_dose_state = "idle"

        # Ejecuciones temporales de actuadores no dosificadores.
        self._timed_actuator_lock = Lock()
        self._timed_actuator_requests = deque()
        self._timed_actuator_keys = set()
        self._timed_actuator_active = {}

        # Cache últimos datos
        self._latest_sensor_data = {
            "water_temperature": None, "ph": None, "orp": None,
            "air_temperature": None, "air_humidity": None, "water_level": None,
            "dosing_active": False, "dosing_stage": "idle",
            "timestamp": None
        }

        # Guardado por franja
        self._last_saved_slot = None

        # GPIO (Jetson/RPi). Si no está disponible, solo se desactiva ultrasónico.
        self._gpio_ok = False
        if GPIO is not None:
            try:
                GPIO.setwarnings(False)
                GPIO.setmode(GPIO.BOARD)
                GPIO.setup(self.trig, GPIO.OUT, initial=GPIO.LOW)
                GPIO.setup(self.echo, GPIO.IN)
                self._gpio_ok = True
            except Exception as e:
                self._gpio_ok = False
                # No crashear por GPIO: solo reporta y continúa
                try:
                    self.error.emit(f"[GPIO] No se pudo inicializar ({GPIO_BACKEND}): {e}")
                except Exception:
                    pass

    # ----------------- Helpers: autodetección de puertos -----------------
    @staticmethod
    def _port_exists(path: str) -> bool:
        try:
            return bool(path) and os.path.exists(path)
        except Exception:
            return False

    @staticmethod
    def _find_port_by_keywords(keywords, exclude_devices=None):
        exclude_devices = exclude_devices or set()
        normalized_keywords = [keyword.lower() for keyword in (keywords or [])]

        for p in list_ports.comports():
            dev = getattr(p, "device", "") or ""
            if not dev or dev in exclude_devices:
                continue

            desc = (getattr(p, "description", "") or "").lower()
            manuf = (getattr(p, "manufacturer", "") or "").lower()
            hwid = (getattr(p, "hwid", "") or "").lower()

            searchable_text = f"{dev.lower()} {desc} {manuf} {hwid}"

            if any(keyword in searchable_text for keyword in normalized_keywords):
                return dev
        return None

    def _resolve_ports(self):
        """
        Si los puertos configurados no existen en Jetson (/dev/ttyACM0 cambia mucho),
        intentamos detectar automáticamente sin confundir PoolKit vs Arduino.
        """
        # Typical USB-serial chipset/device keywords used for autodetection.
        pool_keywords = [
            "esp32", "espressif", "cp210", "cp210x", "silicon labs", "usb uart", "uart"
        ]
        environment_keywords = [
            "arduino", "nano", "ch340", "ft232", "usb2.0-serial", "usb serial", "wch"
        ]

        # 1) Resolver poolkit
        if not self._port_exists(self.poolkit_port):
            found_pool = self._find_port_by_keywords(pool_keywords)
            if found_pool:
                self.poolkit_port = found_pool

        # 2) Resolver ambiente excluyendo el poolkit para no cruzarlos
        exclude = set()
        if self._port_exists(self.poolkit_port):
            exclude.add(self.poolkit_port)

        if not self._port_exists(self.environment_port):
            found_environment = self._find_port_by_keywords(environment_keywords, exclude_devices=exclude)
            if found_environment:
                self.environment_port = found_environment
            else:
                # Último fallback: cualquier puerto disponible que no sea el poolkit
                any_port = self._find_port_by_keywords(["ttyacm", "ttyusb"], exclude_devices=exclude)
                if any_port:
                    self.environment_port = any_port

    # ---------- API pública ----------
    def stop(self):
        """
        Detiene el hilo y garantiza que se envíen los comandos pendientes (ALL_OFF/BAON, etc.)
        antes de cerrar el puerto serie.
        """
        # Prioridad: abortar dosificación y drenar TX antes de cerrar
        self._dose_active = False

        with self._dose_request_lock:
            self._dose_custom = None

        self._running = False

        # Drenaje bloqueante de la cola de TX (hasta 2 s)
        try:
            self._flush_tx_blocking(timeout=2.0, spacing=0.12)
        except Exception:
            pass

        # Limpieza GPIO y cierre del hilo
        try:
            if self._gpio_ok and GPIO is not None:
                GPIO.cleanup()
        except Exception:
            pass

        # No llamamos a quit()/exec_; nuestro run() sale por _running = False
        self.wait(1000)  # espera breve a que termine run()
        self._close_serials()

    def dose_now(self):
        self._manual_trigger = True

    def _environment_adapter_available(self):
        return bool(
            self._running
            and self.environment_serial is not None
            and getattr(self.environment_serial, "is_open", False)
        )

    @staticmethod
    def _actuator_serial_command(actuator_key, state):
        try:
            state = int(state)
        except (TypeError, ValueError):
            return None
        return ACTUATOR_SERIAL_COMMANDS.get(actuator_key, {}).get(state)

    def set_actuator_state(self, actuator_key, state) -> bool:
        """Accept a logical permanent state request; this is not an ACK."""
        command = self._actuator_serial_command(actuator_key, state)
        if command is None or not self._environment_adapter_available():
            return False
        with self._timed_actuator_lock:
            if actuator_key in self._timed_actuator_keys:
                return False
        self.tx_command.emit(command.encode("utf-8"))
        return True

    def run_actuator_for(self, actuator_key, duration_ms) -> bool:
        """Queue a timed non-dosing action; acceptance is not physical ACK."""
        try:
            duration_ms = int(duration_ms)
        except (TypeError, ValueError):
            return False
        if (
            duration_ms <= 0
            or self._actuator_serial_command(actuator_key, 1) is None
            or not self._environment_adapter_available()
        ):
            return False
        with self._timed_actuator_lock:
            if actuator_key in self._timed_actuator_keys:
                return False
            self._timed_actuator_keys.add(actuator_key)
            self._timed_actuator_requests.append(
                (actuator_key, duration_ms / 1000.0)
            )
        return True

    def _advance_timed_actuators(self):
        now = monotonic()
        with self._timed_actuator_lock:
            while self._timed_actuator_requests:
                actuator_key, duration_seconds = (
                    self._timed_actuator_requests.popleft()
                )
                on_command = self._actuator_serial_command(actuator_key, 1)
                self._enqueue_tx(on_command.encode("utf-8"))
                self._timed_actuator_active[actuator_key] = (
                    now + duration_seconds
                )

            expired = [
                actuator_key
                for actuator_key, deadline in self._timed_actuator_active.items()
                if now >= deadline
            ]
            for actuator_key in expired:
                off_command = self._actuator_serial_command(actuator_key, 0)
                self._enqueue_tx(off_command.encode("utf-8"))
                del self._timed_actuator_active[actuator_key]
                self._timed_actuator_keys.discard(actuator_key)

    def dose_pump(self, pump: int, ms: int) -> bool:
        """
        Try to accept one immediate dosing request.

        True means accepted by the local dosing adapter.
        It does NOT mean that Arduino physically completed it.
        """
        if pump not in (1, 2, 3) or ms <= 0:
            self.error.emit(
                f"[DOSIS] Parámetros inválidos pump={pump} ms={ms}"
            )
            return False

        if not self._running:
            self.error.emit(
                "[DOSIS] El hilo de hardware está detenido."
            )
            return False

        serial_connection = self.environment_serial

        if (
            serial_connection is None
            or not getattr(
                serial_connection,
                "is_open",
                False,
            )
        ):
            self.error.emit(
                "[DOSIS] Arduino no disponible para dosificar."
            )
            return False

        with self._dose_request_lock:
            if (
                self._dose_active
                or self._dose_custom is not None
            ):
                self.error.emit(
                    "[DOSIS] Ya existe una dosificación "
                    "activa o pendiente."
                )
                return False

            self._dose_custom = (
                pump,
                ms / 1000.0,
            )

        self.log.emit(
            f"[DOSIS] Petición puntual B{pump} "
            f"por {ms} ms aceptada."
        )

        return True

    def update_schedule(self, weekday: int = None, hour: int = None, minute: int = None):
        if weekday is not None:
            self.weekday = int(weekday)
        if hour is not None:
            self.hour = int(hour)
        if minute is not None:
            self.minute = int(minute)
        self.log.emit(f"[CFG] Programación → Día {self.weekday}, {self.hour:02d}:{self.minute:02d}")

    def update_dose_times(
        self,
        pump1_ms: int = None,
        pump2_ms: int = None,
        pump3_ms: int = None,
    ):
        if pump1_ms is not None:
            self.pump1_duration_ms = int(pump1_ms)
            self.pump1_duration_s = self.pump1_duration_ms / 1000.0
        if pump2_ms is not None:
            self.pump2_duration_ms = int(pump2_ms)
            self.pump2_duration_s = self.pump2_duration_ms / 1000.0
        if pump3_ms is not None:
            self.pump3_duration_ms = int(pump3_ms)
            self.pump3_duration_s = self.pump3_duration_ms / 1000.0
        self.log.emit(f"[CFG] Tiempos → B1:{self.pump1_duration_s}s B2:{self.pump2_duration_s}s B3:{self.pump3_duration_s}s")

    # ---------- RX/TX ----------
    @pyqtSlot(bytes)
    def _enqueue_tx(self, data: bytes):
        """Recibe comandos desde la UI y los encola para enviarlos por el puerto del Arduino."""
        try:
            if not isinstance(data, (bytes, bytearray)):
                data = bytes(data)
            if not data.endswith(b"\n"):
                data += b"\n"
            with self._tx_lock:
                self.tx_queue.append(data)
        except Exception as e:
            self.error.emit(f"TX enqueue error: {e}")

    def _pump_tx(self, max_per_loop=8, spacing=0.12):
        """
        Drena hasta max_per_loop comandos por iteración con pequeño espaciamiento.
        Esto permite que secuencias como ALL_OFF/BAON lleguen completas antes de detener el hilo.
        """
        if (self.environment_serial is None) or (not getattr(self.environment_serial, "is_open", False)):
            return
        sent = 0
        while sent < max_per_loop:
            with self._tx_lock:
                if not self.tx_queue:
                    break
                data = self.tx_queue.popleft()
            try:
                self.environment_serial.write(data)
                self.environment_serial.flush()
            except serial.SerialException as e:
                self.error.emit(f"TX error: {e}")
                self._safe_close(self.environment_serial)
                self.environment_serial = None
                # Reinsertar y salir; se reintentará cuando el puerto vuelva
                with self._tx_lock:
                    self.tx_queue.appendleft(data)
                break
            sent += 1
            time.sleep(spacing)

    def _flush_tx_blocking(self, timeout=2.0, spacing=0.12):
        """
        Envía de forma bloqueante todo lo pendiente en la cola de TX o hasta que
        expire el timeout. No depende del bucle principal.
        """
        t0 = monotonic()
        while True:
            if (self.environment_serial is None) or (not getattr(self.environment_serial, "is_open", False)):
                break
            with self._tx_lock:
                empty = (len(self.tx_queue) == 0)
            if empty:
                break
            self._pump_tx(max_per_loop=8, spacing=spacing)
            if monotonic() - t0 > timeout:
                self.error.emit("[SER][TX] Flush timeout: quedaron comandos sin enviar.")
                break

    # ---------- Ciclo del hilo ----------
    def run(self):
        self.log.emit("[HydroBox] Hilo principal iniciado.")
        self.tx_command.connect(self._enqueue_tx)

        # Autodetecta puertos (Jetson) si los configurados no existen
        self._resolve_ports()
        self._open_serials(initial=True)

        while self._running:
            try:
                self._ensure_serials()

                self._pump_tx()

                self._advance_timed_actuators()

                # 1) Lectura PoolKit (ESP32)
                self._read_poolkit()

                # 2) Lectura Ambiente + Nivel (Arduino + ultrasónico si hay GPIO)
                self._read_environment_and_level()

                # 3) Scheduler y progreso de dosificación
                self._check_dosing_schedule()
                self._advance_dose()

                # 4) Guardado periódico
                self._save_if_due()

                # 5) Emisión UI
                self._emit_update()

                self._pump_tx()

                time.sleep(0.12)
            except Exception as e:
                self.error.emit(f"[HydroBox] Loop error: {e}")
                time.sleep(0.3)

        try:
            self._flush_tx_blocking(timeout=0.6, spacing=0.08)
        except Exception:
            pass

        self._close_serials()
        self.log.emit("[HydroBox] Hilo principal finalizado.")

    # ---------- Serial: abrir/cerrar/asegurar ----------
    def _open_serials(self, initial=False):
        # Autodetecta otra vez si algo cambió
        self._resolve_ports()

        # ESP32
        try:
            if self.poolkit_serial is None and self._port_exists(self.poolkit_port):
                self.poolkit_serial = serial.Serial(self.poolkit_port, self.baudrate, timeout=0.1)
                time.sleep(2)
                if initial:
                    self.log.emit(f"[SER] Conectado PoolKit en {self.poolkit_port}")
        except Exception as e:
            if initial:
                self.error.emit(f"[SER] PoolKit no disponible: {e}")
            self.poolkit_serial = None

        # Arduino Nano (sin reset por DTR/RTS)
        try:
            if self.environment_serial is None and self._port_exists(self.environment_port):
                self.environment_serial = serial.Serial(
                    self.environment_port,
                    self.baudrate,
                    timeout=0.05,
                    rtscts=False,
                    dsrdtr=False,
                )
                try:
                    self.environment_serial.setDTR(False)
                    self.environment_serial.setRTS(False)
                except Exception:
                    pass

                time.sleep(1.0)

                try:
                    self.environment_serial.reset_input_buffer()
                    self.environment_serial.write(b"LEER\n")
                    self.environment_serial.write(b"TON\n")
                except Exception:
                    pass

                if initial:
                    self.log.emit(f"[SER] Conectado Arduino en {self.environment_port}")
        except Exception as e:
            if initial:
                self.error.emit(f"[SER] Arduino no disponible: {e}")
            self.environment_serial = None

    def _ensure_serials(self):
        if (self.poolkit_serial is None) or (not getattr(self.poolkit_serial, "is_open", False)):
            self._safe_close(self.poolkit_serial)
            self.poolkit_serial = None
            self._open_serials()
        if (self.environment_serial is None) or (not getattr(self.environment_serial, "is_open", False)):
            self._safe_close(self.environment_serial)
            self.environment_serial = None
            self._open_serials()

    def _close_serials(self):
        self._safe_close(self.poolkit_serial)
        self.poolkit_serial = None
        self._safe_close(self.environment_serial)
        self.environment_serial = None

    @staticmethod
    def _safe_close(ser):
        try:
            if ser and ser.is_open:
                ser.close()
        except Exception:
            pass

    # ---------- Lecturas ----------
    def _read_poolkit(self):
        if not self.poolkit_serial:
            return
        try:
            line = self.poolkit_serial.readline().decode("utf-8", errors="ignore").strip()
            if not line:
                return
            # Formato: "TEMP:xx.x,PH:xx.xx,ORP:xxx"
            try:
                data = dict(item.split(":") for item in line.split(","))
                temp = float(data.get("TEMP", "nan"))
                ph   = float(data.get("PH", "nan"))
                orp  = float(data.get("ORP", "nan"))
                if temp == temp:
                    self._latest_sensor_data["water_temperature"] = temp
                if ph == ph:
                    self._latest_sensor_data["ph"] = ph
                if orp == orp:
                    self._latest_sensor_data["orp"] = orp
            except Exception:
                pass
        except serial.SerialException as e:
            self.error.emit(f"[SER] PoolKit lectura: {e}")
            self._safe_close(self.poolkit_serial)
            self.poolkit_serial = None

    def _read_environment_and_level(self):
        # Ultrasonico (solo si GPIO está disponible en Jetson/RPi)
        if self._gpio_ok and GPIO is not None:
            try:
                GPIO.output(self.trig, False)
                time.sleep(0.0002)
                GPIO.output(self.trig, True)
                time.sleep(0.00001)
                GPIO.output(self.trig, False)

                start = time.time()
                timeout = start + 0.03
                while GPIO.input(self.echo) == 0 and time.time() < timeout:
                    pass
                pulse_start = time.time()
                timeout2 = pulse_start + 0.03
                while GPIO.input(self.echo) == 1 and time.time() < timeout2:
                    pass
                pulse_end = time.time()
                pulse = pulse_end - pulse_start
                distance = pulse * 17150.0  # cm aprox
                if 2.0 < distance < 400.0:
                    water_level = round(self.tank_height - distance, 2)
                    self._latest_sensor_data["water_level"] = float(water_level)
            except Exception:
                pass

        # Temp/Humedad (Arduino)
        if not self.environment_serial:
            return

        t_end = time.time() + 0.15
        try:
            while time.time() < t_end:
                raw = self.environment_serial.readline().decode("utf-8", errors="ignore").strip()
                if not raw:
                    break

                upper_raw = raw.upper()

                if ("HUM" in upper_raw) or ("HUMEDAD" in upper_raw) or ("TEMP" in upper_raw) or ("TEMPERAT" in upper_raw):
                    self.log.emit(f"[SER][AMB] {raw}")

                # Combinado
                m_combo = re.search(
                    r"(?i)(?:hum\w*|humedad\w*)[^0-9\-]*([-+]?\d+(?:\.\d+)?)\s*%?.*?"
                    r"(?:temp\w*|temperatura\w*)[^0-9\-]*([-+]?\d+(?:\.\d+)?)",
                    raw
                )
                if m_combo:
                    try:
                        self._latest_sensor_data["air_humidity"] = float(m_combo.group(1))
                    except Exception:
                        pass
                    try:
                        self._latest_sensor_data["air_temperature"] = float(m_combo.group(2))
                    except Exception:
                        pass
                    continue

                # Humedad sola
                m_hum = re.search(
                    r"(?i)(?:\bhum\b|humedad|hra|hrel)[^0-9\-]*[:=\s]\s*([-+]?\d+(?:\.\d+)?)\s*%?",
                    raw
                )
                if m_hum:
                    try:
                        self._latest_sensor_data["air_humidity"] = float(m_hum.group(1))
                    except Exception:
                        pass
                    continue

                # Temperatura sola
                m_temp = re.search(
                    r"(?i)(?:temp(?:_aire)?|temperatura)[^0-9\-]*[:=\s]\s*([-+]?\d+(?:\.\d+)?)",
                    raw
                )
                if m_temp:
                    try:
                        self._latest_sensor_data["air_temperature"] = float(m_temp.group(1))
                    except Exception:
                        pass
                    continue

                # Último recurso
                if "HUM" in upper_raw or "HUMEDAD" in upper_raw:
                    m_any = re.search(r"([-+]?\d+(?:\.\d+)?)", raw)
                    if m_any:
                        try:
                            self._latest_sensor_data["air_humidity"] = float(m_any.group(1))
                        except Exception:
                            pass
                        continue

        except serial.SerialException as e:
            self.error.emit(f"[SER] Arduino lectura: {e}")
            self._safe_close(self.environment_serial)
            self.environment_serial = None

    # ---------- Dosificación ----------
    def _check_dosing_schedule(self):
        now = datetime.now(self._tz)

        if now.hour == 0 and now.minute == 0 and self._ran_today:
            self._ran_today = False
            self.log.emit("[DOSIS] Reset diario listo.")

        if (
            self.legacy_dosing_schedule_enabled
            and now.weekday() == self.weekday
            and now.hour == self.hour
            and now.minute == self.minute
            and (not self._ran_today)
            and (not self._dose_active)
        ):
            self._schedule_full_dose(
                "programada"
            )
            self._ran_today = True

        if self._manual_trigger and (not self._dose_active):
            self._manual_trigger = False
            self._schedule_full_dose("manual")

        custom_request = None

        with self._dose_request_lock:
            if (
                self._dose_custom is not None
                and not self._dose_active
            ):
                custom_request = (
                    self._dose_custom
                )
                self._dose_custom = None

        if custom_request is not None:
            pump, seconds = custom_request
            self._schedule_single_dose(
                pump,
                seconds,
            )

    def _schedule_full_dose(self, label: str):
        self._dose_steps = [
            ("BON1\n",  self.pump1_duration_s, "B1 ON"),
            ("BOFF1\n", 0.4,       "B1 OFF"),
            ("BON2\n",  self.pump2_duration_s, "B2 ON"),
            ("BOFF2\n", 0.4,       "B2 OFF"),
            ("BON3\n",  self.pump3_duration_s, "B3 ON"),
            ("BOFF3\n", 0.0,       "B3 OFF"),
        ]
        self._start_dose(label)

    def _schedule_single_dose(self, pump: int, seconds: float):
        command_on = f"BON{pump}\n"
        command_off = f"BOFF{pump}\n"
        self._dose_steps = [
            (command_on,  seconds, f"B{pump} ON"),
            (command_off, 0.0,  f"B{pump} OFF"),
        ]
        self._start_dose(f"puntual B{pump}")

    def _start_dose(self, label: str):
        if not self.environment_serial:
            self.error.emit("[DOSIS] Arduino no disponible para dosificar.")
            return
        self._dose_active = True
        self._dose_idx = 0
        self._dose_next_ts = 0.0
        self._dose_label = label
        self._last_dose_state = "start"
        timestamp = datetime.now(self._tz).strftime("%Y-%m-%d %H:%M:%S")
        self.started_dose.emit(f"[{timestamp}] Iniciando dosificación ({label})...")
        self.log.emit(f"[DOSIS] Secuencia ({label}) preparada.")

    def _advance_dose(self):
        self._latest_sensor_data["dosing_active"] = bool(self._dose_active)
        self._latest_sensor_data["dosing_stage"] = self._last_dose_state

        if (not self._dose_active) or (not self.environment_serial):
            return

        now = monotonic()
        if self._dose_next_ts == 0.0 or now >= self._dose_next_ts:
            if self._dose_idx >= len(self._dose_steps):
                self._dose_active = False
                self._last_dose_state = "idle"
                timestamp = datetime.now(self._tz).strftime("%Y-%m-%d %H:%M:%S")
                self.finished_dose.emit(f"[{timestamp}] Dosificación completa ({self._dose_label}).")
                return

            command, wait_seconds, label = self._dose_steps[self._dose_idx]
            try:
                self.environment_serial.write(command.encode("utf-8"))
                self._last_dose_state = label
                self.log.emit(f"[DOSIS] {label}")
            except serial.SerialException as e:
                self.error.emit(f"[DOSIS] Error serial al enviar '{command.strip()}': {e}")
                self._dose_active = False
                self._last_dose_state = "abort"
                return

            self._dose_next_ts = monotonic() + (wait_seconds if wait_seconds > 0 else 0.05)
            self._dose_idx += 1

    # ---------- Guardado ----------
    def _save_if_due(self):
        """Persist one snapshot at 00:00, 06:00, 12:00 and 18:00 local time."""
        now = datetime.now(self._tz)
        if now.minute != 0 or now.hour not in {0, 6, 12, 18}:
            return

        slot = (now.date(), now.hour)
        if self._last_saved_slot == slot:
            return

        ph = self._latest_sensor_data.get("ph")
        orp = self._latest_sensor_data.get("orp")
        water_temperature = self._latest_sensor_data.get("water_temperature")
        water_level = self._latest_sensor_data.get("water_level")
        air_temperature = self._latest_sensor_data.get("air_temperature")
        air_humidity = self._latest_sensor_data.get("air_humidity")

        values = (
            ph,
            orp,
            water_temperature,
            water_level,
            air_temperature,
            air_humidity,
        )
        if all(value is None for value in values):
            self.log.emit("[DB] No hay datos para guardar en este momento.")
            return

        try:
            saved = save_measurements_every_6h(
                ph=ph,
                orp=orp,
                water_temperature=water_temperature,
                water_level=water_level,
                air_temperature=air_temperature,
                air_humidity=air_humidity,
            )
            if not saved:
                self.error.emit("[DB] No se pudo guardar la medición.")
                return

            payload = {
                "recorded_at": now.strftime("%Y-%m-%d %H:%M:%S"),
                "ph": ph,
                "orp": orp,
                "water_temperature": water_temperature,
                "water_level": water_level,
                "air_temperature": air_temperature,
                "air_humidity": air_humidity,
            }
            self.db_saved.emit(payload)
            self._last_saved_slot = slot
            self.log.emit(f"[DB] Guardado OK ({now.hour:02d}:00, intervalo de 6 h).")
        except Exception as error:
            self.error.emit(f"[DB] Error al guardar: {error}")

    # ---------- Emisión consolidada ----------
    def _emit_update(self):
        self._latest_sensor_data["timestamp"] = datetime.now(self._tz).strftime("%d/%m %H:%M:%S")
        self.sensor_data.emit(dict(self._latest_sensor_data))
