import logging

from PyQt5.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QFont, QIcon

from controllers.auth_controller import show_message
from config.logging_config import get_logger, log_event
from config.security import (
    is_admin_access_code_configured,
    verify_admin_access_code,
)
from models.repositories.user_repository import UserRepository
from views.registration_view import RegistrationView
from views.title_bar import TitleBar

USER_REPOSITORY = UserRepository()
LOGGER = get_logger(__name__)


class UserSelectionView(QWidget):
    def __init__(self, switch_to_admin, switch_to_worker):
        super().__init__()
        self.switch_to_admin = switch_to_admin
        self.switch_to_worker = switch_to_worker
        
        layout = QVBoxLayout()

        # Texto de encabezado
        title_label = QLabel("¿Cómo deseas iniciar?")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setFont(QFont("Candara", 20))
        title_label.setStyleSheet("color: white; padding-bottom: 20px; font: bold;")
        layout.addWidget(title_label)

        # Botón Administrador
        admin_button = QPushButton(" Administrador")
        admin_button.setProperty("variant", "outline")
        admin_button.setIcon(QIcon("assets/icons/admin-white.svg"))
        admin_button.setIconSize(QSize(24, 24))
        admin_button.setStyleSheet("""
            QPushButton {
                background-color: blue;
                color: white;
                border-radius: 5px;
                padding: 10px;
                font-size: 14px;
                font: bold;
            }
            QPushButton:hover {
                background-color: #005A9E;
            }
        """)
        admin_button.clicked.connect(self.prompt_admin_access_code)
        layout.addWidget(admin_button)

        # Botón Trabajador
        worker_button = QPushButton(" Trabajador")
        worker_button.setProperty("variant", "outline")
        worker_button.setIcon(QIcon("assets/icons/worker-white.svg"))
        worker_button.setIconSize(QSize(24, 24))
        worker_button.setStyleSheet("""
            QPushButton {
                background-color: gray;
                color: white;
                border-radius: 5px;
                padding: 10px;
                font-size: 14px;
                font: bold;
            }
            QPushButton:hover {
                background-color: #505050;
            }
        """)
        worker_button.clicked.connect(self.confirm_worker_selection)
        layout.addWidget(worker_button)

        self.setLayout(layout)
        
    def confirm_worker_selection(self):
        """Muestra un cuadro de confirmación antes de cambiar de vista."""
        dialog = QDialog(self)
        dialog.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        dialog.setFixedSize(450, 150)
        dialog.setStyleSheet("""
            QDialog {
                background-color: #1E1B2E;
                border: none;
                border-radius: 0;
                font: bold;
            }
        """)
        
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(10, 5, 10, 15)
        
        title_bar = TitleBar(dialog)
        main_layout.addWidget(title_bar)
        
        content_layout = QVBoxLayout()
        
        label = QLabel("¿Está seguro que desea ingresar como Trabajador?")
        label.setFont(QFont("Candara", 12))
        label.setStyleSheet("color: white; font:bold;")
        content_layout.addWidget(label)
        
        button_layout = QHBoxLayout()
        
        confirm_button = QPushButton(" Aceptar")
        confirm_button.setProperty("variant", "outline")
        confirm_button.setIcon(QIcon("assets/icons/accept-white.svg"))
        confirm_button.setIconSize(QSize(24, 24))
        confirm_button.setStyleSheet("""
            QPushButton {
                background-color: blue;
                color: white;
                border-radius: 5px;
                padding: 10px;
                font-size: 14px;
                font: bold;
            }
            QPushButton:hover {
                background-color: #005A9E;
            }
        """)        
        confirm_button.clicked.connect(lambda: self.accept_worker(dialog))
        button_layout.addWidget(confirm_button)
        
        cancel_button = QPushButton(" Regresar")
        cancel_button.setProperty("variant", "outline")
        cancel_button.setIcon(QIcon("assets/icons/back-white.svg"))
        cancel_button.setIconSize(QSize(24, 24))
        cancel_button.setStyleSheet("""
        QPushButton {
            background-color: gray;
            color: white;
            border-radius: 5px;
            padding: 10px;
            font-size: 14px;
            font: bold;
        }
        QPushButton:hover {
            background-color: #505050;
        }
        """)
        
        cancel_button.clicked.connect(dialog.reject)
        button_layout.addWidget(cancel_button)
        
        content_layout.addLayout(button_layout)
        main_layout.addLayout(content_layout)
        
        dialog.setLayout(main_layout)
        dialog.exec_()
        
    def prompt_admin_access_code(self):
        """Muestra un cuadro de diálogo para ingresar la clave de administrador."""
        dialog = QDialog(self if self.isVisible() else None)
        dialog.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        dialog.setFixedSize(320, 160)
        dialog.setStyleSheet("""
            QDialog {
                background-color: #1E1B2E;
                border: none;
                border-radius: 0;
            }
        """)
        
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(10, 5, 10, 15)

        # Barra de título personalizada
        title_bar = TitleBar(dialog)
        main_layout.addWidget(title_bar)

        content_layout = QVBoxLayout()

        label = QLabel("Ingresa la clave del administrador")
        label.setFont(QFont("Candara", 10))
        label.setStyleSheet("color:white; font:semi-bold;")
        label.setAlignment(Qt.AlignCenter)
        content_layout.addWidget(label)

        access_code_input = QLineEdit()
        access_code_input.setEchoMode(QLineEdit.Password)
        access_code_input.setMinimumHeight(40)
        access_code_input.setStyleSheet("")
        content_layout.addWidget(access_code_input)
        content_layout.setSpacing(16)

        submit_button = QPushButton(" Aceptar")
        submit_button.setProperty("variant", "outline")
        submit_button.setIcon(QIcon("assets/icons/accept-white.svg"))
        submit_button.setIconSize(QSize(24, 24))
        access_code_input.returnPressed.connect(submit_button.click)
        submit_button.setStyleSheet("""
            QPushButton {
                background-color: blue;
                color: white;
                border-radius: 5px;
                padding: 10px;
                font-size: 14px;
                font: bold;
            }
            QPushButton:hover {
                background-color: #005A9E;
            }
        """)        
        submit_button.clicked.connect(lambda: self.check_admin_access_code(access_code_input.text(), dialog))
        content_layout.addWidget(submit_button)

        main_layout.addLayout(content_layout)
        dialog.setLayout(main_layout)
        dialog.setMinimumHeight(dialog.sizeHint().height())

        # Asegurarse de que se muestre correctamente
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()
    
    def check_admin_access_code(
        self,
        entered_code,
        dialog,
    ):
        """
        Verify the administrator pre-login access gate.

        If no active administrator exists yet, the same gate
        authorizes creation of the first HydroBox administrator.
        """
        try:
            if not is_admin_access_code_configured():
                dialog.reject()

                show_message(
                    "Configuración requerida",
                    (
                        "La clave de acceso administrativo "
                        "no está configurada. Define "
                        "HYDROBOX_ADMIN_ACCESS_CODE en "
                        "el entorno de HydroBox."
                    ),
                    "error",
                    self,
                )

                return

            if not verify_admin_access_code(
                entered_code
            ):
                dialog.reject()

                show_message(
                    "Acceso denegado",
                    (
                        "Clave incorrecta. "
                        "Intenta nuevamente."
                    ),
                    "error",
                    self,
                )

                return

            dialog.accept()

            if (
                USER_REPOSITORY
                .has_active_administrator()
            ):
                self.switch_to_admin()
                return

            self.open_initial_admin_registration()

        except Exception as error:
            dialog.reject()

            log_event(
                LOGGER,
                logging.ERROR,
                "desktop.admin_access.failed",
                component="authentication",
                exception_type=type(error).__name__,
                outcome="failed",
            )

            show_message(
                "Error",
                "No fue posible verificar la clave de acceso.",
                "error",
                self,
            )

    def open_initial_admin_registration(self):
        """
        Bootstrap the first administrator of a fresh DB v2.

        The administrator access gate must already have been
        validated before this method is called.
        """
        dialog = QDialog(
            self
            if self.isVisible()
            else None
        )

        dialog.setWindowFlags(
            Qt.FramelessWindowHint
            | Qt.Dialog
        )

        dialog.resize(
            500,
            720,
        )

        dialog.setStyleSheet("""
            QDialog {
                background-color: #1E1B2E;
                border: none;
                border-radius: 0;
            }
        """)

        layout = QVBoxLayout()
        layout.setContentsMargins(
            10,
            5,
            10,
            15,
        )

        title_bar = TitleBar(
            dialog
        )

        layout.addWidget(
            title_bar
        )

        def registration_completed():
            dialog.accept()
            self.switch_to_admin()

        registration_view = RegistrationView(
            registration_completed,
            fixed_role_key="administrator",
        )

        layout.addWidget(
            registration_view
        )

        dialog.setLayout(
            layout
        )

        dialog.exec_()

    def accept_worker(self, dialog):
        dialog.accept()
        self.switch_to_worker()
