"""Evidence-based presentation models for Desktop operational UX."""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone


DEFAULT_STALE_AFTER = timedelta(minutes=5)
_HEALTH_KEYS = frozenset({"unknown", "online", "offline", "stale"})
_COMMAND_KEYS = frozenset(
    {
        "unknown",
        "requested",
        "sent",
        "accepted",
        "completed",
        "failed",
        "expired",
    }
)


@dataclass(frozen=True)
class StatusPresentation:
    key: str
    label: str
    detail: str
    tone: str
    observed_at: datetime | None = None
    age_seconds: int | None = None


class OperationalStatusService:
    """Translate durable evidence into conservative user-facing states."""

    def __init__(self, *, stale_after=DEFAULT_STALE_AFTER, now_utc=None):
        if not isinstance(stale_after, timedelta) or stale_after <= timedelta(0):
            raise ValueError("stale_after debe ser un timedelta positivo.")
        self.stale_after = stale_after
        self._now_utc = now_utc or (lambda: datetime.now(timezone.utc))

    def freshness(self, observed_at, *, subject="evidencia"):
        observed = _utc_datetime(observed_at)
        if observed is None:
            return _health(
                "unknown",
                "Sin lecturas todavía",
                f"Todavía no hay una fecha verificable para {subject}.",
            )

        now = _utc_datetime(self._now_utc())
        if now is None:
            raise RuntimeError("El reloj UX debe entregar un datetime válido.")
        age = now - observed
        if age < timedelta(0):
            return _health(
                "unknown",
                "Hora inconsistente",
                f"La fecha de {subject} está por delante del reloj local.",
                observed,
                0,
            )
        age_seconds = int(age.total_seconds())
        if age > self.stale_after:
            return _health(
                "stale",
                "Dato antiguo",
                f"La última {subject} tiene {_age_text(age_seconds)}.",
                observed,
                age_seconds,
            )
        return _health(
            "online",
            "Actualizada",
            f"Última {subject}: {_age_text(age_seconds)}.",
            observed,
            age_seconds,
        )

    def gateway(self, snapshot):
        if not isinstance(snapshot, Mapping):
            return _health(
                "unknown",
                "Edge desconocido",
                "El equipo no ofrece un reporte de estado.",
            )

        state = str(snapshot.get("connection_state") or "unknown")
        if state not in {"online", "offline"}:
            state = "unknown"
        mode = str(snapshot.get("mode") or "unknown")
        observed_at = _utc_datetime(snapshot.get("observed_at"))
        if mode == "simulation":
            detail = (
                "Modo de prueba: las órdenes están simuladas y el estado del equipo real no está confirmado."
                if state == "online"
                else "La simulación no está activa; el estado del equipo no está confirmado."
            )
        elif state == "offline":
            detail = "No hay conexión de control. Las acciones están deshabilitadas."
        elif state == "online":
            detail = "Conexión disponible. Cada orden necesita confirmación del equipo."
        else:
            detail = "Todavía no se conoce el estado de la conexión."
        labels = {
            "online": "Conexión disponible",
            "offline": "Sin conexión",
            "unknown": "Por comprobar",
        }
        return _health(state, labels[state], detail, observed_at)

    def actuator(self, actuator):
        if not isinstance(actuator, Mapping):
            return _health("unknown", "Desconocida", "Sin estado de actuador.")
        availability = str(actuator.get("availability_key") or "unknown")
        if availability == "offline":
            return _health(
                "offline",
                "Fuera de línea",
                "El último estado durable declaró el actuador fuera de línea.",
                _utc_datetime(actuator.get("last_seen_at")),
            )
        if availability != "online":
            return _health(
                "unknown",
                "Desconocida",
                "Todavía no existe evidencia física de disponibilidad.",
                _utc_datetime(actuator.get("last_seen_at")),
            )
        fresh = self.freshness(
            actuator.get("last_seen_at"), subject="evidencia del actuador"
        )
        if fresh.key == "online":
            return _health(
                "online",
                "En línea",
                fresh.detail,
                fresh.observed_at,
                fresh.age_seconds,
            )
        return fresh

    def telemetry(self, reading):
        if not isinstance(reading, Mapping) or reading.get("value") is None:
            return _health(
                "unknown",
                "Sin lectura",
                "Todavía no hay una medición para este sensor.",
            )
        return self.freshness(
            reading.get("captured_at"), subject="lectura del sensor"
        )

    def command(self, command):
        if not isinstance(command, Mapping):
            return _command(
                "unknown",
                "Sin órdenes recientes",
                "No existe una intención reciente para este actuador.",
            )
        status = str(command.get("status_key") or "unknown")
        if status == "pending":
            delayed = self._command_delay(
                command.get("requested_at"),
                command.get("expires_at"),
            )
            if delayed:
                return _command(
                    "requested",
                    "Solicitud demorada",
                    delayed,
                    _utc_datetime(command.get("requested_at")),
                    tone="warning",
                )
            return _command(
                "requested",
                "Solicitud registrada",
                "La intención es durable, pero todavía no consta envío al Edge.",
                _utc_datetime(command.get("requested_at")),
            )
        if status == "sent":
            delayed = self._command_delay(
                command.get("sent_at") or command.get("requested_at"),
                command.get("expires_at"),
            )
            if delayed:
                return _command(
                    "sent",
                    "Esperando confirmación más de lo habitual",
                    delayed,
                    _utc_datetime(command.get("sent_at") or command.get("requested_at")),
                    tone="warning",
                )
            return _command(
                "sent",
                "Enviada; esperando confirmación",
                "El envío de la orden no confirma que el equipo la haya aceptado o ejecutado.",
                _utc_datetime(command.get("sent_at") or command.get("requested_at")),
            )
        if status == "accepted":
            return _command(
                "accepted",
                "Aceptada; ejecución pendiente",
                "El controlador aceptó la orden, pero todavía no confirmó su ejecución.",
                _utc_datetime(command.get("accepted_at")),
            )
        if status in {"acknowledged", "completed"}:
            observed_at = _utc_datetime(
                command.get("acknowledged_at") or command.get("completed_at")
            )
            if observed_at is None:
                return _command(
                    "unknown",
                    "Confirmación incompleta",
                    "Falta la fecha que permita verificar el resultado.",
                )
            return _command(
                "completed",
                "Ejecución confirmada",
                "El controlador confirmó la ejecución de la orden.",
                observed_at,
            )
        if status == "failed":
            return _command(
                "failed",
                "La ejecución falló",
                "No se pudo ejecutar la orden. Revisa las notificaciones del sistema.",
                _utc_datetime(command.get("failed_at")),
            )
        if status == "expired":
            return _command(
                "expired",
                "La solicitud expiró",
                "La vigencia terminó sin confirmación de ejecución.",
                _utc_datetime(command.get("expires_at")),
            )
        return _command(
            "unknown",
            "Estado desconocido",
            "No se reconoce el estado de esta orden.",
        )

    def _command_delay(self, observed_at, expires_at):
        observed = _utc_datetime(observed_at)
        now = _utc_datetime(self._now_utc())
        if observed is None or now is None:
            return None
        expiry = _utc_datetime(expires_at)
        if expiry is not None and now > expiry:
            return (
                "La orden superó su tiempo de espera. "
                "Todavía no se sabe si se ejecutó."
            )
        if now - observed > self.stale_after:
            return (
                "No llegó una confirmación dentro del tiempo esperado. "
                "La orden sigue pendiente de verificar."
            )
        return None

    @staticmethod
    def reported(actuator):
        if not isinstance(actuator, Mapping) or actuator.get("reported_state") is None:
            return StatusPresentation(
                "unknown",
                "Estado del equipo sin confirmar",
                "El equipo todavía no ha confirmado si está encendido o apagado.",
                "muted",
            )
        value = actuator.get("reported_state")
        if type(value) is bool:
            value = int(value)
        if value not in (0, 1):
            return StatusPresentation(
                "unknown",
                "Estado reportado inválido",
                "La evidencia no contiene un estado binario válido.",
                "warning",
            )
        label = "Equipo encendido" if value == 1 else "Equipo apagado"
        return StatusPresentation(
            "reported",
            label,
            "Último estado confirmado por el equipo; puede ser anterior a la orden más reciente.",
            "info",
            _utc_datetime(actuator.get("reported_at")),
        )


def _utc_datetime(value):
    if value is None:
        return None
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError:
            return None
    if not isinstance(value, datetime):
        return None
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)


def _health(key, label, detail, observed_at=None, age_seconds=None):
    if key not in _HEALTH_KEYS:
        raise ValueError("Estado health UX no soportado.")
    tones = {
        "unknown": "muted",
        "online": "success",
        "offline": "danger",
        "stale": "warning",
    }
    return StatusPresentation(
        key, label, detail, tones[key], observed_at, age_seconds
    )


def _command(key, label, detail, observed_at=None, *, tone=None):
    if key not in _COMMAND_KEYS:
        raise ValueError("Estado command UX no soportado.")
    tones = {
        "unknown": "muted",
        "requested": "info",
        "sent": "info",
        "accepted": "warning",
        "completed": "success",
        "failed": "danger",
        "expired": "warning",
    }
    return StatusPresentation(key, label, detail, tone or tones[key], observed_at)


def _age_text(seconds):
    if seconds < 60:
        return "menos de un minuto"
    minutes = seconds // 60
    if minutes < 60:
        return f"{minutes} min"
    hours = minutes // 60
    remaining = minutes % 60
    return f"{hours} h {remaining} min" if remaining else f"{hours} h"
