import logging

from PyQt5.QtWidgets import (
    QComboBox,
    QDialog,
    QFormLayout,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QMessageBox,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpacerItem,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtCore import QSize, QTimer, Qt, pyqtSignal
from PyQt5.QtGui import QFont, QIcon, QPixmap

from config.security import PASSWORD_MIN_LENGTH, hash_password
from config.logging_config import get_logger, log_event
from controllers.auth_controller import (
    is_valid_email,
    show_message,
)
from models.repositories.user_repository import UserRepository
from views.registration_view import RegistrationView
from views.background import BackgroundCall
from controllers.api_account_controller import APIAccountController
from views.api_users import APIUsersViewMixin
from views.user_writes import UserEditSnapshot, UserWriteLifecycle
from views.user_interactions import (
    UserInteractionDialog, UserInteractionLifecycle, user_dialog_write,
    user_interaction_current,
)
from views.display import sharp_pixmap
from views.title_bar import TitleBar
from views.ui_components import exec_message_box
from views.display import (
    available_screen_size,
    responsive_form_columns,
    responsive_form_dialog_size,
)


USER_REPOSITORY = UserRepository()
LOGGER = get_logger(__name__)

SAFE_USER_ERRORS = frozenset({
    "El nombre es obligatorio.", "El correo electrónico es obligatorio.",
    "El usuario no existe.", "El usuario no existe o no cambió.",
    "No se puede desactivar el último administrador activo.",
    f"La contraseña debe tener al menos {PASSWORD_MIN_LENGTH} caracteres.",
})


def _public_user_error(error, fallback):
    # A generic ValueError is not necessarily a safe validation message.
    # Only fixed domain messages and a known conflict receive specific text.
    if isinstance(error, ValueError) and str(error) in SAFE_USER_ERRORS:
        return str(error)
    if getattr(error, "errno", None) == 1062:
        return "El correo electrónico ya está registrado. Usa uno diferente."
    return fallback


def _report_user_error(parent, error, fallback, operation):
    log_event(LOGGER, logging.ERROR, "desktop.users.operation.failed",
              component="user_management", operation=operation,
              exception_type=type(error).__name__, outcome="failed")
    show_message("Error", _public_user_error(error, fallback), "error", parent)


ROLE_TO_LEGACY_UI = {
    "administrator": "administrador",
    "operator": "trabajador",
}


def _to_legacy_user(row):
    """
    Preserve the current UserManagementView dictionary contract
    while the persistence layer uses canonical DB v2 fields.
    """
    first_name = (
        row.get("first_name")
        or row.get("name")
        or ""
    )

    return {
        "id": row["id"],
        "nombre": first_name,
        "apellido_paterno": (
            row.get("paternal_last_name")
            or ""
        ),
        "apellido_materno": (
            row.get("maternal_last_name")
            or ""
        ),
        "email": row.get("email") or "",
        "telefono": row.get("phone") or "",
        "tipo_usuario": (
            ROLE_TO_LEGACY_UI.get(
                row.get("role_key"),
                row.get("role_key") or "",
            )
        ),
        "status_key": (
            row.get("status_key")
            or ""
        ),
    }


class UserManagementView(APIUsersViewMixin, UserWriteLifecycle, UserInteractionLifecycle, QWidget):
    authentication_required = pyqtSignal()
    def __init__(self, parent_app, embed=False, *, defer_load=False, api_controller=None):
        if api_controller is not None and not isinstance(api_controller, APIAccountController):
            raise ValueError('Users API requires the shared account controller.')
        super().__init__(parent_app)
        self._api_controller = api_controller
        self._init_api_users()
        self.parent_app = parent_app
        self.offset = None
        self.selected_user = None
        self._defer_load = defer_load or api_controller is not None
        self._reader = BackgroundCall(self)
        self._reader.finished.connect(self._read_finished)
        self._accept_reads = True
        self._load_again = False
        self._load_status = "idle"
        self._init_user_interactions()
        self._init_user_writes()
        self._auto_refresh_timer = QTimer(self)
        self._auto_refresh_timer.setInterval(15000)
        self._auto_refresh_timer.timeout.connect(self._poll_users)
        self.init_ui()
        if api_controller is not None:
            api_controller.changed.connect(self._api_users_changed)
            api_controller.completed.connect(self._api_users_completed)

    def init_ui(self):
        self.setStyleSheet("""
            QLabel#Title {
                font-size: 28px;
                font-weight: bold;
                color: white;
                margin-left: 15px;
            }
            QPushButton {
                padding: 8px 16px;
                border-radius: 20px;
                background-color: #7FD1B9;
                color: black;
                font-weight: bold;
            }
            QPushButton:hover {
                background-color: #6fc9a9;
            }
        """)

        main_layout = QVBoxLayout(self)

        # --- Frame principal ---
        container_frame = QFrame()
        container_frame.setStyleSheet("background-color: #28243C; border-radius: 15px;")
        container_layout = QVBoxLayout(container_frame)
        container_layout.setContentsMargins(20, 40, 20, 20)


        # Buscar ícono según el nombre
        icon_path = "assets/icons/users-white.svg"

        # Icono PNG al lado izquierdo del nombre
        icon_label = QLabel()
        icon_pixmap = QPixmap(icon_path)

        # Escalar sin recortar
        icon_label.setPixmap(sharp_pixmap(icon_path, 28, self))
        icon_label.setContentsMargins(20, 0, 0, 0)
        icon_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Minimum)
        icon_label.setAlignment(Qt.AlignCenter)

        # --- Título ---
        title_label = QLabel("Gestor de usuarios")
        title_label.setObjectName("Title")

        self.add_user_frame = QFrame()
        self.add_user_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #60D4B8, stop:1 #1E2233);
                border-radius: 32px;
                padding: 2px;
            }
        """)
        self.add_user_button = QPushButton("Agregar usuario")
        self.add_user_button.setCursor(Qt.PointingHandCursor)
        self.add_user_button.setStyleSheet("""
            QPushButton {
                background-color: #1F2232;
                color: white;
                font-weight: bold;
                font-size: 16px;
                border: none;
                padding: 10px 20px;
                border-radius: 30px;
            }
            QPushButton:hover {
                background-color: #2B2E3F;
            }
        """)
        self.add_user_button.clicked.connect(self.open_registration_dialog)

        inner_layout = QVBoxLayout(self.add_user_frame)
        inner_layout.setContentsMargins(0, 0, 0, 0)
        inner_layout.addWidget(self.add_user_button)

        top_layout = QHBoxLayout()
        top_layout.addWidget(icon_label)
        top_layout.addWidget(title_label, alignment=Qt.AlignVCenter)
        top_layout.addStretch()
        self.refresh_button = QPushButton("Actualizar")
        self.refresh_button.setProperty("variant", "outline")
        self.refresh_button.setCursor(Qt.PointingHandCursor)
        self.refresh_button.clicked.connect(self.load_data_async)
        top_layout.addWidget(self.refresh_button)
        top_layout.addWidget(self.add_user_frame)

        # Buscador
        search_frame = QFrame()
        search_frame.setFrameShape(QFrame.StyledPanel)
        search_frame.setObjectName("searchFrame")
        search_frame.setStyleSheet("""
            #searchFrame {
                padding: 15px;
                border-radius: 10px;
                background-color: #1E1B2E;
                border: 1px solid #403A59;
            }
        """)
        search_frame_layout = QHBoxLayout(search_frame)
        search_frame_layout.setContentsMargins(20, 20, 20, 20)
        search_frame_layout.setSpacing(20)

        form_layout = QFormLayout()
        self.input_field = self.create_gradient_input("Ingresa texto")
        label = QLabel("Buscador de usuarios")
        label.setStyleSheet("font-size: 15px; min-width: 150px; background: transparent;")
        form_layout.addRow(label, self.input_field)
        self.input_field.input_field.textChanged.connect(self.filter_users)
        search_frame_layout.addLayout(form_layout, stretch=1)

        # Filtro
        self.role_filter_combo = QComboBox()
        self.role_filter_combo.addItems(["Todos", "Administradores", "Trabajadores"])
        self.role_filter_combo.setStyleSheet("""
            QComboBox {
                background-color: #1E1B2E;
                color: white;
                padding: 8px 34px 8px 12px;
                border: 2px solid #30EACE;
                border-radius: 20px;
                font: bold;
            }
            QComboBox::drop-down {
                border: none;
                width: 30px;
                subcontrol-origin: padding;
                subcontrol-position: top right;
            }
            QComboBox::down-arrow {
                image: url(assets/icons/arrow-down.svg);
                width: 12px;
                height: 12px;
            }
            QComboBox QAbstractItemView {
                background-color: #1E1B2E;
                color: white;
                selection-background-color: #30EACE;
            }
        """)
        self.role_filter_combo.currentIndexChanged.connect(self.filter_users)
        search_frame_layout.addWidget(self.role_filter_combo)

        container_layout.addLayout(top_layout)
        self.load_notice = QLabel()
        self.load_notice.setWordWrap(True)
        self.load_notice.setProperty("uiRole", "muted")
        self.load_notice.hide()
        container_layout.addWidget(self.load_notice)
        container_layout.addSpacing(35)
        container_layout.addWidget(search_frame)

        # Scroll
        scroll_area = QScrollArea()
        self.list_scroll = scroll_area
        scroll_area.setWidgetResizable(True)
        scroll_area.setStyleSheet("""
            QScrollArea {
                border: none;
            }
            QScrollBar:vertical {
                width: 12px;
                background: #252535;
            }
            QScrollBar::handle:vertical {
                background: #4a4a5a;
                min-height: 20px;
                border-radius: 6px;
            }
        """)
        scroll_content = QWidget()
        scroll_content.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Maximum)

        self.scroll_layout = QVBoxLayout(scroll_content)
        scroll_content.setContentsMargins(0, 0, 0, 0)
        scroll_area.setContentsMargins(0, 0, 0, 0)
        self.scroll_layout.setContentsMargins(10, 10, 10, 10)
        self.scroll_layout.setSpacing(30)

        scroll_area.setWidget(scroll_content)
        container_layout.addWidget(scroll_area)
        if self._api_controller is not None:
            self._api_users_controls(container_layout)

        main_layout.addWidget(container_frame)
        self.all_users = []
        if self._defer_load:
            self.load_data_async()
        else:
            self.load_data()
        
    def open_registration_dialog(self):
        if self._user_write_pending or self._user_interaction is not None or not self._accept_reads:
            return
        try:
            owner = self._current_user_id()
        except Exception:
            owner = None
        if owner is None:
            # Development opens Home without authenticating a Core account.
            # Recover through real login; never manufacture a user ID or relax
            # the interaction/WRITE guards to make an unauthenticated form work.
            self.load_notice.setText("No hay una sesión autenticada. Inicia sesión como administrador para agregar usuarios.")
            self.load_notice.show()
            self.authentication_required.emit()
            return
        dialog = self._open_user_dialog(
            lambda context: RegistrationDialog(self, interaction=context))
        if dialog is None:
            return
        context = dialog._user_interaction
        if dialog.exec_() == QDialog.Accepted and context.page_current():
            self.refresh_data()

    def create_gradient_input(self, placeholder_text=""):
        """Crea un input con el marco degradado como los actuadores"""
        outer_frame = QFrame()
        outer_frame.setStyleSheet("""
            QFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #60D4B8, stop:1 #1E2233);
                border-radius: 20px;
            }
        """)
        outer_frame.setFixedHeight(46)

        inner_frame = QFrame()
        inner_frame.setStyleSheet("""
            QFrame {
                background-color: #2c3e50;
                border-radius: 18px;
            }
        """)

        layout = QHBoxLayout(inner_frame)
        layout.setContentsMargins(12, 0, 12, 0)

        input_field = QLineEdit()
        input_field.setPlaceholderText(placeholder_text)
        input_field.setStyleSheet("""
            QLineEdit {
                background: transparent;
                border: none;
                color: white;
                font-size: 14px;
                min-height: 0;
                padding: 0;
            }
            QLineEdit::placeholder {
                color: #f1f1f1;  /* Color del texto */
                font-style: italic;  /* Cursiva */
            }
        """)
        input_field.setFixedHeight(38)
        layout.addWidget(input_field, alignment=Qt.AlignVCenter)

        outer_layout = QVBoxLayout(outer_frame)
        outer_layout.setContentsMargins(2, 2, 2, 2)
        outer_layout.addWidget(inner_frame)

        # Guardamos referencia al input
        outer_frame.input_field = input_field

        return outer_frame

    def _current_user_id(self):
        if self._api_controller is not None:
            return self._api_users_context()  # API generation/UUID, never a Core ID.
        getter = getattr(self.parent_app, "get_authenticated_user_id", None)
        return getter() if callable(getter) else None

    def load_data(self):
        """
        Load active HydroBox DB v2 users and preserve the
        existing UI dictionary contract.
        """
        if getattr(self, '_api_controller', None) is not None:
            return self._api_load_users()
        if getattr(self, "_user_write_pending", False):
            self._load_again = True
            return
        try:
            reader = getattr(self, "_reader", None)
            if reader is not None:
                reader.cancel_delivery()
                self._load_again = False
            rows = (
                USER_REPOSITORY
                .list_users(
                    active_only=True
                )
            )

            self.all_users = [
                _to_legacy_user(row)
                for row in rows
                if row["id"] != self._current_user_id()
            ]
            self._load_status = "ready"
            self._users_owner = self._current_user_id()
            self.load_notice.hide()

            self.clear_user_list()

            if self.all_users:
                for user in self.all_users:
                    self.add_user_to_list(user)

            else:
                self.show_no_results_message()

        except Exception as error:
            _report_user_error(self, error,
                "No se pudieron cargar los usuarios. Comprueba la conexión e intenta de nuevo.", "list")

            self.all_users = []
            self.clear_user_list()

    def _loading_users(self):
        self._load_status = "loading"
        self.all_users = []
        self.clear_user_list()
        self.load_notice.setText("Cargando usuarios…")
        self.load_notice.show()
        self.refresh_button.setText("Cargando…")
        self.refresh_button.setEnabled(False)

    def _can_poll_users(self):
        return (self._accept_reads and self.isVisible() and not self._user_write_pending
                and self._user_interaction is None)

    def _poll_users(self):
        if self._api_controller is not None:
            if self._can_poll_users():
                self._api_load_users(background=True)
            return
        if self._can_poll_users() and not self._reader.running:
            self.load_data_async(background=True)

    def load_data_async(self, *, background=False):
        if self._api_controller is not None:
            return self._api_load_users(background=background)
        if self._user_write_request is not None:
            self._load_again = True
            if self._accept_reads:
                self._show_user_write_busy()
            return False
        if not self._accept_reads:
            self._load_again = True
            return False
        if self._reader.running:
            self._load_again = True
            self._reader.cancel_delivery()
            self._loading_users()
            return False
        try:
            user_id = self._current_user_id()  # UI snapshot, never call Qt in worker.
            query = USER_REPOSITORY.list_users
            self._load_again = False
            if not background or user_id != self._users_owner:
                self._loading_users()
            def failed(error):
                if not background or self._can_poll_users():
                    self._users_unavailable(error)
            return self._reader.start(
                lambda: query(active_only=True),
                lambda rows: self._apply_user_snapshot(rows, user_id, background=background),
                failed,
            )
        except Exception as error:
            self._users_unavailable(error)
            self._read_finished()
            return False

    def _apply_user_snapshot(self, rows, requested_user_id, *, background=False):
        try:
            if background and not self._can_poll_users():
                return
            if not self._accept_reads or requested_user_id != self._current_user_id():
                self.all_users = []
                self.clear_user_list()
                self._load_status = "idle"
                self.load_notice.setText("La sesión cambió. La lista vigente se consultará automáticamente mientras esta vista esté abierta.")
                self.load_notice.show()
                self._user_write_read_completed()
                return
            users = [_to_legacy_user(row) for row in rows if row["id"] != requested_user_id]
            same_owner = self._users_owner == requested_user_id
            if background and same_owner and self._load_status == "ready" and users == self.all_users:
                return
            notice = (self.load_notice.text()
                      if background and same_owner and self._load_status == "ready"
                      and not self.load_notice.isHidden() else None)
            scroll = self.list_scroll.verticalScrollBar().value()
            self.all_users = users
            self._load_status = "ready"
            self._users_owner = requested_user_id
            self.load_notice.hide()
            if not self.all_users and not self.input_field.input_field.text().strip() and self.role_filter_combo.currentIndex() == 0:
                self.clear_user_list()
                self.show_no_results_message()
            else:
                self.filter_users()  # Apply the current search/role, not old values.
            if background:
                self.list_scroll.widget().layout().activate()
                self.list_scroll.verticalScrollBar().setValue(scroll)
                if notice:
                    self.load_notice.setText(notice)
                    self.load_notice.show()
            self._user_write_read_completed()
        except Exception as error:
            self._users_unavailable(error)

    def _users_unavailable(self, error):
        log_event(LOGGER, logging.ERROR, "desktop.users.read.failed",
                  component="user_management", operation="list",
                  exception_type=type(error).__name__, outcome="failed")
        self.all_users = []
        self._load_status = "error"
        self.clear_user_list()
        self.load_notice.setText("No se pudieron cargar los usuarios. Se reintentará automáticamente mientras esta vista esté abierta.")
        self.load_notice.show()

        self._user_write_read_completed(failed=True)

    def _read_finished(self):
        if self._user_write_request is not None:
            if self._accept_reads:
                self._show_user_write_busy()
            return
        if self._reader.running:
            return
        self.refresh_button.setText("Actualizar")
        self.refresh_button.setEnabled(True)
        if self._load_again and self._accept_reads:
            self._load_again = False
            self.load_data_async()

    def stop_reads(self):
        """Detach even a page never shown; do not abort accepted writes."""
        self._auto_refresh_timer.stop()
        self._accept_reads = False
        if self._api_controller is not None:
            self._hide_api_users()
        self._stop_user_interactions()
        self._load_again = False
        self._reader.cancel_delivery()
        self.all_users = []
        self._load_status = "idle"
        self.clear_user_list()

    def hideEvent(self, event):
        self.stop_reads()
        super().hideEvent(event)

    def showEvent(self, event):
        super().showEvent(event)
        self._accept_reads = True
        if self._load_status == "idle":
            self.load_data_async()
        self._auto_refresh_timer.start()

    def filter_users(self):
        """Filtra usuarios por texto de búsqueda y tipo de usuario"""
        if self._api_controller is not None:
            self._api_users_filter_changed()
            return
        if self._load_status != "ready":
            return
        search_text = self.input_field.input_field.text().strip().lower()
        role_filter_label = self.role_filter_combo.currentText().lower()

        # Mapeo de opciones visibles a valores reales del campo tipo_usuario
        role_filter_map = {
            "todos": None,
            "administradores": "administrador",
            "trabajadores": "trabajador"
        }
        role_filter = role_filter_map.get(role_filter_label)

        self.clear_user_list()
        filtered_users = []

        for user in self.all_users:
            role = user.get('tipo_usuario', '').lower()

            # Filtro por tipo de usuario
            if role_filter and role != role_filter:
                continue

            # Filtro por nombre
            first_name = user.get('nombre', '').lower()
            paternal_last_name = user.get('apellido_paterno', '').lower()
            maternal_last_name = user.get('apellido_materno', '').lower()
            full_name = f"{first_name} {paternal_last_name} {maternal_last_name}".strip()

            if not search_text or (
                search_text in first_name or
                search_text in paternal_last_name or
                search_text in maternal_last_name or
                search_text in full_name
            ):
                filtered_users.append(user)

        if filtered_users:
            for user in filtered_users:
                self.add_user_to_list(user)
        else:
            self.show_no_results_message(search_text or role_filter_label)
        
    def clear_user_list(self):
        """Elimina todos los widgets de la lista de usuarios"""
        while self.scroll_layout.count():
            item = self.scroll_layout.takeAt(0)
            widget = item.widget()
            if widget:
                widget.hide()
                widget.deleteLater()

    def show_all_users(self):
        """Muestra todos los usuarios en la lista"""
        self.clear_user_list()
        for user in self.all_users:
            self.add_user_to_list(user)

    def add_user_to_list(self, user):
        """Crea y agrega un widget de usuario a la lista"""
        # Frame exterior con gradiente
        outer_frame = QFrame()
        outer_frame.setObjectName("userFrame")
        outer_frame.setStyleSheet("""
            #userFrame {
                background: qlineargradient(x1:0, y1:0, x2:1, y2:0,
                    stop:0 #60D4B8, stop:1 #1E2233);
                border-radius: 35px;
                padding: 2px;
            }
        """)
        outer_frame.setFixedHeight(75)  # Misma altura que en ActuatorsAppAdmin

        # Frame interior
        inner_frame = QFrame()
        inner_frame.setStyleSheet("""
            background-color: #1f2232;
            border-radius: 35px;
        """)
        inner_frame.setFixedHeight(70)  # Misma altura que en ActuatorsAppAdmin
        
        # Layout del frame interior
        frame_layout = QHBoxLayout(inner_frame)
        frame_layout.setContentsMargins(20, 10, 20, 10)  # Mismos márgenes que en ActuatorsAppAdmin
        # Buscar ícono según el nombre
        icon_path = "assets/img/user.png"

        # Icono PNG al lado izquierdo del nombre
        icon_label = QLabel()
        icon_pixmap = QPixmap(icon_path)

        # Escalar sin recortar
        icon_label.setPixmap(icon_pixmap.scaledToHeight(38, Qt.SmoothTransformation))
        icon_label.setContentsMargins(0, 0, 0, 0)
        icon_label.setSizePolicy(QSizePolicy.Minimum, QSizePolicy.Minimum)
        icon_label.setAlignment(Qt.AlignCenter)
        icon_label.setStyleSheet("margin-right: 5px;")
        name_label = QLabel(
            f"{user['nombre']} {user['apellido_paterno']} {user['apellido_materno']}"
        )
        name_label.setStyleSheet("font-weight: bold; font-size: 16px; background-color: transparent;")
        frame_layout.addWidget(icon_label),
        frame_layout.addWidget(name_label)

        frame_layout.addStretch()

        # Botones de acción (estilo igual que en ActuatorsAppAdmin)
        btn_layout = QHBoxLayout()
        btn_layout.setSpacing(10)  # Espaciado entre botones

        # Botón Editar (estilo similar al de "Características")
        edit_button = QPushButton("Editar")
        edit_button.setObjectName("editButton")
        edit_button.setStyleSheet("""
            #editButton {
                background-color: #0D2B23;
                color: white;
                font-weight: bold;
                border-radius: 14px;
                padding: 6px 14px;
                border: 1px solid #10B981;
                min-width: 98px;
            }
            #editButton:hover {
                background-color: #218463;
            }
        """)
        edit_button.clicked.connect(lambda: self.open_edit_dialog(user))
        if self._api_controller is not None:
            edit_button.setEnabled(self._api_manage_allowed())

        # Botón Desactivar (estilo similar al de "Apagar")
        if user['tipo_usuario'].lower() == 'trabajador':
            delete_button = QPushButton("Desactivar")
            delete_button.setObjectName("deleteButton")
            delete_button.setStyleSheet("""
                #deleteButton {
                    background-color: #3A1212;
                    color: white;
                    font-weight: bold;
                    border-radius: 14px;
                    padding: 6px 14px;
                    min-width: 98px;
                    border: 1px solid #DC2626;
                }
                #deleteButton:hover {
                    background-color: #8B1E1E;
                }
            """)
            delete_button.clicked.connect(lambda: self.open_delete_dialog(user))
            if self._api_controller is not None:
                delete_button.setEnabled(self._api_manage_allowed())
            btn_layout.addWidget(delete_button)

        btn_layout.addWidget(edit_button)

        frame_layout.addLayout(btn_layout)

        # Layout principal del frame exterior
        outer_layout = QVBoxLayout(outer_frame)
        outer_layout.setContentsMargins(0, 0, 0, 0)
        outer_layout.addWidget(inner_frame)

        # Agregar al layout de scroll
        self.scroll_layout.addWidget(outer_frame)

    def show_no_results_message(self, search_text=None):
        """Muestra un mensaje cuando no hay resultados de búsqueda"""
        frame = QFrame()
        frame.setStyleSheet("""
            background-color: #2c3e50;
            border-radius: 10px;
        """)
        
        layout = QVBoxLayout(frame)
        layout.setContentsMargins(20, 20, 20, 20)
        
        message = (
            "No hay usuarios registrados"
            if search_text is None
            else f"No se encontraron usuarios para: '{search_text}'"
        )
        lbl = QLabel(message)
        lbl.setStyleSheet("""
            color: #FFFFFF;
            font-size: 16px;
            qproperty-alignment: AlignCenter;
        """)
        
        layout.addWidget(lbl)
        self.scroll_layout.addWidget(frame)

    def open_edit_dialog(self, user):
        if self._api_controller is not None and not self._api_target_allowed(user):
            return
        dialog = self._open_user_dialog(
            lambda context: EditDialog(user, self, interaction=context))
        if dialog is None:
            return
        self.edit_dialog = dialog
        if self._api_controller is not None:
            self._api_configure_editor(dialog)
        self.edit_dialog.data_updated.connect(self.refresh_data)
        self.edit_dialog.show()

    def open_delete_dialog(self, user):
        if self._api_controller is not None and not self._api_target_allowed(user):
            return
        dialog = self._open_user_dialog(
            lambda context: DeleteDialog(user, self, interaction=context))
        if dialog is None:
            return
        self.delete_dialog = dialog
        self.delete_dialog.user_deleted.connect(self.refresh_data)
        self.delete_dialog.show()

    def refresh_data(self):
        self.load_data_async()

class RegistrationDialog(UserInteractionDialog):
    def __init__(self, parent=None, *, interaction=None):
        super().__init__(parent, interaction=interaction)
        self.setObjectName("RegistrationDialog")
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        screen_size = available_screen_size(self)
        self.form_columns = responsive_form_columns(7, screen_size)
        dialog_size = responsive_form_dialog_size(
            7,
            self.form_columns,
            screen_size,
            minimum_width=660,
        )
        self.setFixedSize(dialog_size)
        self.setStyleSheet(
            "QDialog#RegistrationDialog { background-color: #1E1B2E; }"
        )

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 0, 0, 12)

        # Barra de título reutilizable
        self.title_bar = TitleBar(self)
        layout.addWidget(self.title_bar)

        # El formulario completo permanece estático y visible; no se comprime
        # ni requiere scroll.
        self.registration_view = RegistrationView(
            self.close_dialog,
            form_columns=self.form_columns,
            interaction=interaction,
        )
        layout.addWidget(self.registration_view)

        self.setLayout(layout)

    def close_dialog(self):
        self.accept()  # Cierra el modal cuando se completa el registro

class DeleteDialog(UserInteractionDialog):
    user_deleted = pyqtSignal()
    
    def __init__(self, user, parent=None, *, interaction=None):
        super().__init__(parent, interaction=interaction)
        self.user = dict(user)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setFixedSize(450, 150)
        self.setStyleSheet("""
            QDialog {
                background-color: #1E1B2E;
                border: none;
                border-radius: 0;
                font: bold;
            }
        """)
        
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(10, 5, 10, 15)
        
        # Barra de título personalizada
        self.title_bar = TitleBar(self)
        main_layout.addWidget(self.title_bar)
        
        content_layout = QVBoxLayout()
        
        label = QLabel(f"¿Deseas desactivar al usuario {self.user['nombre']}?")
        label.setFont(QFont("Candara", 12))
        label.setStyleSheet("color: white; font:bold;")
        label.setAlignment(Qt.AlignCenter)
        content_layout.addWidget(label)
        
        button_layout = QHBoxLayout()
        
        confirm_button = QPushButton(" Aceptar")
        confirm_button.setIcon(QIcon("assets/icons/accept-white.svg"))
        confirm_button.setIconSize(QSize(24, 24))
        confirm_button.setStyleSheet("""
            QPushButton {
                background-color: #F10D32;
                color: white;
                border-radius: 5px;
                padding: 10px;
                font-size: 14px;
                font: bold;
            }
            QPushButton:hover {
                background-color: #D20B2C;
            }
        """)        
        confirm_button.clicked.connect(self.accept_deletion)
        button_layout.addWidget(confirm_button)
        
        cancel_button = QPushButton(" Cancelar")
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
        cancel_button.clicked.connect(self.close)
        button_layout.addWidget(cancel_button)
        
        content_layout.addLayout(button_layout)
        main_layout.addLayout(content_layout)
        
        self.setLayout(main_layout)

    def accept_deletion(self):
        if not user_interaction_current(self):
            return
        existing = getattr(self, "confirmation_dialog", None)
        if existing is not None and existing.isVisible():
            return
        self.confirmation_dialog = DeletionConfirmationDialog(
            self.user, self, interaction=self._user_interaction)
        self.confirmation_dialog.user_deleted.connect(self.close_dialogs)
        self.confirmation_dialog.show()

    def close_dialogs(self):
        if not user_interaction_current(self):
            return
        self.user_deleted.emit()
        self.close()

class DeletionConfirmationDialog(UserInteractionDialog):
    user_deleted = pyqtSignal()

    def __init__(self, user, parent=None, *, interaction=None):
        super().__init__(parent, interaction=interaction)
        self.user = dict(user)
        self.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        self.setFixedSize(450, 150)
        self.setStyleSheet("""
            QDialog {
                background-color: #1E1B2E;
                border: none;
                border-radius: 0;
                font: bold;
            }
        """)
        
        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(10, 5, 10, 15)
        
        # Barra de título personalizada
        self.title_bar = TitleBar(self)
        main_layout.addWidget(self.title_bar)
        
        content_layout = QVBoxLayout()
        
        label = QLabel(f"¿Está seguro de desactivar a {self.user['nombre']}?")
        label.setFont(QFont("Candara", 12))
        label.setStyleSheet("color: white; font:bold;")
        label.setAlignment(Qt.AlignCenter)
        content_layout.addWidget(label)
        
        button_layout = QHBoxLayout()
        
        confirm_button = QPushButton(" Sí, desactivar")
        self.confirm_button = confirm_button
        confirm_button.setIcon(QIcon("assets/icons/accept-white.svg"))
        confirm_button.setIconSize(QSize(24, 24))
        confirm_button.setStyleSheet("""
            QPushButton {
                background-color: #F10D32;
                color: white;
                border-radius: 5px;
                padding: 10px;
                font-size: 14px;
                font: bold;
            }
            QPushButton:hover {
                background-color: #D20B2C;
            }
        """)        
        confirm_button.clicked.connect(self.delete_user)
        button_layout.addWidget(confirm_button)
        
        cancel_button = QPushButton(" Cancelar")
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
        cancel_button.clicked.connect(self.close)
        button_layout.addWidget(cancel_button)
        
        content_layout.addLayout(button_layout)
        main_layout.addLayout(content_layout)
        
        self.setLayout(main_layout)

    @user_dialog_write
    def delete_user(self):
        """
        Deactivate the selected account instead of physically
        deleting its HydroBox identity.
        """
        interaction = getattr(self, "_user_interaction", None)
        page = interaction.page() if interaction is not None else None
        if page is not None and page._api_controller is not None:
            page._api_deactivate_user(self)
            return
        if page is not None and page._defer_load:
            if page._start_user_deactivation(
                    interaction, self.user["id"], USER_REPOSITORY.deactivate_user, _public_user_error):
                self.confirm_button.setEnabled(False)
                self.confirm_button.setText("Desactivando…")
            return
        try:
            USER_REPOSITORY.deactivate_user(
                self.user["id"]
            )

            if not user_interaction_current(self):
                return
            show_message(
                "Éxito",
                "Usuario desactivado correctamente",
                "success",
                self,
            )

            if user_interaction_current(self):
                self.user_deleted.emit()
                if user_interaction_current(self):
                    self.close()

        except Exception as error:
            if user_interaction_current(self):
                _report_user_error(self, error,
                    "No se pudo desactivar el usuario. Comprueba la conexión e intenta de nuevo.", "deactivate")


class EditDialog(UserInteractionDialog):
    data_updated = pyqtSignal()

    def __init__(self, user, parent=None, *, interaction=None):
        super().__init__(parent, interaction=interaction)
        self.user = dict(user)
        self.setWindowFlags(Qt.FramelessWindowHint)
        self.setFixedSize(400, 600)

        layout = QVBoxLayout()
        layout.setContentsMargins(0, 5, 0, 10)

        self.title_bar = TitleBar(self)
        layout.addWidget(self.title_bar)

        title_label = QLabel(f"Editar Usuario: {self.user['nombre']}")
        title_label.setAlignment(Qt.AlignCenter)
        title_label.setFont(QFont("Candara", 14))
        title_label.setStyleSheet("color: white; font-weight: bold;")
        layout.addWidget(title_label)

        form_layout = QFormLayout()
        form_layout.setFieldGrowthPolicy(QFormLayout.AllNonFixedFieldsGrow)
        form_layout.setVerticalSpacing(15)

        # Campos del formulario
        self.first_name_input = self.create_labeled_input("Nombre", self.user['nombre'])
        form_layout.addRow("", self.first_name_input)

        self.paternal_last_name_input = self.create_labeled_input("Apellido Paterno", self.user['apellido_paterno'])
        form_layout.addRow("", self.paternal_last_name_input)

        self.maternal_last_name_input = self.create_labeled_input("Apellido Materno", self.user['apellido_materno'])
        form_layout.addRow("", self.maternal_last_name_input)

        self.email_input = self.create_labeled_input("Correo electrónico", self.user['email'])
        form_layout.addRow("", self.email_input)

        self.password_input = self.create_password_input("Nueva Contraseña", "")
        form_layout.addRow("", self.password_input)

        form_widget = QWidget()
        form_widget.setLayout(form_layout)
        layout.addWidget(form_widget)

        # Botones
        button_layout = QHBoxLayout()
        button_layout.setSpacing(10)

        back_button = QPushButton("Cancelar")
        back_button.setIcon(QIcon("assets/icons/cancel-white.svg"))
        back_button.setStyleSheet("""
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
        back_button.clicked.connect(self.close)
        back_button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        save_button = QPushButton("Guardar")
        self.save_button = save_button
        save_button.setStyleSheet("""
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
        save_button.clicked.connect(self.validate_fields)
        save_button.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        button_layout.addStretch()
        button_layout.addWidget(back_button)
        button_layout.addWidget(save_button)
        button_layout.addStretch()

        layout.addSpacerItem(QSpacerItem(20, 20, QSizePolicy.Minimum, QSizePolicy.Fixed))
        layout.addLayout(button_layout)

        self.setLayout(layout)
        self.setStyleSheet("background-color: #1E1B2E;")

    def create_labeled_input(self, label_text, initial_value=""):
        """Crea un contenedor con label + input editable"""
        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(2)

        # Label descriptivo
        label = QLabel(label_text)
        label.setFont(QFont("Candara", 12))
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

        # Input field editable
        input_field = QLineEdit()
        input_field.setFont(QFont("Candara", 10))
        input_field.setText(initial_value)
        
        input_field.setStyleSheet("""
            QLineEdit {
                font: bold;
                color: white;
                background-color: #1E1B2E;
                padding: 10px;
                border: 2px solid #30EACE;
                border-radius: 20px;
            }
        """)
        input_field.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        container_layout.addWidget(input_field)

        # Guardamos referencia al input
        container.input_field = input_field

        return container

    def create_password_input(self, label_text, initial_value=""):
        """Crea un contenedor con label + input de contraseña con toggle"""
        container = QWidget()
        container_layout = QVBoxLayout(container)
        container_layout.setContentsMargins(0, 0, 0, 0)
        container_layout.setSpacing(2)

        # Label descriptivo
        label = QLabel(label_text)
        label.setFont(QFont("Candara", 12))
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

        # Frame para el input y el botón
        input_frame = QFrame()
        input_frame.setStyleSheet("""
            QFrame {
                background-color: #1E1B2E;
                border: 2px solid #30EACE;
                border-radius: 20px;
            }
        """)
        input_frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)

        # Layout horizontal para el input y el botón
        input_layout = QHBoxLayout(input_frame)
        input_layout.setContentsMargins(10, 0, 10, 0)
        input_layout.setSpacing(5)

        # Input field de contraseña
        input_field = QLineEdit()
        input_field.setFont(QFont("Candara", 10))
        input_field.setText(initial_value)
        input_field.setEchoMode(QLineEdit.Password)
        input_field.setStyleSheet("""
            QLineEdit {
                font: bold;
                color: white;
                background-color: transparent;
                border: none;
                padding: 8px 0;
            }
        """)
        input_field.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        input_layout.addWidget(input_field)

        # Botón para mostrar/ocultar contraseña
        toggle_button = QPushButton()
        toggle_button.setCursor(Qt.PointingHandCursor)
        toggle_button.setStyleSheet("""
            QPushButton {
                background: transparent;
                border: none;
                padding: 0px;
            }
        """)
        
        # Iconos para los estados
        self.show_icon = QIcon("assets/icons/eye-show.svg")
        self.hide_icon = QIcon("assets/icons/eye-hide.svg")
        toggle_button.setIcon(self.hide_icon)
        toggle_button.setIconSize(QSize(20, 20))
        
        # Función para alternar visibilidad
        def toggle_password():
            if input_field.echoMode() == QLineEdit.Password:
                input_field.setEchoMode(QLineEdit.Normal)
                toggle_button.setIcon(self.show_icon)
            else:
                input_field.setEchoMode(QLineEdit.Password)
                toggle_button.setIcon(self.hide_icon)
        
        toggle_button.clicked.connect(toggle_password)
        input_layout.addWidget(toggle_button)

        container_layout.addWidget(input_frame)

        # Guardamos referencia al input
        container.input_field = input_field

        return container

    def validate_fields(self):
        """Valida que todos los campos estén completos y cumplan con los requisitos"""
        interaction = self._user_interaction
        page = interaction.page() if interaction is not None else None
        if page is not None and page._api_controller is not None:
            page._api_validate_edit(self)
            return
        # Obtener valores de los campos
        first_name = self.first_name_input.input_field.text().strip()
        paternal_last_name = self.paternal_last_name_input.input_field.text().strip()
        maternal_last_name = self.maternal_last_name_input.input_field.text().strip()
        email = self.email_input.input_field.text().strip()
        password = self.password_input.input_field.text().strip()
        
        # Validar campos requeridos
        empty_fields = []
        if not first_name:
            empty_fields.append("nombre")
        if not paternal_last_name:
            empty_fields.append("apellido paterno")
        if not maternal_last_name:
            empty_fields.append("apellido materno")
        if not email:
            empty_fields.append("email")

        # La contraseña es opcional al editar. Si se captura una nueva,
        # debe cumplir la misma política que el registro y recuperación.
        if password and len(password) < PASSWORD_MIN_LENGTH:
            show_message(
                "Error",
                f"La contraseña debe tener al menos {PASSWORD_MIN_LENGTH} caracteres.",
                "error",
                self,
            )
            return
        
        # Validar que no haya números en el nombre
        if any(character.isdigit() for character in first_name):
            show_message("Error", "El nombre no puede contener números", "error", self)
            return
        
        # Validar que no haya números en los apellidos
        if any(character.isdigit() for character in paternal_last_name):
            show_message("Error", "El apellido paterno no puede contener números", "error", self)
            return
        
        if any(character.isdigit() for character in maternal_last_name):
            show_message("Error", "El apellido materno no puede contener números", "error", self)
            return
        
        if not first_name.replace(" ", "").isalpha():
            show_message("Error", "El nombre solo puede contener letras y espacios", "error", self)
            return
        
        # Validar formato de correo electrónico (usando la función de auth_controller)
        if not is_valid_email(email):
            show_message("Error", "Por favor ingresa un correo electrónico válido", "error", self)
            return
        
        if empty_fields:
            self.show_incomplete_fields_dialog(empty_fields)
        else:
            self.show_save_confirmation()

    def show_incomplete_fields_dialog(self, empty_fields):
        """Muestra modal indicando qué campos están vacíos con el diseño unificado de error"""
        dialog = QDialog(self)
        dialog.setWindowFlags(Qt.FramelessWindowHint | Qt.Dialog)
        dialog.setFixedSize(330, 220)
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
        
        # Icono y título de error (usando el mismo estilo que auth_controller)
        icon = "🚨"  # Emoji de alerta igual que en auth_controller
        title = "¡Campos incompletos!"
        fields_text = "<br>".join(
            f"• {field_name.capitalize()}" for field_name in empty_fields
        )
        message = f"Completa los siguientes campos:<br>{fields_text}"
        
        # Mensaje completo con formato HTML como en auth_controller
        label = QLabel(f"<div style='text-align: center;'>"
                    f"<h1>{icon}</h1>"
                    f"<h2 style='color: white;'>{title}</h2>"
                    f"<p style='font-size: 14px; color: white; font: bold;'>{message}</p></div>")
        label.setAlignment(Qt.AlignCenter)
        content_layout.addWidget(label)
        
        # Botón de aceptar (estilo idéntico al de auth_controller)
        accept_button = QPushButton("Aceptar")
        accept_button.setStyleSheet("""
            QPushButton {
                background-color: #F10D32;
                color: white;
                border-radius: 10px;
                padding: 10px;
                font-weight: bold;
                min-width: 120px;
                text-align: center;
            }
            QPushButton:hover {
                background-color: #E43F5A;
            }
        """)
        accept_button.clicked.connect(dialog.accept)
        content_layout.addWidget(accept_button, alignment=Qt.AlignCenter)
        
        main_layout.addLayout(content_layout)
        dialog.setLayout(main_layout)
        dialog.exec_()

    def show_save_confirmation(self):
        """Muestra modal de confirmación para guardar cambios con el nuevo diseño"""
        if not user_interaction_current(self):
            return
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
        
        label = QLabel("¿Está seguro que desea guardar los cambios?")
        label.setFont(QFont("Candara", 12))
        label.setStyleSheet("color: white; font:bold;")
        label.setAlignment(Qt.AlignCenter)
        content_layout.addWidget(label)
        
        button_layout = QHBoxLayout()
        
        confirm_button = QPushButton(" Aceptar")
        confirm_button.setIcon(QIcon("assets/icons/accept-white.svg"))
        confirm_button.setIconSize(QSize(24, 24))
        confirm_button.setStyleSheet("""
            QPushButton {
                background-color: #30EACE;
                color: black;
                border-radius: 5px;
                padding: 10px;
                font-size: 14px;
                font: bold;
            }
            QPushButton:hover {
                background-color: #25C9B0;
            }
        """)        
        confirm_button.clicked.connect(dialog.accept)
        button_layout.addWidget(confirm_button)
        
        cancel_button = QPushButton(" Cancelar")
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
        
        if dialog.exec_() == QDialog.Accepted:
            self.save_changes()

    @user_dialog_write
    def save_changes(self):
        """
        Persist user profile/account changes through DB v2.

        Leaving the password field empty preserves the current
        password hash.
        """
        interaction = getattr(self, '_user_interaction', None)
        page = interaction.page() if interaction is not None else None
        if page is not None and page._api_controller is not None:
            page._api_edit_user(self)
            return
        updated_data = {
            "id": self.user["id"],
            "first_name": (
                self.first_name_input
                .input_field
                .text()
                .strip()
            ),
            "paternal_last_name": (
                self.paternal_last_name_input
                .input_field
                .text()
                .strip()
            ),
            "maternal_last_name": (
                self.maternal_last_name_input
                .input_field
                .text()
                .strip()
            ),
            "email": (
                self.email_input
                .input_field
                .text()
                .strip()
            ),
            "password": (
                self.password_input
                .input_field
                .text()
                .strip()
            ),
        }

        interaction = getattr(self, "_user_interaction", None)
        page = interaction.page() if interaction is not None else None
        if page is not None and page._defer_load:
            snapshot = UserEditSnapshot(
                updated_data["id"], updated_data["first_name"],
                updated_data["paternal_last_name"], updated_data["maternal_last_name"],
                updated_data["email"], updated_data["password"],
            )
            if page._start_user_edit(
                interaction, snapshot, USER_REPOSITORY.update_user,
                hash_password, _public_user_error,
            ):
                self.password_input.input_field.clear()
                self.save_button.setEnabled(False)
                self.save_button.setText("Guardando…")
            return

        try:
            password_hash = None

            if updated_data[
                "password"
            ]:
                password_hash = (
                    hash_password(
                        updated_data[
                            "password"
                        ]
                    )
                )

            if not user_interaction_current(self):
                return
            USER_REPOSITORY.update_user(
                updated_data["id"],
                first_name=(
                    updated_data[
                        "first_name"
                    ]
                ),
                paternal_last_name=(
                    updated_data[
                        "paternal_last_name"
                    ]
                ),
                maternal_last_name=(
                    updated_data[
                        "maternal_last_name"
                    ]
                ),
                email=(
                    updated_data[
                        "email"
                    ]
                ),
                password_hash=password_hash,
            )

            if user_interaction_current(self):
                self.data_updated.emit()
                if user_interaction_current(self):
                    self.close()

        except Exception as error:
            if user_interaction_current(self):
                _report_user_error(self, error,
                    "No se pudieron guardar los cambios. Comprueba la conexión e intenta de nuevo.", "update")
