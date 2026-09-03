import re

from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import (
    QDialog,
    QLabel,
    QPushButton,
    QVBoxLayout,
)

from config.security import verify_password
from models.repositories.user_repository import UserRepository
from views.title_bar import TitleBar


USER_REPOSITORY = UserRepository()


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
    """Display the project's standard frameless message dialog."""
    dialog = QDialog(parent)

    dialog.setWindowFlags(
        Qt.FramelessWindowHint
        | Qt.Dialog
    )

    dialog.setFixedSize(
        330,
        220,
    )

    dialog.setStyleSheet("""
        QDialog {
            background-color: #1E1B2E;
            border: 2px solid black;
            border-radius: 10px;
        }
    """)

    main_layout = QVBoxLayout()

    main_layout.setContentsMargins(
        10,
        5,
        10,
        15,
    )

    main_layout.addWidget(
        TitleBar(dialog)
    )

    color_by_type = {
        "error": "#F10D32",
        "warning": "#F10D32",
        "success": "#08D9D6",
        "info": "#F10D32",
    }

    color = color_by_type.get(
        message_type,
        color_by_type["info"],
    )

    content_layout = QVBoxLayout()

    label = QLabel(
        "<div style='text-align: center;'>"
        f"<h2 style='color: white;'>{title}</h2>"
        "<p style='font-size: 14px; color: white; "
        f"font: bold;'>{message}</p>"
        "</div>"
    )

    label.setAlignment(
        Qt.AlignCenter
    )

    content_layout.addWidget(
        label
    )

    accept_button = QPushButton(
        "Aceptar"
    )

    accept_button.setStyleSheet(f"""
        QPushButton {{
            background-color: {color};
            color: white;
            border-radius: 10px;
            padding: 10px;
            font-weight: bold;
            min-width: 120px;
            text-align: center;
        }}
        QPushButton:hover {{
            background-color: #E43F5A;
        }}
    """)

    accept_button.clicked.connect(
        dialog.accept
    )

    content_layout.addWidget(
        accept_button,
        alignment=Qt.AlignCenter,
    )

    main_layout.addLayout(
        content_layout
    )

    dialog.setLayout(
        main_layout
    )

    dialog.exec_()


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

    try:
        user = (
            USER_REPOSITORY
            .get_by_email(
                email,
                active_only=True,
            )
        )

        if user is None:
            return None

        if not verify_password(
            password,
            user["password"],
        ):
            return None

        legacy_role = (
            ROLE_TO_LEGACY_UI.get(
                user["role_key"]
            )
        )

        if legacy_role is None:
            return None

        return {
            "id": user["id"],
            "name": user["name"],
            "role": legacy_role,
            "role_key": user["role_key"],
        }

    except Exception as error:
        print(
            "Error al autenticar usuario "
            f"en DB v2: {error}"
        )

        show_message(
            "Error",
            "No fue posible consultar "
            "la base de datos.",
            "error",
            parent,
        )

        return None
