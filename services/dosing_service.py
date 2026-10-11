import logging
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP

from config.logging_config import get_logger, log_event
from models.repositories.actuator_repository import ActuatorRepository
from models.repositories.nutrient_repository import NutrientRepository
from services.dispatch_error import DispatchError


LOGGER = get_logger(__name__)


PUMP_INDEX_BY_ACTUATOR_KEY = {
    "flora_micro_pump": 1,
    "flora_grow_pump": 2,
    "flora_bloom_pump": 3,
}


# Referencias TEMPORALES de calibración del hardware actual.
#
# Importante:
# Estos valores indican cuántos ml corresponden a los tiempos
# base recuperados del flujo transicional y ahora inyectables en el servicio.
#
# NO representan una receta agronómica y NO deben utilizarse
# para decidir cuánto nutriente necesita un cultivo.
CALIBRATION_REFERENCE_ML_BY_ACTUATOR_KEY = {
    "flora_micro_pump": Decimal("8.3"),
    "flora_grow_pump": Decimal("8.3"),
    "flora_bloom_pump": Decimal("4.1"),
}

CALIBRATION_BASE_DURATION_MS_BY_ACTUATOR_KEY = {
    "flora_micro_pump": 3452,
    "flora_grow_pump": 3452,
    "flora_bloom_pump": 1708,
}


_AMOUNT_QUANTUM = Decimal("0.001")


