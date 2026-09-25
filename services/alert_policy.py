from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from decimal import Decimal
import json


@dataclass(frozen=True)
class AlertCondition:
    alert_key: str
    severity_key: str
    subject_type: str
    subject_key: str
    summary: str
    detail: str
    occurred_at: datetime
    correlation_uuid: str | None = None

    @property
    def dedupe_key(self):
        return f"{self.alert_key}:{self.subject_type}:{self.subject_key}"


@dataclass(frozen=True)
class AlertEvaluation:
    active_conditions: tuple[AlertCondition, ...]
    evaluated_dedupe_keys: frozenset[str]


def derive_alert_evaluation(snapshot, *, now_utc=None, stale_after=timedelta(minutes=5)):
    if not isinstance(snapshot, dict):
        raise ValueError("snapshot debe ser un diccionario.")
    now = _utc_naive(now_utc or datetime.now(timezone.utc))
    if not isinstance(stale_after, timedelta) or stale_after <= timedelta(0):
        raise ValueError("stale_after debe ser positivo.")

    active = []
    evaluated = set()

    for sensor in snapshot.get("sensors", ()):
        key = _text(sensor.get("sensor_key"))
        captured_at = _optional_utc(sensor.get("captured_at"))
        value = _decimal(sensor.get("value"))
        minimum = _decimal(sensor.get("min_value"))
        maximum = _decimal(sensor.get("max_value"))
        if not key or captured_at is None:
            continue

        stale_key = _dedupe("telemetry_stale", "sensor", key)
        evaluated.add(stale_key)
        if now - captured_at > stale_after:
            active.append(AlertCondition(
                "telemetry_stale", "warning", "sensor", key,
                f"Telemetría antigua: {key}",
                "La última lectura válida superó el umbral de freshness.",
                captured_at, sensor.get("event_uuid"),
            ))

        if value is None or minimum is None or maximum is None:
            continue
        range_key = _dedupe("sensor_out_of_range", "sensor", key)
        evaluated.add(range_key)
        if key == "water_level":
            critical_key = _dedupe("water_level_critical", "sensor", key)
            evaluated.add(critical_key)
            if value < minimum:
                active.append(AlertCondition(
                    "water_level_critical", "critical", "sensor", key,
                    "Nivel de agua crítico",
                    "La última lectura válida está por debajo del mínimo del cultivo activo.",
                    captured_at, sensor.get("event_uuid"),
                ))
            elif value > maximum:
                active.append(_range_condition(sensor, key, captured_at))
        elif value < minimum or value > maximum:
            active.append(_range_condition(sensor, key, captured_at))

    for actuator in snapshot.get("actuators", ()):
        key = _text(actuator.get("actuator_key"))
        availability = _text(actuator.get("availability_key"))
        if not key or availability not in {"online", "offline"}:
            continue
        dedupe = _dedupe("actuator_offline", "actuator", key)
        evaluated.add(dedupe)
        if availability == "offline":
            active.append(AlertCondition(
                "actuator_offline", "warning", "actuator", key,
                f"Actuador fuera de línea: {key}",
                "La disponibilidad durable del actuador fue reportada como offline.",
                _optional_utc(actuator.get("last_seen_at")) or now,
            ))

    for command in snapshot.get("commands", ()):
        key = _text(command.get("command_uuid"))
        expires_at = _optional_utc(command.get("expires_at"))
        status = _text(command.get("status_key"))
        if not key or expires_at is None:
            continue
        dedupe = _dedupe("command_timeout", "command", key)
        evaluated.add(dedupe)
        if status in {"pending", "sent"} and expires_at <= now:
            active.append(AlertCondition(
                "command_timeout", "warning", "command", key,
                "Comando sin confirmación terminal",
                "La vigencia terminó mientras el command conserva un estado no terminal.",
                expires_at, key,
            ))

    for item in snapshot.get("dosing", ()):
        key = _text(item.get("subject_key"))
        status = _text(item.get("status_key"))
        if not key or status not in {"pending", "command_created", "completed", "failed", "expired"}:
            continue
        dedupe = _dedupe("dosing_failed", "dosing", key)
        evaluated.add(dedupe)
        if status in {"failed", "expired"}:
            active.append(AlertCondition(
                "dosing_failed", "critical", "dosing", key,
                "Dosificación no completada",
                "La última solicitud de dosificación terminó con fallo o expiración.",
                _optional_utc(item.get("evidence_at")) or now,
                item.get("request_uuid"),
            ))

    for item in snapshot.get("automation", ()):
        key = _text(item.get("rule_uuid"))
        status = _text(item.get("status_key"))
        if not key or status not in {"running", "dispatched", "skipped", "failed"}:
            continue
        dedupe = _dedupe("automation_failed", "automation", key)
        evaluated.add(dedupe)
        if status == "failed":
            active.append(AlertCondition(
                "automation_failed", "warning", "automation", key,
                "Ejecución de Automation fallida",
                "La última ejecución de la regla terminó con fallo durable.",
                _optional_utc(item.get("evidence_at")) or now,
                item.get("execution_uuid"),
            ))

    for device in snapshot.get("devices", ()):
        device_key = _text(device.get("device_key"))
        observed_at = _optional_utc(device.get("observed_at"))
        if not device_key or observed_at is None:
            continue
        edge_key = _dedupe("edge_offline", "device", device_key)
        evaluated.add(edge_key)
        if now - observed_at > stale_after:
            active.append(AlertCondition(
                "edge_offline", "critical", "device", device_key,
                "Edge sin health reciente",
                "El dispositivo había reportado health, pero la evidencia superó el umbral.",
                observed_at, device.get("event_uuid"),
            ))

        components = device.get("components", ())
        if isinstance(components, str):
            try:
                components = json.loads(components)
            except (TypeError, ValueError):
                components = ()
        serial = next((item for item in components if _text(item.get("component_key")) in {"serial", "serial_link", "arduino"}), None)
        if serial is None:
            continue
        serial_subject = f"{device_key}:serial_link"
        serial_key = _dedupe("arduino_offline", "device", serial_subject)
        state = _text(serial.get("state"))
        if state in {"online", "offline", "failed", "stopped"}:
            evaluated.add(serial_key)
        if state in {"offline", "failed", "stopped"}:
            active.append(AlertCondition(
                "arduino_offline", "critical", "device", serial_subject,
                "Arduino sin enlace operativo",
                "El health Edge reportó el enlace serial fuera de servicio.",
                _optional_utc(serial.get("updated_at")) or observed_at,
                device.get("event_uuid"),
            ))

    unique = {condition.dedupe_key: condition for condition in active}
    return AlertEvaluation(tuple(unique.values()), frozenset(evaluated))


def _range_condition(sensor, key, captured_at):
    return AlertCondition(
        "sensor_out_of_range", "warning", "sensor", key,
        f"Lectura fuera de rango: {key}",
        "La última lectura válida está fuera del rango del cultivo activo.",
        captured_at, sensor.get("event_uuid"),
    )


def _dedupe(alert_key, subject_type, subject_key):
    return f"{alert_key}:{subject_type}:{subject_key}"


def _text(value):
    return str(value or "").strip()


def _decimal(value):
    if value is None:
        return None
    try:
        return Decimal(str(value))
    except Exception:
        return None


def _optional_utc(value):
    if value is None:
        return None
    return _utc_naive(value)


def _utc_naive(value):
    if isinstance(value, str):
        value = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if not isinstance(value, datetime):
        raise ValueError("Timestamp inválido en evidencia de alertas.")
    if value.tzinfo is not None:
        return value.astimezone(timezone.utc).replace(tzinfo=None)
    return value
