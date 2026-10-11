"""Safe presentation of control failures; never infer physical rollback/ACK."""
import logging

from config.logging_config import get_logger, log_event


LOGGER = get_logger(__name__)
SAFE_DOSING_ERRORS = frozenset({
    "La dosis debe ser un número válido.",
    "La dosis debe ser un número finito.",
    "La dosis debe ser mayor a 0 ml.",
    "El actuador no corresponde a una bomba dosificadora.",
    "La dosis solicitada produce una duración física inválida.",
    "No existe un nutriente activo asociado a este actuador.",
})


def report_control_failure(error, operation):
    log_event(
        LOGGER, logging.ERROR, "desktop.control.operation.failed",
        component="control_presentation", operation=operation,
        exception_type=type(error).__name__, outcome="unconfirmed",
    )


def dosing_failure_message(error):
    if isinstance(error, ValueError) and str(error) in SAFE_DOSING_ERRORS:
        return str(error)
    return (
        "No se pudo confirmar el resultado de la solicitud. "
        "Revisa su estado antes de volver a intentarlo; no se ha reintentado automáticamente."
    )
