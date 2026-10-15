from PyQt5.QtWidgets import (
    QAction,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QFont, QIcon

from controllers.auth_controller import login_user
from controllers.auth_controller import show_message
from views.identity_errors import report_identity_failure

class WorkerLoginView(QWidget):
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

        layout.addLayout(form_layout)
        
        button_layout = QHBoxLayout()

        # Botones
        login_button = QPushButton(" Iniciar sesión")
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
        
        back_button = QPushButton(" Volver")
        back_button.setProperty("variant", "outline")
        back_button.setIcon(QIcon("assets/icons/cancel-white.svg"))
        back_button.setIconSize(QSize(24, 24))
        back_button.setStyleSheet("""
            QPushButton {
                background-color: #555;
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

    def login_action(self):
        email = self.email_input.text()
        password = self.password_input.text()

        try:
            user_data = login_user(email, password, parent=self)
        except Exception as error:
            report_identity_failure(error, "operator_login")
            show_message(
                "Error de acceso", "No fue posible iniciar sesión.", "error", self,
            )
            return
        
        if user_data:
            if user_data["role"] == "trabajador":
                try:
                    self.parent_app.set_authenticated_user(
                        user_data
                    )

                except Exception as error:
                    report_identity_failure(error, "operator_session")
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

                self.parent_app.show_worker_panel()
            else:
                show_message("Acceso denegado", "Este usuario no tiene acceso a esta sección.", "warning", self)
        else:
            show_message("Inicio de sesión fallido", "Correo o contraseña incorrectos.", "warning", self)
            
    def back_to_selection(self):
        if self.parent_app:
            self.parent_app.switch_to_user_selection()
