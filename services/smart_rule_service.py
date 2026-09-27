from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from uuid import UUID

from models.repositories.actuator_repository import ActuatorRepository
from models.repositories.sensor_repository import SensorRepository
from models.repositories.smart_rule_repository import SmartRuleRepository


_DECIMAL_QUANTUM = Decimal("0.0001")
_DECIMAL_LIMIT = Decimal("99999999.9999")
_ALLOWED_ACTUATOR_TYPES = {"water_pump", "light", "fan"}


class SmartRuleService:
    """Validate and manage deterministic threshold rules."""

    def __init__(
        self,
        smart_rule_repository=None,
        sensor_repository=None,
        actuator_repository=None,
    ):
        self.smart_rule_repository = (
            smart_rule_repository or SmartRuleRepository()
        )
        self.sensor_repository = sensor_repository or SensorRepository()
        self.actuator_repository = actuator_repository or ActuatorRepository()

    @staticmethod
    def _name(value):
        value = str(value or "").strip()
        if not 1 <= len(value) <= 100:
            raise ValueError("El nombre es obligatorio y no puede exceder 100 caracteres.")
        return value

    @staticmethod
    def _key(value, field_name):
        value = str(value or "").strip()
        if not value:
            raise ValueError(f"{field_name} es obligatorio.")
        return value

    @staticmethod
    def _optional_uuid(value):
        if value is None:
            return None
        value = str(value).strip()
        try:
            normalized = str(UUID(value))
        except (ValueError, TypeError, AttributeError) as error:
            raise ValueError("rule_uuid no es un UUID valido.") from error
        if value != normalized:
            raise ValueError("rule_uuid debe usar su forma canonica.")
        return value

    @staticmethod
    def _decimal(value, field_name, *, minimum=None):
        try:
            result = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError) as error:
            raise ValueError(f"{field_name} debe ser un decimal valido.") from error
        if not result.is_finite():
            raise ValueError(f"{field_name} debe ser finito.")
        result = result.quantize(_DECIMAL_QUANTUM, rounding=ROUND_HALF_UP)
        if abs(result) > _DECIMAL_LIMIT:
            raise ValueError(f"{field_name} excede DECIMAL(12,4).")
        if minimum is not None and result < minimum:
            raise ValueError(f"{field_name} no puede ser menor que {minimum}.")
        return result

    @staticmethod
    def _integer(value, field_name, minimum, maximum):
        if isinstance(value, bool):
            raise ValueError(f"{field_name} debe ser un entero valido.")
        try:
            numeric = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError) as error:
            raise ValueError(f"{field_name} debe ser un entero valido.") from error
        if not numeric.is_finite() or numeric != numeric.to_integral_value():
            raise ValueError(f"{field_name} debe ser un entero valido.")
        result = int(numeric)
        if not minimum <= result <= maximum:
            raise ValueError(
                f"{field_name} debe estar entre {minimum} y {maximum}."
            )
        return result

    @staticmethod
    def _state(value, field_name):
        if isinstance(value, bool):
            return int(value)
        try:
            numeric = Decimal(str(value))
        except (InvalidOperation, TypeError, ValueError) as error:
            raise ValueError(f"{field_name} debe ser 0 o 1.") from error
        if not numeric.is_finite() or numeric != numeric.to_integral_value():
            raise ValueError(f"{field_name} debe ser 0 o 1.")
        result = int(numeric)
        if result not in (0, 1):
            raise ValueError(f"{field_name} debe ser 0 o 1.")
        return result

    @staticmethod
    def _boolean(value, field_name):
        if isinstance(value, bool):
            return value
        if value in (0, 1):
            return bool(value)
        raise ValueError(f"{field_name} debe ser booleano.")

    @classmethod
    def _optional_user_id(cls, value):
        if value is None:
            return None
        return cls._integer(value, "created_by_user_id", 1, 2**63 - 1)

    def _definition(self, **values):
        sensor_key = self._key(values.get("sensor_key"), "sensor_key")
        sensor = self.sensor_repository.get_sensor_by_key(
            sensor_key,
            active_only=True,
        )
        if sensor is None:
            raise ValueError("El sensor no existe o esta inactivo.")

        actuator_key = self._key(values.get("actuator_key"), "actuator_key")
        actuator = self.actuator_repository.get_by_key(
            actuator_key,
            active_only=True,
        )
        if actuator is None:
            raise ValueError("El actuador no existe o esta inactivo.")
        if actuator["actuator_type"] not in _ALLOWED_ACTUATOR_TYPES:
            raise ValueError(
                "Smart Rules v1 no admite bombas dosificadoras ni este tipo de actuador."
            )

        direction = str(values.get("direction_key") or "").strip()
        if direction not in {"above", "below"}:
            raise ValueError("direction_key debe ser above o below.")

        active_state = self._state(values.get("active_state"), "active_state")
        inactive_state = self._state(
            values.get("inactive_state"),
            "inactive_state",
        )
        if active_state == inactive_state:
            raise ValueError("active_state e inactive_state deben ser distintos.")

        definition = {
            "name": self._name(values.get("name")),
            "sensor_id": sensor["sensor_id"],
            "direction_key": direction,
            "threshold_value": self._decimal(
                values.get("threshold_value"),
                "threshold_value",
            ),
            "hysteresis": self._decimal(
                values.get("hysteresis", 0),
                "hysteresis",
                minimum=Decimal("0"),
            ),
            "debounce_seconds": self._integer(
                values.get("debounce_seconds", 0),
                "debounce_seconds",
                0,
                3600,
            ),
            "cooldown_seconds": self._integer(
                values.get("cooldown_seconds", 0),
                "cooldown_seconds",
                0,
                86400,
            ),
            "freshness_seconds": self._integer(
                values.get("freshness_seconds", 300),
                "freshness_seconds",
                1,
                3600,
            ),
            "priority": self._integer(
                values.get("priority", 50),
                "priority",
                0,
                100,
            ),
            "actuator_id": actuator["actuator_id"],
            "actuator_type": actuator["actuator_type"],
            "active_state": active_state,
            "inactive_state": inactive_state,
            "is_enabled": self._boolean(
                values.get("is_enabled", False),
                "is_enabled",
            ),
        }
        rule_uuid = self._optional_uuid(values.get("rule_uuid"))
        if rule_uuid is not None:
            definition["rule_uuid"] = rule_uuid
        if "created_by_user_id" in values:
            definition["created_by_user_id"] = self._optional_user_id(
                values.get("created_by_user_id")
            )
        return definition

    def create_rule(self, **definition):
        return self.smart_rule_repository.create_rule(
            self._definition(**definition)
        )

    def update_rule(self, rule_uuid, *, expected_version, **definition):
        return self.smart_rule_repository.update_rule(
            rule_uuid,
            self._definition(**definition),
            expected_version=expected_version,
        )

    def set_enabled(self, rule_uuid, enabled, *, expected_version):
        enabled = self._boolean(enabled, "enabled")
        return self.smart_rule_repository.set_enabled(
            rule_uuid,
            enabled,
            expected_version=expected_version,
        )

    def delete(self, rule_uuid, *, expected_version):
        return self.smart_rule_repository.soft_delete(
            rule_uuid,
            expected_version=expected_version,
        )

    def get_rule(self, rule_uuid):
        return self.smart_rule_repository.get_rule(rule_uuid)

    def list_rules(self, *, enabled_only=False):
        return self.smart_rule_repository.list_rules(enabled_only=enabled_only)
