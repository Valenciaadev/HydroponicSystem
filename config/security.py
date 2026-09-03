import hmac
import os
from pathlib import Path

import bcrypt
from dotenv import load_dotenv


PROJECT_ROOT = Path(__file__).resolve().parents[1]

load_dotenv(
    PROJECT_ROOT / ".env",
    override=False,
)


PASSWORD_MIN_LENGTH = 8

ADMIN_ACCESS_CODE_ENV = (
    "HYDROBOX_ADMIN_ACCESS_CODE"
)


def _read_admin_access_code_from_env():
    """
    Read the administrator pre-login access code.

    The value is intentionally never returned to UI code.
    """
    value = os.environ.get(
        ADMIN_ACCESS_CODE_ENV
    )

    if value is None:
        return None

    value = value.strip()

    return value or None


def is_admin_access_code_configured():
    """
    Return whether the administrator access gate has a secret
    configured for the current runtime environment.
    """
    return (
        _read_admin_access_code_from_env()
        is not None
    )


def verify_admin_access_code(
    entered_code,
):
    """
    Validate the administrator pre-login access code without
    exposing the configured secret to the caller.
    """
    configured_code = (
        _read_admin_access_code_from_env()
    )

    if configured_code is None:
        return False

    if entered_code is None:
        return False

    entered_code = str(
        entered_code
    ).strip()

    if not entered_code:
        return False

    return hmac.compare_digest(
        entered_code,
        configured_code,
    )


def hash_password(password):
    """
    Hash a plaintext password using bcrypt.
    """
    if password is None:
        raise ValueError(
            "La contraseña es obligatoria."
        )

    password = str(password)

    if len(password) < PASSWORD_MIN_LENGTH:
        raise ValueError(
            "La contraseña debe tener al menos "
            f"{PASSWORD_MIN_LENGTH} caracteres."
        )

    return bcrypt.hashpw(
        password.encode("utf-8"),
        bcrypt.gensalt(),
    ).decode("utf-8")


def verify_password(
    password,
    hashed_password,
):
    """
    Validate a plaintext password against a bcrypt hash.
    """
    if not password or not hashed_password:
        return False

    try:
        return bcrypt.checkpw(
            str(password).encode("utf-8"),
            str(hashed_password).encode("utf-8"),
        )

    except (
        TypeError,
        ValueError,
    ):
        return False
