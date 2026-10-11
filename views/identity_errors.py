"""Bounded diagnostics for Desktop login, recovery and registration.

This is presentation only: it does not authorize recovery, retry mutations or
infer rollback from a failed repository call.
"""
import logging

from config.logging_config import get_logger, log_event
from config.security import PASSWORD_MIN_LENGTH


LOGGER = get_logger(__name__)
PASSWORD_VALIDATION_ERRORS = frozenset({
    "La contraseña es obligatoria.",
    f"La contraseña debe tener al menos {PASSWORD_MIN_LENGTH} caracteres.",
    "El usuario no existe o no cambió.",
})
REGISTRATION_VALIDATION_ERRORS = frozenset({
    "El nombre es obligatorio.",
    "El correo electrónico es obligatorio.",
    "La contraseña es obligatoria.",
    f"La contraseña debe tener al menos {PASSWORD_MIN_LENGTH} caracteres.",
})


def report_identity_failure(error, operation):
    # Never pass exception text, traceback, input fields or identity to logs.
    log_event(
        LOGGER, logging.ERROR, "desktop.identity.operation.failed",
        component="identity", operation=operation,
        exception_type=type(error).__name__, outcome="unconfirmed",
    )


def password_failure_message(error):
    if isinstance(error, ValueError) and str(error) in PASSWORD_VALIDATION_ERRORS:
        return str(error)
    return (
        "No fue posible confirmar el cambio de contraseña. "
        "No se ha reintentado automáticamente."
    )


def registration_failure_message(error):
    if isinstance(error, ValueError) and str(error) in REGISTRATION_VALIDATION_ERRORS:
        return str(error)
    if getattr(error, "errno", None) == 1062:
        return "El correo electrónico ya está registrado. Usa uno diferente."
    return (
        "No fue posible confirmar el registro. Revisa si el usuario ya existe "
        "antes de volver a intentarlo."
    )