class DosingService:
    """
    Application service for nutrient dosing requests.

    Responsibilities:
      - resolve nutrient <-> dosing actuator identity;
      - validate requested amount;
      - convert ml to the temporary physical duration contract;
      - persist actuator_commands.run_for;
      - hand the request to the current Edge gateway;
      - mark the command sent/failed according to local acceptance.

    This service DOES NOT create nutrient_applications.

    nutrient_applications represents confirmed real applications
    and must only be written when the future Edge/hardware layer
    provides sufficient physical confirmation.
    """

    def __init__(
        self,
        nutrient_repository=None,
        actuator_repository=None,
        calibration_duration_ms=None,
    ):
        self.nutrient_repository = (
            nutrient_repository
            or NutrientRepository()
        )

        self.actuator_repository = (
            actuator_repository
            or ActuatorRepository()
        )
        calibration_source = (
            CALIBRATION_BASE_DURATION_MS_BY_ACTUATOR_KEY
            if calibration_duration_ms is None
            else calibration_duration_ms
        )
        self.calibration_duration_ms = dict(calibration_source)

    @staticmethod
    def _normalize_amount_ml(
        amount_ml,
    ):
        try:
            amount = Decimal(
                str(amount_ml)
            )

        except (
            InvalidOperation,
            TypeError,
            ValueError,
        ) as error:
            raise ValueError(
                "La dosis debe ser "
                "un número válido."
            ) from error

        if not amount.is_finite():
            raise ValueError(
                "La dosis debe ser "
                "un número finito."
            )

        amount = amount.quantize(
            _AMOUNT_QUANTUM,
            rounding=ROUND_HALF_UP,
        )

        if amount <= 0:
            raise ValueError(
                "La dosis debe ser "
                "mayor a 0 ml."
            )

        return amount

    def get_nutrient_for_actuator(
        self,
        actuator_key,
    ):
        return (
            self.nutrient_repository
            .get_by_actuator_key(
                actuator_key
            )
        )

    @staticmethod
    def _pump_index(
        actuator_key,
    ):
        return (
            PUMP_INDEX_BY_ACTUATOR_KEY
            .get(
                str(
                    actuator_key or ""
                ).strip(),
                0,
            )
        )

    def calculate_duration_ms(
        self,
        actuator_key,
        amount_ml,
    ):
        """
        Convert requested ml to the duration expected by the
        current temporary dosing implementation.

        Calibration remains a hardware concern. Domain 6 merely
        adapts the existing calibration contract until Edge is
        redesigned.
        """
        amount_ml = (
            self._normalize_amount_ml(
                amount_ml
            )
        )

        actuator_key = str(
            actuator_key or ""
        ).strip()

        pump = self._pump_index(
            actuator_key
        )

        if pump == 0:
            raise ValueError(
                "El actuador no corresponde "
                "a una bomba dosificadora."
            )

        reference_ml = (
            CALIBRATION_REFERENCE_ML_BY_ACTUATOR_KEY
            .get(
                actuator_key
            )
        )

        if (
            reference_ml is None
            or reference_ml <= 0
        ):
            raise RuntimeError(
                "No existe una referencia "
                "de calibración para "
                f"{actuator_key}."
            )

        raw_duration_ms = self.calibration_duration_ms.get(
            actuator_key
        )

        try:
            base_duration_ms = int(
                raw_duration_ms
            )

        except (
            TypeError,
            ValueError,
        ) as error:
            raise RuntimeError(
                "La calibración física de "
                f"B{pump} no es válida."
            ) from error

        if base_duration_ms <= 0:
            raise RuntimeError(
                "La calibración física de "
                f"B{pump} debe ser mayor a 0."
            )

        milliseconds_per_ml = (
            Decimal(
                base_duration_ms
            )
            / reference_ml
        )

        duration_ms = int(
            (
                amount_ml
                * milliseconds_per_ml
            ).quantize(
                Decimal("1"),
                rounding=ROUND_HALF_UP,
            )
        )

        if duration_ms <= 0:
            raise ValueError(
                "La dosis solicitada produce "
                "una duración física inválida."
            )

        return {
            "pump": pump,
            "amount_ml": amount_ml,
            "duration_ms": duration_ms,
            "milliseconds_per_ml": (
                milliseconds_per_ml
            ),
        }

    def _mark_failed_best_effort(
        self,
        command_uuid,
        error_message,
    ):
        try:
            self.actuator_repository.mark_failed(
                command_uuid,
                error_message,
            )

        except Exception as error:
            # No ocultar el error operativo original si el
            # seguimiento DB también falla.
            log_event(
                LOGGER, logging.ERROR, "dosing.failure_persistence.failed",
                component="dosing", command_uuid=command_uuid,
                exception_type=type(error).__name__, outcome="failed",
            )

    def request_manual_dose(
        self,
        actuator_key,
        amount_ml,
        command_gateway,
        *,
        requested_by_user_id=None,
    ):
        """Backward-compatible entry point for immediate manual dosing."""
        return self.request_dose(
            actuator_key,
            amount_ml,
            command_gateway,
            requested_by_user_id=requested_by_user_id,
        )

    def request_dose(
        self,
        actuator_key,
        amount_ml,
        command_gateway,
        *,
        requested_by_user_id=None,
    ):
        """
        Persist and hand off one immediate dosing request.

        Returned acceptance means the current Edge gateway accepted
        the request. It is NOT Arduino ACK and
        does NOT represent a confirmed nutrient application.
        """
        nutrient = (
            self.get_nutrient_for_actuator(
                actuator_key
            )
        )

        if nutrient is None:
            raise ValueError(
                "No existe un nutriente activo "
                "asociado a este actuador."
            )

        if (
            nutrient["actuator_type"]
            != "dosing_pump"
        ):
            raise RuntimeError(
                "El nutriente no está asociado "
                "a una bomba dosificadora."
            )

        if command_gateway is None:
            raise RuntimeError(
                "El gateway Edge "
                "no está disponible."
            )

        availability = getattr(
            command_gateway,
            "is_available",
            None,
        )

        if (
            not callable(availability)
            or not availability()
        ):
            raise RuntimeError(
                "El gateway Edge no está listo."
            )

        submitter = getattr(
            command_gateway,
            "submit_command",
            None,
        )

        if not callable(
            submitter
        ):
            raise RuntimeError(
                "El gateway Edge no implementa submit_command."
            )

        calculation = (
            self.calculate_duration_ms(
                actuator_key,
                amount_ml,
            )
        )

        command = (
            self.actuator_repository
            .create_run_for_command(
                actuator_key,
                calculation[
                    "duration_ms"
                ],
                requested_by_user_id=(
                    requested_by_user_id
                ),
            )
        )

        command_uuid = command[
            "command_uuid"
        ]

        try:
            accepted = submitter(command)

        except Exception as error:
            log_event(
                LOGGER, logging.WARNING, "dosing.dispatch.failed",
                component="dosing", command_uuid=command_uuid,
                exception_type=type(error).__name__, outcome="adapter_exception",
            )
            self._mark_failed_best_effort(
                command_uuid,
                (
                    "El gateway Edge "
                    "produjo una excepción al "
                    "aceptar la dosis."
                ),
            )

            raise DispatchError(
                "No fue posible entregar "
                "la dosis al adaptador "
                "de hardware.",
                command=command,
            ) from error

        if accepted is not True:
            self._mark_failed_best_effort(
                command_uuid,
                (
                    "El gateway Edge "
                    "rechazó la solicitud de "
                    "dosificación."
                ),
            )

            raise DispatchError(
                "El dosificador está ocupado o no está disponible.",
                command=command,
            )

        tracking_error = None

        try:
            command = (
                self.actuator_repository
                .mark_sent(
                    command_uuid
                )
            )

        except Exception as error:
            # La dosis ya fue aceptada por el gateway, no confirmada físicamente.
            # No debemos fingir que el handoff no ocurrió.
            tracking_error = "No fue posible actualizar el seguimiento de la dosis."
            log_event(
                LOGGER, logging.ERROR, "dosing.tracking.failed",
                component="dosing", command_uuid=command_uuid,
                exception_type=type(error).__name__, outcome="failed",
            )

        return {
            "accepted": True,
            "command_uuid": (
                command_uuid
            ),
            "command": command,
            "tracking_error": (
                tracking_error
            ),
            "nutrient_id": nutrient[
                "nutrient_id"
            ],
            "nutrient_key": nutrient[
                "nutrient_key"
            ],
            "nutrient_name": nutrient[
                "name"
            ],
            "actuator_key": nutrient[
                "actuator_key"
            ],
            "pump": calculation[
                "pump"
            ],
            "amount_ml": calculation[
                "amount_ml"
            ],
            "duration_ms": calculation[
                "duration_ms"
            ],
        }
