import logging
import re

from PyQt5.QtWidgets import QMessageBox

from config.logging_config import get_logger, log_event
from config.security import verify_password
from models.repositories.user_repository import UserRepository
from services.auth_attempt_limiter import AuthAttemptLimiter
from views.ui_components import exec_message_box


USER_REPOSITORY = UserRepository()
LOGIN_ATTEMPT_LIMITER = AuthAttemptLimiter()
LOGGER = get_logger(__name__)


ROLE_TO_LEGACY_UI = {
    "administrator": "administrador",
    "operator": "trabajador",
}


def check_password(
    password,
    hashed_password,
):
    """
    Compatibility wrapper around the shared password verifier.
    """
    return verify_password(
        password,
        hashed_password,
    )


def show_message(
    title,
    message,
    message_type="info",
    parent=None,
):
    """Display the shared HydroBox alert without native help/icon chrome."""
    icon_by_type = {
        "error": QMessageBox.Critical,
        "warning": QMessageBox.Warning,
        "success": QMessageBox.Information,
        "info": QMessageBox.Information,
    }
    return exec_message_box(
        parent,
        title,
        message,
        icon=icon_by_type.get(message_type, QMessageBox.Information),
    )


def is_valid_email(email):
    """
    Basic e-mail syntax validation without restricting the TLD.
    """
    return bool(
        re.fullmatch(
            r"[^\s@]+@[^\s@]+\.[^\s@]+",
            str(email or "").strip(),
        )
    )


def is_valid_phone(phone):
    """
    HydroBox currently stores 10-digit phone numbers.
    """
    phone = str(
        phone or ""
    )

    return (
        phone.isdigit()
        and len(phone) == 10
    )


def login_user(
    email,
    password,
    parent=None,
):
    """
    Authenticate one active DB v2 user.

    The function preserves the legacy Desktop return contract:
      administrator -> administrador
      operator      -> trabajador
    """
    email = str(
        email or ""
    ).strip()

    if not email or not password:
        show_message(
            "Campos vacíos",
            "Por favor ingresa todos los campos.",
            "warning",
            parent,
        )

        return None

    decision = LOGIN_ATTEMPT_LIMITER.check(email)
    if not decision.allowed:
        show_message(
            "Acceso temporalmente bloqueado",
            "Se alcanzó el límite de intentos. Espera antes de volver a intentar.",
            "warning",
            parent,
        )
        return None

    try:
        user = (
            USER_REPOSITORY
            .get_by_email(
                email,
                active_only=True,
            )
        )

        if user is None:
            LOGIN_ATTEMPT_LIMITER.record_failure(email)
            return None

        if not verify_password(
            password,
            user["password"],
        ):
            LOGIN_ATTEMPT_LIMITER.record_failure(email)
            return None

        legacy_role = (
            ROLE_TO_LEGACY_UI.get(
                user["role_key"]
            )
        )

        if legacy_role is None:
            LOGIN_ATTEMPT_LIMITER.record_failure(email)
            return None

        LOGIN_ATTEMPT_LIMITER.record_success(email)

        return {
            "id": user["id"],
            "name": user["name"],
            "role": legacy_role,
            "role_key": user["role_key"],
        }

    except Exception as error:
        log_event(
            LOGGER,
            logging.ERROR,
            "desktop.auth.lookup.failed",
            component="authentication",
            exception_type=type(error).__name__,
            outcome="failed",
        )

        show_message(
            "Error",
            "No fue posible consultar "
            "la base de datos.",
            "error",
            parent,
        )

        return None
