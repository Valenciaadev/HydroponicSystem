# controllers/actuadores_serial.py
import os
import glob
import time
import serial

# Puedes forzar el puerto manualmente si un día lo ocupas:
# export HYDROBOX_ARDUINO_PORT=/dev/ttyUSB0
PREFERRED_PORT = os.environ.get("HYDROBOX_ARDUINO_PORT", "/dev/ttyACM0")

_arduino = None


def _pick_port(preferred: str = None):
    """Elige el mejor puerto disponible (estable primero)."""
    if preferred and os.path.exists(preferred):
        return preferred

    # Mejor opción: ruta estable (no cambia aunque sea ACM0/USB0)
    by_id = sorted(glob.glob("/dev/serial/by-id/*"))
    if by_id:
        return by_id[0]

    # Fallbacks comunes
    acm = sorted(glob.glob("/dev/ttyACM*"))
    if acm:
        return acm[0]

    usb = sorted(glob.glob("/dev/ttyUSB*"))
    if usb:
        return usb[0]

    return None


def conectar():
    """Conecta (lazy) al Arduino Nano."""
    global _arduino
    if _arduino and getattr(_arduino, "is_open", False):
        return _arduino

    port = _pick_port(PREFERRED_PORT)
    if not port:
        print("❌ No se encontró Arduino (busqué /dev/serial/by-id, ttyACM*, ttyUSB*).")
        _arduino = None
        return None

    try:
        _arduino = serial.Serial(port, 9600, timeout=1)
        time.sleep(2)  # Nano listo
        print(f"✅ Arduino Nano conectado en {port}")
        return _arduino
    except Exception as e:
        print(f"❌ Error al conectar con Arduino Nano en {port}: {e}")
        _arduino = None
        return None


def enviar_comando(comando: str, dispositivo: str = None):
    """
    Mantengo 'dispositivo' por compatibilidad con tu UI, pero es el MISMO Arduino.
    """
    ser = conectar()
    if not ser:
        return False

    try:
        cmd = (str(comando).strip() + "\n").encode("utf-8")
        ser.write(cmd)
        ser.flush()
        print(f"📤 Comando enviado{f' ({dispositivo})' if dispositivo else ''}: {comando}")
        return True
    except Exception as e:
        print(f"❌ Error al enviar comando: {e}")
        return False