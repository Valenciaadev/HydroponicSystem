"""Bounded rule diagnostics; validation text is not trusted by exception type."""
import logging

from config.logging_config import get_logger, log_event
from models.repositories.smart_rule_repository import (
    SmartRuleConflictError,
    SmartRuleNotFoundError,
)


LOGGER = get_logger(__name__)


class RuleInteractionExpired(Exception):
    """A view/session changed before a write was handed to the service."""


DST_ERROR = (
    "La hora seleccionada no existe por el cambio de horario. "
    "Elige una hora posterior."
)
AUTOMATION_ERRORS = frozenset({
    DST_ERROR, "El nombre es obligatorio.", "El nombre excede 100 caracteres.",
    "La automatización no existe.", "El calendario once ya venció.",
    "Una automatización once habilitada debe estar en el futuro.",
    "El nutriente no existe o está inactivo.",
    "El nutriente no corresponde al actuador indicado.",
    "El actuador no existe o está inactivo.",
    "Las bombas dosificadoras requieren nutrient_dose.",
    "amount_ml debe ser un número válido.", "amount_ml debe ser finito y mayor que cero.",
    "amount_ml excede DECIMAL(10,3).", "target_state debe ser 0 o 1.",
    "duration_seconds debe ser un entero válido.", "duration_seconds debe ser mayor que cero.",
    "time_of_day debe usar HH:MM o HH:MM:SS.", "time_of_day no es una hora válida.",
    "weekdays requiere al menos un día ISO 1..7.",
})
SMART_ERRORS = frozenset({
    "El nombre es obligatorio y no puede exceder 100 caracteres.",
    "El sensor no existe o esta inactivo.", "El actuador no existe o esta inactivo.",
    "Smart Rules v1 no admite bombas dosificadoras ni este tipo de actuador.",
    "active_state e inactive_state deben ser distintos.",
})


def report_rule_failure(error, component, operation):
    log_event(
        LOGGER, logging.ERROR, "desktop.rules.operation.failed",
        component=component, operation=operation,
        exception_type=type(error).__name__, outcome="unconfirmed",
    )


def public_rule_error(error, component, operation):
    if isinstance(error, RuleInteractionExpired):
        return "La sesión o la vista cambió. No se envió esta operación. Actualiza la lista y vuelve a abrirla."
    if operation == "history":
        return "No fue posible cargar el historial. Comprueba la conexión y vuelve a intentar."
    if component == "smart_rules":
        if isinstance(error, SmartRuleConflictError):
            return "La regla cambió desde que la abriste. Actualiza la lista antes de volver a intentarlo."
        if isinstance(error, SmartRuleNotFoundError):
            return "La regla ya no está disponible. Actualiza la lista."
    allowed = AUTOMATION_ERRORS if component == "automation" else SMART_ERRORS
    if isinstance(error, ValueError) and str(error) in allowed:
        return str(error)
    return (
        "No se pudo confirmar el resultado de la operación. Actualiza la lista "
        "y revisa la regla antes de volver a intentarlo; no se ha reintentado automáticamente."
    )
