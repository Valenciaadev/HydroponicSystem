from PyQt5.QtWidgets import (
    QAction,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QFont, QIcon

from controllers.auth_controller import login_user
from controllers.auth_controller import show_message
from config.security import PASSWORD_MIN_LENGTH, hash_password
from models.repositories.user_repository import UserRepository
from views.title_bar import TitleBar
from views.ui_components import configure_modal_window, exec_message_box
from views.identity_errors import (
    password_failure_message,
    report_identity_failure,
)


USER_REPOSITORY = UserRepository()

class AdminLoginView(QWidget):
    def __init__(self, parent_app=None):
        super().__init__()
        self.parent_app = parent_app
        layout = QVBoxLayout()
        form_layout = QFormLayout()

        # Título
        title_label = QLabel("Inicia sesión")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setFont(QFont("Candara", 20))
        title_label.setStyleSheet("color: white; padding-bottom: 20px; font: bold;")
        layout.addWidget(title_label)

        # Campos de entrada
        self.email_input = QLineEdit()
        self.email_input.setPlaceholderText("Ingresa tu correo electrónico")
        self.email_input.setFont(QFont("Candara", 10))
        self.email_input.setStyleSheet("font: bold; padding: 10px; border: 2px solid #60D4B8; border-radius: 5px; color: white;")
        self.email_input.returnPressed.connect(self.login_action)
        
        icon_action = QAction(QIcon("assets/icons/email-white.svg"), "", self)
        self.email_input.addAction(icon_action, QLineEdit.LeadingPosition)
        form_layout.addRow("", self.email_input)
        
        self.password_input = QLineEdit()
        self.password_input.setPlaceholderText("Contraseña")
        self.password_input.setFont(QFont("Candara", 10))
        self.password_input.setEchoMode(QLineEdit.Password)
        self.password_input.setStyleSheet("font: bold; padding: 10px; border: 2px solid #60D4B8; border-radius: 5px; color: white;")
        self.password_input.returnPressed.connect(self.login_action)
        
        password_icon_action = QAction(QIcon("assets/icons/password-white.svg"), "", self)
        self.password_input.addAction(password_icon_action, QLineEdit.LeadingPosition)
        form_layout.addRow("", self.password_input)
        
        self.forgot_password_label = QLabel("¿Olvidaste tu contraseña?")
        self.forgot_password_label.setStyleSheet("font-size: 18px; color: #fff;")
        self.forgot_password_label.setAlignment(Qt.AlignCenter)
        self.forgot_password_label.setContentsMargins(10,10,10,10)
        self.forgot_password_label.mousePressEvent = lambda _: self.show_password_recovery_dialog()
        form_layout.addRow(self.forgot_password_label)

        layout.addLayout(form_layout)

        button_layout = QHBoxLayout()
        
        # Botones
        login_button = QPushButton("Iniciar sesión")
        login_button.setProperty("variant", "outline")
        login_button.setIcon(QIcon("assets/icons/enter-white.svg"))
        login_button.setIconSize(QSize(24, 24))
        login_button.setStyleSheet("""
            QPushButton {
                background-color: blue;
                color: white;
                border-radius: 5px;
                padding: 8px;
                font-size: 14px;
                font: bold;
            }
            QPushButton:hover {
                background-color: #005A9E;
            }
            QPushButton:pressed {
                background-color: #004080;
            }
        """)
        login_button.clicked.connect(self.login_action)
        button_layout.addWidget(login_button)
        
        
        back_button = QPushButton("Volver")
        back_button.setProperty("variant", "outline")
        back_button.setIcon(QIcon("assets/icons/cancel-white.svg"))
        back_button.setIconSize(QSize(24, 24))
        back_button.setStyleSheet("""
            QPushButton {
                background-color: gray;
                color: white;
                border-radius: 5px;
                padding: 8px;
                font-size: 14px;
                font: bold;
            }
            QPushButton:hover {
                background-color: #444;
            }
        """)
        
        back_button.clicked.connect(self.back_to_selection)
        button_layout.addWidget(back_button)
        
        
        layout.addLayout(button_layout)
        self.setLayout(layout)

    def create_gradient_input(self, placeholder_text=""):
        """Crea un input con el marco degradado como los actuadores"""
        outer_frame = QFrame()
        outer_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #60D4B8, stop:1 #1E2233);
                border-radius: 20px;
                padding: 2px;
            }
        """)
        outer_frame.setFixedHeight(45)

        inner_frame = QFrame()
        inner_frame.setStyleSheet("""
            QFrame {
                background-color: #2c3e50;
                border-radius: 18px;
            }
        """)

        layout = QHBoxLayout(inner_frame)
        layout.setContentsMargins(10, 0, 10, 0)

        input_field = QLineEdit()
        #input_field.setText(placeholder_text)
        input_field.setPlaceholderText(placeholder_text)
        input_field.setStyleSheet("""
            QLineEdit {
                background: transparent;
                border: none;
                color: white;
                font-size: 14px;
                padding: 5px;
            }
            QLineEdit::placeholder {
                color: #f1f1f1;  /* Color del texto */
                font-style: italic;  /* Cursiva */
            }
        """)
        layout.addWidget(input_field)

        outer_layout = QVBoxLayout(outer_frame)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.addWidget(inner_frame)

        # Guardamos referencia al input
        outer_frame.input_field = input_field

        return outer_frame

    def show_password_recovery_dialog(self):
        # Primer modal - Ingresar correo
        self.email_dialog = QDialog(self)
        configure_modal_window(self.email_dialog)
        self.email_dialog.setWindowTitle("Recuperar contraseña")
        self.email_dialog.setFixedSize(420, 250)

        layout = QVBoxLayout(self.email_dialog)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(TitleBar(self.email_dialog))

        body = QVBoxLayout()
        body.setContentsMargins(18, 14, 18, 18)
        body.setSpacing(15)

        title_label = QLabel("Ingresa tu correo electrónico registrado:")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("font-size: 16px; padding-bottom: 18px; font-weight: bold;")
        body.addWidget(title_label)

        self.recovery_email_input = self.create_gradient_input("Correo Electronico")
        body.addWidget(self.recovery_email_input)

        next_button = QPushButton("Siguiente")
        next_button.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                padding: 10px;
                font-size: 14px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        
        next_button.clicked.connect(self.verify_email)
        body.addWidget(next_button)

        layout.addLayout(body)
        self.email_dialog.exec_()

    def verify_email(self):
        email = (
            self.recovery_email_input
            .input_field
            .text()
            .strip()
        )

        if not email:
            exec_message_box(
                self,
                "Error",
                "Ingresa un correo electrónico.",
                icon=QMessageBox.Warning,
            )
            return

        try:
            user = (
                USER_REPOSITORY
                .get_by_email(
                    email,
                    active_only=True,
                    role_key="administrator",
                )
            )

            if user is None:
                exec_message_box(
                    self,
                    "Error",
                    (
                        "El correo no corresponde "
                        "a un administrador activo."
                    ),
                    icon=QMessageBox.Warning,
                )
                return

            self.user_id = user["id"]

            self.email_dialog.close()

            self.show_new_password_dialog()

        except Exception as error:
            report_identity_failure(error, "recovery_lookup")
            exec_message_box(
                self,
                "Error",
                (
                    "No fue posible verificar "
                    "el correo. Intenta de nuevo más tarde."
                ),
                icon=QMessageBox.Critical,
            )

    def show_new_password_dialog(self):
        # Segundo modal - Nueva contraseña
        self.password_dialog = QDialog(self)
        configure_modal_window(self.password_dialog)
        self.password_dialog.setWindowTitle("Nueva contraseña")
        self.password_dialog.setFixedSize(420, 310)

        layout = QVBoxLayout(self.password_dialog)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        layout.addWidget(TitleBar(self.password_dialog))

        body = QVBoxLayout()
        body.setContentsMargins(18, 14, 18, 18)
        body.setSpacing(12)

        title_label = QLabel("Ingresa tu nueva contraseña:")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setStyleSheet("font-size: 16px; padding-bottom: 18px; font-weight: bold;")
        body.addWidget(title_label)

        self.new_password_input = self.create_gradient_input("Nueva Contraseña")
        self.new_password_input.input_field.setEchoMode(QLineEdit.Password)
        body.addWidget(self.new_password_input)

        self.confirm_password_input = self.create_gradient_input("Confirmar Contraseña")
        self.confirm_password_input.input_field.setEchoMode(QLineEdit.Password)
        body.addWidget(self.confirm_password_input)

        change_button = QPushButton("Cambiar contraseña")
        change_button.setStyleSheet("""
            QPushButton {
                background-color: #4CAF50;
                color: white;
                border: none;
                padding: 10px;
                font-size: 14px;
                border-radius: 5px;
            }
            QPushButton:hover {
                background-color: #45a049;
            }
        """)
        
        change_button.clicked.connect(self.update_password)
        body.addWidget(change_button)

        layout.addLayout(body)
        self.password_dialog.exec_()
        
    def update_password(self):
        new_password = (
            self.new_password_input
            .input_field
            .text()
            .strip()
        )

        confirmed_password = (
            self.confirm_password_input
            .input_field
            .text()
            .strip()
        )

        if (
            not new_password
            or not confirmed_password
        ):
            exec_message_box(
                self,
                "Error",
                "Ambos campos son obligatorios.",
                icon=QMessageBox.Warning,
            )
            return

        if (
            len(new_password)
            < PASSWORD_MIN_LENGTH
        ):
            exec_message_box(
                self,
                "Error",
                (
                    "La contraseña debe tener "
                    f"al menos {PASSWORD_MIN_LENGTH} "
                    "caracteres."
                ),
                icon=QMessageBox.Warning,
            )
            return

        if (
            new_password
            != confirmed_password
        ):
            exec_message_box(
                self,
                "Error",
                "Las contraseñas no coinciden.",
                icon=QMessageBox.Warning,
            )
            return

        try:
            hashed_password = (
                hash_password(
                    new_password
                )
            )

            USER_REPOSITORY.update_password(
                self.user_id,
                hashed_password,
            )

            exec_message_box(
                self,
                "Éxito",
                "Contraseña cambiada correctamente.",
                icon=QMessageBox.Information,
            )

            self.password_dialog.close()

        except Exception as error:
            report_identity_failure(error, "password_update")
            exec_message_box(
                self,
                "Error",
                password_failure_message(error),
                icon=(
                    QMessageBox.Warning if isinstance(error, ValueError)
                    else QMessageBox.Critical
                ),
            )

    def login_action(self):
        email = self.email_input.text()
        password = self.password_input.text()

        try:
            user_data = login_user(email, password, parent=self)
        except Exception as error:
            report_identity_failure(error, "administrator_login")
            show_message(
                "Error de acceso", "No fue posible iniciar sesión.", "error", self,
            )
            return
        
        if user_data:
            if user_data["role"] == "administrador":
                try:
                    self.parent_app.set_authenticated_user(
                        user_data
                    )

                except Exception as error:
                    report_identity_failure(error, "administrator_session")
                    show_message(
                        "Error de sesión",
                        (
                            "No fue posible establecer "
                            "la sesión del usuario."
                        ),
                        "error",
                        self,
                    )
                    return

                show_message(
                    "Inicio de sesión exitoso",
                    f"¡Bienvenid@, {user_data['name']}!",
                    "success",
                    self,
                )

                self.parent_app.show_admin_panel()
            else:
                show_message("Acceso denegado", "Este usuario no tiene acceso a esta sección.", "warning", self)
        else:
            show_message("Inicio de sesión fallido", "Correo o contraseña incorrectos.", "warning", self)
        
    def back_to_selection(self):
        if self.parent_app:
            self.parent_app.switch_to_user_selection()
