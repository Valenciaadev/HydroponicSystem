from collections.abc import Mapping
from datetime import datetime, timezone
from uuid import RFC_4122, UUID

from models.repositories.actuator_repository import ActuatorRepository


class PhysicalEvidenceService:
    """Project normalized Edge evidence into Core without inventing ACK/state."""

    TERMINAL_STATUSES = frozenset({"completed", "failed", "expired"})
    STATE_BASES = frozenset({"output_applied", "safe_state_applied"})

    def __init__(self, actuator_repository=None):
        self.actuator_repository = actuator_repository or ActuatorRepository()

    def project(self, topic, payload, *, occurred_at):
        if topic == "command_result":
            return self._project_command_result(payload, occurred_at)
        if topic == "reported_state":
            return self._project_reported_state(payload, occurred_at)
        raise ValueError("Tipo de evidencia física no soportado.")

    def _project_command_result(self, payload, occurred_at):
        payload = self._mapping(payload)
        command_uuid = self._uuid(payload.get("command_uuid"))
        status = str(payload.get("status") or "")
        if status not in self.TERMINAL_STATUSES:
            raise ValueError("El resultado físico no es terminal.")
        occurred_at = self._utc_naive(occurred_at)

        if status == "completed":
            if payload.get("stage") != "completed":
                raise ValueError("completed requiere ACK stage=completed.")
            if payload.get("basis") not in self.STATE_BASES:
                raise ValueError("completed requiere una base física válida.")
            return self.actuator_repository.mark_acknowledged(
                command_uuid,
                acknowledged_at=occurred_at,
            )

        message = self._error_message(payload)
        if status == "failed":
            return self.actuator_repository.mark_failed(command_uuid, message)
        return self.actuator_repository.mark_expired(
            command_uuid,
            message,
        )

    def _project_reported_state(self, payload, occurred_at):
        payload = self._mapping(payload)
        actuator_key = str(payload.get("actuator_key") or "").strip()
        if not actuator_key:
            raise ValueError("actuator_key es obligatorio.")
        state = payload.get("state")
        if type(state) is not int or state not in (0, 1):
            raise ValueError("state debe ser 0 o 1.")
        if payload.get("basis") not in self.STATE_BASES:
            raise ValueError("STATE requiere una base física válida.")
        command_uuid = payload.get("command_uuid")
        if command_uuid is not None:
            command_uuid = self._uuid(command_uuid)
        return self.actuator_repository.record_reported_state(
            actuator_key,
            state,
            evidence_at=self._utc_naive(occurred_at),
            command_uuid=command_uuid,
        )

    @staticmethod
    def _mapping(payload):
        if not isinstance(payload, Mapping):
            raise ValueError("payload debe ser un mapping.")
        return payload

    @staticmethod
    def _uuid(value):
        try:
            parsed = UUID(str(value))
        except (ValueError, TypeError, AttributeError) as error:
            raise ValueError("command_uuid no es válido.") from error
        if (
            str(parsed) != value
            or parsed.variant != RFC_4122
            or parsed.version not in {1, 2, 3, 4, 5}
        ):
            raise ValueError("command_uuid no es canónico RFC 4122.")
        return str(parsed)

    @staticmethod
    def _utc_naive(value):
        if not isinstance(value, datetime):
            raise ValueError("occurred_at debe ser datetime.")
        if value.tzinfo is None:
            raise ValueError("occurred_at debe incluir timezone.")
        return value.astimezone(timezone.utc).replace(tzinfo=None)

    @staticmethod
    def _error_message(payload):
        code = str(payload.get("code") or "PHYSICAL_COMMAND_ERROR").strip()
        if not code or len(code) > 100:
            raise ValueError("code de error físico no es válido.")
        return f"Edge/Arduino: {code}"[:500]
