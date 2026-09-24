from collections.abc import Mapping
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import math
import logging
from uuid import RFC_4122, UUID

from config.logging_config import get_logger, log_event

from models.repositories.measurement_repository import (
    MeasurementRepository,
    SENSOR_KEYS,
)


LOGGER = get_logger(__name__)


class EdgeTelemetryIngestionService:
    """Validate one Edge snapshot and persist it idempotently in Core."""

    def __init__(self, measurement_repository=None):
        self.measurement_repository = (
            measurement_repository or MeasurementRepository()
        )

    def ingest(self, payload):
        normalized = _normalize_payload(payload)
        existing = self.measurement_repository.get_snapshot_by_event_uuid(
            normalized["event_uuid"]
        )
        if existing is not None:
            try:
                _assert_same_snapshot(existing, normalized)
            except ValueError:
                log_event(
                    LOGGER,
                    logging.WARNING,
                    "telemetry.ingest.conflict",
                    component="telemetry_ingestion",
                    event_uuid=normalized["event_uuid"],
                    outcome="conflict",
                )
                raise
            log_event(
                LOGGER,
                logging.INFO,
                "telemetry.ingest.duplicate",
                component="telemetry_ingestion",
                event_uuid=normalized["event_uuid"],
                outcome="duplicate",
            )
            return _result("duplicate", existing, normalized)

        saved = self.measurement_repository.save_snapshot(
            **normalized["readings"],
            captured_at=normalized["captured_at"],
            source_key=normalized["source_key"],
            source_record_key=normalized["source_record_key"],
            event_uuid=normalized["event_uuid"],
            allow_empty=True,
        )
        log_event(
            LOGGER,
            logging.INFO,
            "telemetry.ingest.inserted",
            component="telemetry_ingestion",
            event_uuid=normalized["event_uuid"],
            outcome="inserted",
        )
        return _result("inserted", saved, normalized)


def _normalize_payload(payload):
    if not isinstance(payload, Mapping):
        raise ValueError("La telemetría Edge debe ser un mapping.")

    event_uuid = str(payload.get("event_uuid") or "")
    try:
        parsed_uuid = UUID(event_uuid)
    except (ValueError, TypeError, AttributeError) as error:
        raise ValueError("event_uuid Edge no es válido.") from error
    if (
        str(parsed_uuid) != event_uuid
        or parsed_uuid.variant != RFC_4122
        or parsed_uuid.version not in {1, 2, 3, 4, 5}
    ):
        raise ValueError("event_uuid Edge no es canónico RFC 4122.")

    source_key = str(payload.get("source_key") or "").strip()
    if source_key != "edge":
        raise ValueError("source_key de telemetría debe ser 'edge'.")
    source_record_key = str(payload.get("source_record_key") or "").strip()
    if not source_record_key or len(source_record_key) > 100:
        raise ValueError("source_record_key Edge es obligatorio y máximo 100.")

    captured_at = _aware_datetime(payload.get("captured_at"))
    raw_readings = payload.get("readings")
    if not isinstance(raw_readings, Mapping):
        raise ValueError("readings Edge debe ser un mapping.")
    unknown = set(raw_readings) - set(SENSOR_KEYS)
    if unknown:
        raise ValueError(
            "Sensor keys Edge no soportadas: " + ", ".join(sorted(unknown))
        )

    readings = {
        sensor_key: _reading(raw_readings.get(sensor_key), sensor_key)
        for sensor_key in SENSOR_KEYS
    }
    return {
        "event_uuid": event_uuid,
        "source_key": source_key,
        "source_record_key": source_record_key,
        "captured_at": captured_at,
        "readings": readings,
    }


def _aware_datetime(value):
    if isinstance(value, str):
        try:
            value = datetime.fromisoformat(value.replace("Z", "+00:00"))
        except ValueError as error:
            raise ValueError("captured_at Edge no es ISO-8601 válido.") from error
    if (
        not isinstance(value, datetime)
        or value.tzinfo is None
        or value.utcoffset() is None
    ):
        raise ValueError("captured_at Edge debe incluir zona horaria.")
    return value.astimezone(timezone.utc)


def _reading(value, sensor_key):
    if value is None:
        return None
    if isinstance(value, bool):
        raise ValueError(f"{sensor_key} no admite booleanos.")
    try:
        numeric = float(value)
    except (TypeError, ValueError) as error:
        raise ValueError(f"{sensor_key} debe ser numérico o missing.") from error
    if not math.isfinite(numeric):
        raise ValueError(f"{sensor_key} debe ser finito.")
    return value


def _assert_same_snapshot(existing, normalized):
    if (
        existing.get("source_key") != normalized["source_key"]
        or existing.get("source_record_key") != normalized["source_record_key"]
        or existing.get("captured_at")
        != normalized["captured_at"].replace(tzinfo=None)
    ):
        raise ValueError("Conflicto idempotente de identidad Edge.")

    for sensor_key, expected in normalized["readings"].items():
        actual = existing.get(sensor_key)
        if _decimal(actual) != _decimal(expected):
            raise ValueError(
                f"Conflicto idempotente de lectura Edge: {sensor_key}."
            )


def _decimal(value):
    if value is None:
        return None
    try:
        return Decimal(str(value)).quantize(Decimal("0.0001"))
    except (InvalidOperation, ValueError) as error:
        raise ValueError("La lectura persistida no es decimal válida.") from error


def _result(disposition, measurement, normalized):
    view_payload = dict(normalized["readings"])
    view_payload.update(
        {
            "timestamp": normalized["captured_at"].isoformat(),
            "event_uuid": normalized["event_uuid"],
            "source_key": normalized["source_key"],
            "source_record_key": normalized["source_record_key"],
        }
    )
    return {
        "disposition": disposition,
        "measurement": dict(measurement),
        "view_payload": view_payload,
    }
