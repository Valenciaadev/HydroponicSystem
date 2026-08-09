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
from models.database import get_admin_access_code
from views.title_bar import TitleBar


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
                border: 2px solid black;
                border-radius: 10px;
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
                border: 2px solid black;
                border-radius: 10px;
            }
        """)
        
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(10, 5, 10, 15)

        # Barra de título personalizada
        title_bar = TitleBar(dialog)
        main_layout.addWidget(title_bar)

        content_layout = QVBoxLayout()

        label = QLabel("Ingresa la clave del administrador")
        label.setFont(QFont("Candara", 12))
        label.setStyleSheet("color:white; font:bold;")
        label.setAlignment(Qt.AlignCenter)
        content_layout.addWidget(label)

        access_code_input = QLineEdit()
        access_code_input.setEchoMode(QLineEdit.Password)
        access_code_input.setStyleSheet("background-color: white; color: black; padding: 5px; border-radius: 5px; width:70%")
        content_layout.addWidget(access_code_input)

        submit_button = QPushButton(" Aceptar")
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

        # Asegurarse de que se muestre correctamente
        dialog.show()
        dialog.raise_()
        dialog.activateWindow()
    
    def check_admin_access_code(self, entered_code, dialog):
        """Verify the administrator access code before opening the admin login."""
        try:
            admin_access_code = get_admin_access_code()
            if admin_access_code is None:
                dialog.reject()
                show_message(
                    "Error",
                    "No fue posible obtener la clave del administrador.",
                    "error",
                    self,
                )
                return

            entered_code = entered_code.strip()
            if entered_code and entered_code == str(admin_access_code).strip():
                dialog.accept()
                self.switch_to_admin()
            else:
                dialog.reject()
                show_message("Acceso denegado", "Clave incorrecta. Intenta nuevamente.", "error", self)
        except Exception as error:
            dialog.reject()
            show_message("Error", f"Error al verificar la clave: {error}", "error", self)

    def accept_worker(self, dialog):
        dialog.accept()
        self.switch_to_worker()
