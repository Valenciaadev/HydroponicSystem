from PyQt5.QtWidgets import (
    QComboBox,
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QSizePolicy,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtCore import Qt
from PyQt5.QtGui import QFont, QIcon

from config.security import PASSWORD_MIN_LENGTH, hash_password
from controllers.auth_controller import (
    is_valid_email,
    is_valid_phone,
    show_message,
)
from models.repositories.user_repository import UserRepository
from views.identity_errors import (
    registration_failure_message,
    report_identity_failure,
)
from views.user_interactions import user_dialog_write, user_interaction_current
from views.user_writes import UserRegistrationSnapshot


USER_REPOSITORY = UserRepository()


ROLE_LABEL_TO_KEY = {
    "administrador": "administrator",
    "trabajador": "operator",
}

ROLE_KEY_TO_LABEL = {
    "administrator": "Administrador",
    "operator": "Trabajador",
}

class RegistrationView(QWidget):
    def __init__(
        self,
        on_cancel,
        fixed_role_key=None,
        form_columns=1,
        *, interaction=None,
    ):
        super().__init__()
        self._user_interaction = interaction

        self.on_cancel = on_cancel
        self.fixed_role_key = fixed_role_key
        self.form_columns = max(1, int(form_columns))

        if (
            self.fixed_role_key is not None
            and self.fixed_role_key
            not in ROLE_KEY_TO_LABEL
        ):
            raise ValueError(
                "fixed_role_key inválido: "
                f"{self.fixed_role_key}"
            )

        layout = QVBoxLayout()
        layout.setContentsMargins(28, 16, 28, 20)
        layout.setSpacing(10)
        # Título
        title_label = QLabel("Regístrate")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setFont(QFont("Candara", 20))
        title_label.setStyleSheet("color: white; padding-bottom: 8px; font: bold;")
        layout.addWidget(title_label)

        self.form_layout = QGridLayout()
        self.form_layout.setContentsMargins(0, 0, 0, 0)
        self.form_layout.setSpacing(10)

        self.first_name_input = self.create_labeled_input("Nombre", "Ej. Juan")

        self.paternal_last_name_input = self.create_labeled_input("Apellido Paterno", "Ej. Pérez")

        self.maternal_last_name_input = self.create_labeled_input("Apellido Materno", "Ej. Gómez")

        # Selector de rol
        self.role_combo = QComboBox()
        self.role_combo.addItem("Selecciona el rol")
        self.role_combo.addItem("Administrador")
        self.role_combo.addItem("Trabajador")
        self.role_combo.setFont(QFont("Candara", 10))
        self.role_combo.setStyleSheet("""
            QComboBox {
                min-height: 0px;
                max-height: 48px;
                background-color: #1E1B2E;
                color: white;
                padding: 10px;
                border: 2px solid #30EACE;
                border-radius: 20px;
                font: bold;
            }
            QComboBox QAbstractItemView {
                background-color: #1E1B2E;
                color: white;
                selection-background-color: #30EACE;
            }
        """)

        def remove_default_role():
            if self.role_combo.itemText(0) == "Selecciona el rol":
                self.role_combo.removeItem(0)

        self.role_combo.view().pressed.connect(remove_default_role)

        # Used by the first-administrator bootstrap.
        # Normal registration keeps the existing selectable role.
        if self.fixed_role_key is not None:
            fixed_role_label = ROLE_KEY_TO_LABEL[
                self.fixed_role_key
            ]

            fixed_index = (
                self.role_combo.findText(
                    fixed_role_label
                )
            )

            if fixed_index < 0:
                raise RuntimeError(
                    "No se encontró el rol fijo "
                    "en el selector."
                )

            self.role_combo.setCurrentIndex(
                fixed_index
            )

            self.role_combo.setEnabled(
                False
            )

        role_container = QWidget()
        role_container.setFixedHeight(76)
        role_layout = QVBoxLayout(role_container)
        role_layout.setContentsMargins(0, 0, 0, 0)
        role_layout.setSpacing(6)

        role_label = QLabel("Rol")
        role_label.setFont(QFont("Candara", 12))
        role_label.setFixedHeight(20)
        role_label.setStyleSheet("""
            QLabel {
                color: white;
                font-size: 15px;
                font-weight: bold;
                margin-left: 12px;
                margin-bottom: 2px;
            }
        """)
        role_layout.addWidget(role_label)
        self.role_combo.setFixedHeight(48)
        role_layout.addWidget(self.role_combo)

        role_container.label = role_label
        self.email_input = self.create_labeled_input("Correo electrónico", "Ej. correo@dominio.com")

        self.phone_input = self.create_labeled_input("Teléfono", "Ej. 1234567890")

        self.password_input = self.create_labeled_input("Contraseña")
        self.password_input.input_field.setEchoMode(QLineEdit.Password)

        fields = (
            self.first_name_input,
            self.paternal_last_name_input,
            self.maternal_last_name_input,
            role_container,
            self.email_input,
            self.phone_input,
            self.password_input,
        )
        for index, widget in enumerate(fields):
            self.form_layout.addWidget(
                widget,
                index // self.form_columns,
                index % self.form_columns,
            )

        layout.addLayout(self.form_layout)
        layout.addSpacing(6)

        button_layout = QHBoxLayout()
        button_layout.setSpacing(10)

        cancel_button = QPushButton("Cancelar")
        cancel_button.setProperty("variant", "outline")
        cancel_button.setIcon(QIcon("assets/icons/cancel-white.svg"))
        cancel_button.setStyleSheet("""
            QPushButton {
                background-color: transparent;
                color: white;
                border: 2px solid #444;
                border-radius: 30px;
                padding: 6px 20px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #444;
            }
        """)
        cancel_button.clicked.connect(self.on_cancel)
        cancel_button.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)

        accept_button = QPushButton("Aceptar")
        accept_button.setProperty("variant", "primary")
        accept_button.setStyleSheet("""
            QPushButton {
                background-color: #30EACE;
                color: black;
                border: 2px solid #30EACE;
                border-radius: 30px;
                padding: 6px 20px;
                font-size: 14px;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #25C9B0;
            }
        """)
        accept_button.clicked.connect(self.register_action)
        self.accept_button = accept_button
        accept_button.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)

        button_layout.addStretch()
        button_layout.addWidget(cancel_button)
        button_layout.addWidget(accept_button)

        layout.addLayout(button_layout)
        self.setLayout(layout)

    def create_labeled_input(self, label_text, placeholder=""):
        container = QWidget()
        container.setFixedHeight(76)
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(6)

        label = QLabel(label_text)
        label.setFont(QFont("Candara", 12))
        label.setFixedHeight(20)
        label.setStyleSheet("""
            QLabel {
                color: white;
                font-size: 15px;
                font-weight: bold;
                margin-left: 12px;
                margin-bottom: 2px;
            }
        """)
        container_layout.addWidget(label)

        input_field = QLineEdit()
        input_field.setFont(QFont("Candara", 10))
        input_field.setPlaceholderText(placeholder)
        input_field.setStyleSheet("""
            QLineEdit {
                min-height: 0px;
                max-height: 48px;
                font: bold;
                color: white;
                background-color: #1E1B2E;
                padding: 10px;
                border: 2px solid #30EACE;
                border-radius: 20px;
            }
        """)
        # The Windows Qt backend needs this height to paint the bottom border
        # after applying the field padding.
        input_field.setFixedHeight(48)
        container_layout.addWidget(input_field)
        container.label = label
        container.input_field = input_field
        return container

    @user_dialog_write
    def register_action(self):
        interaction = self._user_interaction
        page = interaction.page() if interaction is not None else None
        if page is not None and getattr(page, '_api_controller', None) is not None:
            page._api_register_user(self)
            return
        if page is not None and page._defer_load and page._user_write_pending:
            return  # Includes reconciliation; don't revalidate a cleared password.
        first_name = (
            self.first_name_input
            .input_field
            .text()
            .strip()
        )

        paternal_last_name = (
            self.paternal_last_name_input
            .input_field
            .text()
            .strip()
        )

        maternal_last_name = (
            self.maternal_last_name_input
            .input_field
            .text()
            .strip()
        )

        email = (
            self.email_input
            .input_field
            .text()
            .strip()
        )

        phone_number = (
            self.phone_input
            .input_field
            .text()
            .strip()
        )

        password = (
            self.password_input
            .input_field
            .text()
            .strip()
        )

        if self.fixed_role_key is not None:
            role_key = self.fixed_role_key

        else:
            role_label = (
                self.role_combo
                .currentText()
                .strip()
                .lower()
            )

            role_key = (
                ROLE_LABEL_TO_KEY.get(
                    role_label
                )
            )

        if not all(
            (
                first_name,
                paternal_last_name,
                maternal_last_name,
                email,
                phone_number,
                password,
            )
        ):
            show_message(
                "Error",
                "Todos los campos son obligatorios.",
                "error",
                self,
            )
            return

        if role_key is None:
            show_message(
                "Error",
                "Debes seleccionar un rol válido.",
                "error",
                self,
            )
            return

        if not is_valid_email(
            email
        ):
            show_message(
                "Error",
                "Correo electrónico inválido.",
                "error",
                self,
            )
            return

        if any(
            char.isdigit()
            for char in first_name
        ):
            show_message(
                "Error",
                "El nombre no puede contener números.",
                "error",
                self,
            )
            return

        if any(
            char.isdigit()
            for char in paternal_last_name
        ):
            show_message(
                "Error",
                "El apellido no puede contener números.",
                "error",
                self,
            )
            return

        if any(
            char.isdigit()
            for char in maternal_last_name
        ):
            show_message(
                "Error",
                "El apellido no puede contener números.",
                "error",
                self,
            )
            return

        if not is_valid_phone(
            phone_number
        ):
            show_message(
                "Error",
                "El número de teléfono no es válido",
                "error",
                self,
            )
            return

        if (
            len(password)
            < PASSWORD_MIN_LENGTH
        ):
            show_message(
                "Error",
                (
                    "La contraseña debe tener "
                    f"al menos {PASSWORD_MIN_LENGTH} "
                    "caracteres."
                ),
                "error",
                self,
            )
            return

        if page is not None and page._defer_load:
            snapshot = UserRegistrationSnapshot(
                first_name, paternal_last_name, maternal_last_name,
                email, phone_number, password, role_key,
            )
            if page._start_user_registration(
                interaction, snapshot, USER_REPOSITORY.create_user,
                hash_password, registration_failure_message,
            ):
                self.password_input.input_field.clear()
                self.accept_button.setEnabled(False)
                self.accept_button.setText("Registrando…")
            return

        try:
            password_hash = (
                hash_password(
                    password
                )
            )

            if not user_interaction_current(self):
                return
            USER_REPOSITORY.create_user(
                first_name=first_name,
                paternal_last_name=(
                    paternal_last_name
                ),
                maternal_last_name=(
                    maternal_last_name
                ),
                email=email,
                phone=phone_number,
                password_hash=password_hash,
                role_key=role_key,
                status_key="active",
            )

            if not user_interaction_current(self):
                return
            show_message(
                "Éxito",
                "Usuario registrado correctamente.",
                "success",
                self,
            )

            if user_interaction_current(self):
                self.on_cancel()

        except Exception as error:
            report_identity_failure(error, "registration")
            if user_interaction_current(self):
                show_message(
                    "Error",
                    registration_failure_message(error),
                    "error",
                    self,
                )
