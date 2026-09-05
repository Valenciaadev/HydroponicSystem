import os
from datetime import datetime, timedelta, timezone
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from models.repositories.actuator_repository import ActuatorRepository
from models.repositories.automation_repository import AutomationRepository
from models.repositories.nutrient_repository import NutrientRepository
from services.schedule_calculator import ScheduleCalculator


DEFAULT_TIMEZONE = os.environ.get(
    "HYDROBOX_TIMEZONE",
    "America/Mexico_City",
)
DEFAULT_MISFIRE_SECONDS = 300
DEFAULT_NUTRIENT_MISFIRE_SECONDS = 30
_AMOUNT_QUANTUM = Decimal("0.001")


class AutomationService:
    """Domain validation and lifecycle operations for Automation v1."""

    def __init__(
        self,
        automation_repository=None,
        actuator_repository=None,
        nutrient_repository=None,
        schedule_calculator=None,
    ):
        self.automation_repository = (
            automation_repository or AutomationRepository()
        )
        self.actuator_repository = (
            actuator_repository or ActuatorRepository()
        )
        self.nutrient_repository = (
            nutrient_repository or NutrientRepository()
        )
        self.schedule_calculator = (
            schedule_calculator or ScheduleCalculator()
        )

    @staticmethod
    def _utc_now_naive():
        return datetime.now(timezone.utc).replace(tzinfo=None)

    @staticmethod
    def _name(value):
        value = str(value or "").strip()
        if not value:
            raise ValueError("El nombre es obligatorio.")
        if len(value) > 100:
            raise ValueError("El nombre excede 100 caracteres.")
        return value

    @staticmethod
    def _positive_integer(value, field_name):
        try:
            value = int(value)
        except (TypeError, ValueError) as error:
            raise ValueError(f"{field_name} debe ser un entero válido.") from error
        if value <= 0:
            raise ValueError(f"{field_name} debe ser mayor que cero.")
        return value

    @staticmethod
    def _amount(value):
        try:
            value = Decimal(str(value)).quantize(
                _AMOUNT_QUANTUM,
                rounding=ROUND_HALF_UP,
            )
        except (InvalidOperation, TypeError, ValueError) as error:
            raise ValueError("amount_ml debe ser un número válido.") from error
        if not value.is_finite() or value <= 0:
            raise ValueError("amount_ml debe ser finito y mayor que cero.")
        if value > Decimal("9999999.999"):
            raise ValueError("amount_ml excede DECIMAL(10,3).")
        return value

    @staticmethod
    def _state(value):
        if isinstance(value, bool):
            return int(value)
        try:
            value = int(value)
        except (TypeError, ValueError) as error:
            raise ValueError("target_state debe ser 0 o 1.") from error
        if value not in (0, 1):
            raise ValueError("target_state debe ser 0 o 1.")
        return value

    @staticmethod
    def _find_nutrient(nutrients, nutrient_key):
        nutrient_key = str(nutrient_key or "").strip()
        return next(
            (
                nutrient
                for nutrient in nutrients
                if nutrient["nutrient_key"] == nutrient_key
            ),
            None,
        )

    def _normalize_action(
        self,
        *,
        actuator_key,
        action_key,
        target_state=None,
        duration_seconds=None,
        nutrient_key=None,
        amount_ml=None,
    ):
        action_key = str(action_key or "").strip()
        actuator_key = str(actuator_key or "").strip()

        if action_key == "nutrient_dose":
            if target_state is not None or duration_seconds is not None:
                raise ValueError(
                    "nutrient_dose no admite estado ni duración lógica."
                )
            nutrient = self._find_nutrient(
                self.nutrient_repository.list_nutrients(active_only=True),
                nutrient_key,
            )
            if nutrient is None:
                raise ValueError("El nutriente no existe o está inactivo.")
            if actuator_key and actuator_key != nutrient["actuator_key"]:
                raise ValueError(
                    "El nutriente no corresponde al actuador indicado."
                )
            return {
                "actuator_id": nutrient["dosing_actuator_id"],
                "nutrient_id": nutrient["nutrient_id"],
                "action_key": action_key,
                "target_state": None,
                "duration_seconds": None,
                "amount_ml": self._amount(amount_ml),
            }

        actuator = self.actuator_repository.get_by_key(actuator_key)
        if actuator is None:
            raise ValueError("El actuador no existe o está inactivo.")
        if actuator["actuator_type"] == "dosing_pump":
            raise ValueError(
                "Las bombas dosificadoras requieren nutrient_dose."
            )

        if action_key == "set_state":
            if (
                duration_seconds is not None
                or nutrient_key is not None
                or amount_ml is not None
            ):
                raise ValueError(
                    "set_state solo admite target_state."
                )
            return {
                "actuator_id": actuator["actuator_id"],
                "nutrient_id": None,
                "action_key": action_key,
                "target_state": self._state(target_state),
                "duration_seconds": None,
                "amount_ml": None,
            }
        if action_key == "run_for":
            if (
                target_state is not None
                or nutrient_key is not None
                or amount_ml is not None
            ):
                raise ValueError(
                    "run_for solo admite duration_seconds."
                )
            return {
                "actuator_id": actuator["actuator_id"],
                "nutrient_id": None,
                "action_key": action_key,
                "target_state": None,
                "duration_seconds": self._positive_integer(
                    duration_seconds,
                    "duration_seconds",
                ),
                "amount_ml": None,
            }
        raise ValueError("action_key no soportado.")

    def _normalize_schedule(
        self,
        *,
        schedule_type,
        action_key,
        enabled,
        now,
        once_at_utc=None,
        time_of_day=None,
        timezone_name=None,
        weekdays=None,
        misfire_grace_seconds=None,
    ):
        schedule_type = str(schedule_type or "").strip()
        now = self.schedule_calculator.normalize_utc_naive(now, "now")
        weekdays = sorted({int(day) for day in (weekdays or [])})

        if misfire_grace_seconds is None:
            misfire_grace_seconds = (
                DEFAULT_NUTRIENT_MISFIRE_SECONDS
                if action_key == "nutrient_dose"
                else DEFAULT_MISFIRE_SECONDS
            )
        misfire_grace_seconds = self._positive_integer(
            misfire_grace_seconds,
            "misfire_grace_seconds",
        )
        if misfire_grace_seconds > 3600:
            raise ValueError("misfire_grace_seconds no puede exceder 3600.")

        if schedule_type == "once":
            if weekdays:
                raise ValueError("once no admite weekdays.")
            once_at_utc = self.schedule_calculator.normalize_utc_naive(
                once_at_utc,
                "once_at_utc",
            )
            normalized_time = None
            timezone_name = None
        elif schedule_type in ("daily", "weekdays"):
            if once_at_utc is not None:
                raise ValueError(f"{schedule_type} no admite once_at_utc.")
            normalized_time = self.schedule_calculator.normalize_time_of_day(
                time_of_day
            )
            timezone_name = str(timezone_name or DEFAULT_TIMEZONE).strip()
            self.schedule_calculator.timezone(timezone_name)
            once_at_utc = None
            if schedule_type == "weekdays":
                if not weekdays or any(day < 1 or day > 7 for day in weekdays):
                    raise ValueError(
                        "weekdays requiere al menos un día ISO 1..7."
                    )
            elif weekdays:
                raise ValueError("daily no admite weekdays.")
        else:
            raise ValueError("schedule_type no soportado.")

        next_run_at = None
        if enabled:
            next_run_at = self.schedule_calculator.next_occurrence(
                schedule_type=schedule_type,
                after_utc=now - timedelta(microseconds=1),
                once_at_utc=once_at_utc,
                time_of_day=normalized_time,
                timezone_name=timezone_name,
                weekdays=weekdays,
            )
            if next_run_at is None:
                raise ValueError(
                    "Una automatización once habilitada debe estar en el futuro."
                )

        return {
            "schedule": {
                "schedule_type": schedule_type,
                "once_at_utc": once_at_utc,
                "time_of_day": normalized_time,
                "timezone_name": timezone_name,
                "next_run_at": next_run_at,
                "misfire_grace_seconds": misfire_grace_seconds,
            },
            "weekdays": weekdays,
        }

    def _build_definition(self, *, now=None, **definition):
        now = now or self._utc_now_naive()
        enabled = bool(definition.get("enabled", False))
        action = self._normalize_action(
            actuator_key=definition.get("actuator_key"),
            action_key=definition.get("action_key"),
            target_state=definition.get("target_state"),
            duration_seconds=definition.get("duration_seconds"),
            nutrient_key=definition.get("nutrient_key"),
            amount_ml=definition.get("amount_ml"),
        )
        schedule_result = self._normalize_schedule(
            schedule_type=definition.get("schedule_type"),
            action_key=action["action_key"],
            enabled=enabled,
            now=now,
            once_at_utc=definition.get("once_at_utc"),
            time_of_day=definition.get("time_of_day"),
            timezone_name=definition.get("timezone_name"),
            weekdays=definition.get("weekdays"),
            misfire_grace_seconds=definition.get("misfire_grace_seconds"),
        )
        rule = {
            "name": self._name(definition.get("name")),
            **action,
            "created_by_user_id": definition.get("created_by_user_id"),
            "is_enabled": enabled,
        }
        if definition.get("rule_uuid") is not None:
            rule["rule_uuid"] = definition["rule_uuid"]
        return rule, schedule_result["schedule"], schedule_result["weekdays"]

    def create_automation(self, *, now=None, **definition):
        rule, schedule, weekdays = self._build_definition(
            now=now,
            **definition,
        )
        return self.automation_repository.create_rule(
            rule,
            schedule,
            weekdays,
        )

    def update_automation(self, rule_uuid, *, now=None, **definition):
        rule, schedule, weekdays = self._build_definition(
            now=now,
            **definition,
        )
        return self.automation_repository.update_rule(
            rule_uuid,
            rule,
            schedule,
            weekdays,
        )

    def set_enabled(self, rule_uuid, enabled, *, now=None):
        if not enabled:
            return self.automation_repository.set_enabled(rule_uuid, False)
        rule = self.automation_repository.get_rule(rule_uuid)
        if rule is None:
            raise ValueError("La automatización no existe.")
        now = now or self._utc_now_naive()
        next_run_at = self.schedule_calculator.next_occurrence(
            schedule_type=rule["schedule_type"],
            after_utc=now - timedelta(microseconds=1),
            once_at_utc=rule["once_at_utc"],
            time_of_day=rule["time_of_day"],
            timezone_name=rule["timezone_name"],
            weekdays=rule["weekdays"],
        )
        if next_run_at is None:
            raise ValueError("El calendario once ya venció.")
        return self.automation_repository.set_enabled(
            rule_uuid,
            True,
            next_run_at=next_run_at,
        )

    def next_after(self, rule, *, after_utc):
        return self.schedule_calculator.next_occurrence(
            schedule_type=rule["schedule_type"],
            after_utc=after_utc,
            once_at_utc=rule["once_at_utc"],
            time_of_day=rule["time_of_day"],
            timezone_name=rule["timezone_name"],
            weekdays=rule["weekdays"],
        )

    def duplicate(self, rule_uuid, new_name=None):
        source = self.automation_repository.get_rule(rule_uuid)
        if source is None:
            raise ValueError("La automatización no existe.")
        return self.automation_repository.duplicate_rule(
            rule_uuid,
            self._name(new_name or f"{source['name']} (copia)"),
        )

    def delete(self, rule_uuid):
        return self.automation_repository.soft_delete(rule_uuid)

    def list_automations(self):
        return self.automation_repository.list_rules()

    def list_history(self, *, rule_uuid=None, limit=100):
        return self.automation_repository.list_executions(
            rule_uuid=rule_uuid,
            limit=limit,
        )
