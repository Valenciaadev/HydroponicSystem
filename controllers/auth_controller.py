import re

import bcrypt
import mysql.connector
from PyQt5.QtCore import Qt
from PyQt5.QtWidgets import QDialog, QLabel, QPushButton, QVBoxLayout

from models.database import connect_db
from views.title_bar import TitleBar


def check_password(password, hashed_password):
    """Validate a plaintext password against a bcrypt hash."""
    if not password or not hashed_password:
        return False

    try:
        return bcrypt.checkpw(
            password.encode("utf-8"),
            hashed_password.encode("utf-8"),
        )
    except (TypeError, ValueError):
        return False


def show_message(title, message, message_type="info", parent=None):
    """Display the project's standard frameless message dialog."""
    dialog = QDialog(parent)
    dialog.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
    dialog.setFixedSize(330, 220)
    dialog.setStyleSheet("""
        QDialog {
            background-color: #1E1B2E;
            border: 2px solid black;
            border-radius: 10px;
        }
    """)

    main_layout = QVBoxLayout()
    main_layout.setContentsMargins(10, 5, 10, 15)
    main_layout.addWidget(TitleBar(dialog))

    color_by_type = {
        "error": "#F10D32",
        "warning": "#F10D32",
        "success": "#08D9D6",
        "info": "#F10D32",
    }
    color = color_by_type.get(message_type, color_by_type["info"])

    content_layout = QVBoxLayout()
    label = QLabel(
        "<div style='text-align: center;'>"
        f"<h2 style='color: white;'>{title}</h2>"
        f"<p style='font-size: 14px; color: white; font: bold;'>{message}</p>"
        "</div>"
    )
    label.setAlignment(Qt.AlignCenter)
    content_layout.addWidget(label)

    accept_button = QPushButton("Aceptar")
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
    accept_button.clicked.connect(dialog.accept)
    content_layout.addWidget(accept_button, alignment=Qt.AlignCenter)

    main_layout.addLayout(content_layout)
    dialog.setLayout(main_layout)
    dialog.exec_()


def is_valid_email(email):
    """Basic e-mail syntax validation without restricting the TLD."""
    return bool(re.fullmatch(r"[^\s@]+@[^\s@]+\.[^\s@]+", email.strip()))


def is_valid_phone(phone):
    """HydroBox currently stores 10-digit phone numbers."""
    return phone.isdigit() and len(phone) == 10


def login_user(email, password, parent=None):
    """Authenticate a user and return their display name and role."""
    if not email or not password:
        show_message(
            "Campos vacíos",
            "Por favor ingresa todos los campos.",
            "warning",
            parent,
        )
        return None

    connection = connect_db()
    if connection is None:
        show_message(
            "Error",
            "No se pudo conectar a la base de datos.",
            "error",
            parent,
        )
        return None

    cursor = None
    try:
        cursor = connection.cursor()
        cursor.execute(
            "SELECT nombre, password, tipo_usuario FROM usuarios WHERE email = %s",
            (email,),
        )
        user = cursor.fetchone()

        if user and user[1] and check_password(password, user[1]):
            return {"name": user[0], "role": user[2]}
        return None
    except mysql.connector.Error as error:
        print(f"Error al autenticar usuario: {error}")
        show_message(
            "Error",
            "No fue posible consultar la base de datos.",
            "error",
            parent,
        )
        return None
    finally:
        if cursor is not None:
            cursor.close()
        connection.close()
