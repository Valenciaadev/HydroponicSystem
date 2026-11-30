"""Spanish labels for durable data; persistence and transport keys stay intact."""

from datetime import datetime, timezone
import pytz
from services.automation_service import DEFAULT_TIMEZONE

SUBJECT_NAMES = {
    "ph": "pH del agua", "orp": "Potencial del agua", "water_temperature": "Temperatura del agua",
    "water_level": "Nivel del agua", "air_temperature": "Temperatura del aire", "air_humidity": "Humedad del aire",
    "water_pump": "Bomba de agua", "led_lamp": "Lámpara", "fan": "Ventilador",
    "flora_grow_pump": "Bomba Flora Grow", "flora_micro_pump": "Bomba Flora Micro", "flora_bloom_pump": "Bomba Flora Bloom",
}


def execution_result(execution):
    """Dispatch is not completion; a skip may be unrelated to a late schedule."""
    return {"running": "En preparación", "dispatched": "Orden enviada al equipo",
            "skipped": "No se ejecutó", "failed": "No pudo ejecutarse"}.get(execution.get("status_key"), "Por comprobar")


def execution_action(execution):
    actuator = execution.get("actuator_name") or SUBJECT_NAMES.get(execution.get("actuator_key"), "el equipo")
    if execution.get("action_key") == "set_state":
        verb = {0: "Apagar", 1: "Encender"}.get(execution.get("target_state"), "Encender / apagar")
        return f"{verb} · {actuator}"
    if execution.get("action_key") == "run_for":
        seconds = execution.get("duration_seconds")
        duration = f" durante {seconds} segundos" if seconds is not None else " por un tiempo"
        return f"Activar {actuator}{duration}"
    if execution.get("action_key") == "nutrient_dose":
        amount = execution.get("amount_ml")
        quantity = f"{amount} ml de " if amount is not None else ""
        return "Dosificar " + quantity + str(execution.get("nutrient_name") or "nutriente")
    return "Acción programada"


def presentation_datetime(value):
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    if not isinstance(value, datetime):
        return None
    return value.replace(tzinfo=timezone.utc) if value.tzinfo is None else value


def local_time(value, timezone_name=DEFAULT_TIMEZONE, *, date_only=False):
    value = presentation_datetime(value)
    if value is None:
        return "—"
    date_format = "%d/%m/%Y" if date_only else "%d/%m/%Y %H:%M"
    return value.astimezone(pytz.timezone(timezone_name)).strftime(date_format)


def notification_text(alert):
    subject = SUBJECT_NAMES.get(alert.get("subject_key"), "el sistema")
    texts = {
        "telemetry_stale": (f"La lectura de {subject} lleva tiempo sin actualizarse", "Revisa la conexión del sensor antes de usar esa medición."),
        "sensor_out_of_range": (f"La lectura de {subject} está fuera del rango recomendado", "Revisa la medición y las condiciones del cultivo."),
        "water_level_critical": ("El nivel de agua es demasiado bajo", "Revisa el depósito y el suministro de agua."),
        "actuator_offline": (f"No hay conexión con {subject}", "Revisa la conexión del equipo."),
        "command_timeout": ("Una orden sigue sin confirmarse", "Comprueba el equipo antes de enviar otra orden. No se ha confirmado que se ejecutara."),
        "dosing_failed": ("Una dosificación no se completó", "Revisa la solicitud y el equipo antes de repetir la dosis."),
        "automation_failed": ("Una automatización no pudo ejecutarse", "Revisa su configuración y la conexión del equipo."),
        "edge_offline": ("El equipo principal dejó de responder", "Revisa su alimentación y conexión de red."),
        "arduino_offline": ("El controlador de sensores y actuadores no responde", "Revisa la conexión con el controlador."),
    }
    if alert.get("alert_key") in texts:
        return texts[alert["alert_key"]]
    # Historical rows may lack alert_key in older projections; avoid presenting
    # internal UUIDs or English summaries as user instructions.
    subject_type = alert.get("subject_type")
    fallback = {"automation": "automation_failed", "dosing": "dosing_failed", "command": "command_timeout", "device": "edge_offline"}.get(subject_type)
    return texts.get(fallback, ("Hay un incidente que requiere revisión", "Revisa el estado del sistema y sus conexiones."))
