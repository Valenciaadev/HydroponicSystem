"""Safe presentation of control failures; never infer physical rollback/ACK."""
import logging
from types import MappingProxyType

from config.logging_config import get_logger, log_event
from services.control_validation import DOSING_ERROR_CODES, control_failure_code


LOGGER = get_logger(__name__)
SAFE_DOSING_ERRORS = frozenset(DOSING_ERROR_CODES)
_DOSING_MESSAGES_BY_CODE = MappingProxyType({code: message for message, code in DOSING_ERROR_CODES.items()})


def report_control_failure(error, operation):
    log_event(
        LOGGER, logging.ERROR, "desktop.control.operation.failed",
        component="control_presentation", operation=operation,
        exception_type=type(error).__name__, outcome="unconfirmed",
    )


def dosing_failure_message(error):
    return control_result_failure_message(control_failure_code(error, "dose"))


def control_result_failure_message(code):
    if type(code) is str and code in _DOSING_MESSAGES_BY_CODE:
        return _DOSING_MESSAGES_BY_CODE[code]
    return (
        "No se pudo confirmar el resultado de la solicitud. "
        "Revisa su estado antes de volver a intentarlo; no se ha reintentado automáticamente."
    )
