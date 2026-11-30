from PyQt5.QtWidgets import (
    QDialog,
    QHBoxLayout,
    QLabel,
    QPushButton,
    QScrollArea,
    QSizePolicy,
    QSpacerItem,
    QStackedLayout,
    QVBoxLayout,
    QWidget,
)
from PyQt5.QtCore import QSize, Qt
from PyQt5.QtGui import QFont, QIcon, QPixmap, QScreen

from views.title_bar import TitleBar
from views.summary_view import SummaryView
from views.actuator_view import ActuatorView
from views.sensor_view import SensorView
from views.history_view import HistoryView
from views.user_management_view import UserManagementView
from views.crop_management_view import CropManagementView
from views.automation_view import AutomationView
from views.smart_rule_view import SmartRuleView
from views.alert_view import AlertView
from views.settings_dialog import SettingsDialog
from views.ui_components import configure_modal_window
from views.theme import ui_preferences
from views.background import BackgroundCall
from services.profile_service import ProfileService
from controllers.control_controller import ControlController
from views.control_status import ControlStatusPanel
from views.api_home import HomeAPIPorts
import logging
from config.logging_config import get_logger, log_event


LOGGER = get_logger(__name__)


def _logout_failed(error, operation):
    log_event(LOGGER, logging.WARNING, "desktop.home.logout.failed",
              component="home", operation=operation,
              exception_type=type(error).__name__, outcome="unconfirmed")


class HomeView(QWidget):
    def __init__(self, parent_app, is_admin=False, *, api_ports=None, local_ports=None):
        api_context = None
        if local_ports is not None:
            from views.local_home import LocalHomePorts
            if api_ports is not None or not isinstance(local_ports, LocalHomePorts):
                raise ValueError('Home requires one explicit API or local composition.')
            local_ports.validate()
            is_admin = False
        if api_ports is not None:
            from controllers.history_pdf_controller import HistoryPDFController
            if not isinstance(api_ports, HomeAPIPorts):
                raise ValueError('Home requires an explicit API composition.')
            principal = api_ports.validate()
            if (not isinstance(getattr(parent_app, 'history_pdf_controller', None), HistoryPDFController)
                    or not callable(getattr(parent_app, 'get_authenticated_session_token', None))
                    or not callable(getattr(parent_app, 'request_logout', None))
                    or not callable(getattr(parent_app, 'request_exit', None))
                    or isinstance(getattr(parent_app, 'control_controller', None), ControlController)):
                raise ValueError('API Home requires its application PDF and lifecycle owners, not Core control.')
            is_admin = principal.role_key == 'administrator'
            api_context = api_ports.monitoring.context()
        super().__init__()
        self.parent_app = parent_app
        self._api_ports = api_ports
        self._local_ports = local_ports
        self._local_context = local_ports.controller.session_scope if local_ports is not None else None
        self._api_context = api_context
        self._modal_depth = 0
        self.is_admin = bool(is_admin)
        self._can_view_policies = (
            local_ports is not None
            or (self.is_admin if api_ports is None else 'automation:read' in principal.scopes)
        )
        self._retiring = False
        self.setWindowTitle("Panel Principal")
        parent_screen = parent_app.screen() if parent_app is not None else None
        if isinstance(parent_screen, QScreen):
            self.setGeometry(parent_screen.availableGeometry())
        if local_ports is None:
            self.showFullScreen()

        main_layout = QHBoxLayout()
        main_layout.setContentsMargins(0, 0, 0, 0)
        main_layout.setSpacing(0)

        # Contenedor para logo + sidebar
        left_container = QVBoxLayout()
        left_container.setContentsMargins(8, 8, 8, 8)
        left_container.setSpacing(0)

        # Añade espacio antes del logo
        left_container.addSpacerItem(QSpacerItem(20, 8, QSizePolicy.Minimum, QSizePolicy.Fixed))

        # Logo
        logo_label = QLabel()
        self.logo_label = logo_label
        logo_pixmap = QPixmap("assets/img/logo.png")
        dpr = self.devicePixelRatioF()
        logo_pixmap = logo_pixmap.scaled(round(112*dpr), round(112*dpr), Qt.KeepAspectRatio, Qt.SmoothTransformation)
        logo_pixmap.setDevicePixelRatio(dpr)
        logo_label.setPixmap(logo_pixmap)
        logo_label.setAlignment(Qt.AlignHCenter | Qt.AlignVCenter)
        logo_label.setStyleSheet("padding: 0; margin-bottom: 10px;")
        left_container.addWidget(logo_label)

        # Sidebar
        sidebar_container = QVBoxLayout()
        sidebar_container.setContentsMargins(0, 0, 0, 0)
        sidebar_container.setSpacing(0)

        sidebar = QVBoxLayout()
        sidebar.setContentsMargins(8, 12, 8, 12)
        sidebar.setSpacing(7)

        button_style = """
            QPushButton {
                background-color: #2B2642;
                color: white;
                border: none;
                border-radius: 10px;
                padding: 0 8px;
                font-size: 14px;
                font: bold;
                text-align: left;
            }
            QPushButton:hover {
                background-color: #1E1B2E;
            }
            QPushButton:pressed {
                background-color: #2471a3;
            }
            QPushButton:checked {
                background-color: #546A7B;
                border-left: 5px solid #D4F5F5;
            }
        """

        views_label = QLabel("Vistas")
        views_label.setStyleSheet("color: #7FD1B9; font-weight: bold; padding-left: 4px; font-size: 16px;")
        views_label.setAlignment(Qt.AlignLeft)

        settings_label = QLabel("Configuración")
        settings_label.setStyleSheet("color: #7FD1B9; font-weight: bold; padding-left: 4px; font-size: 16px;")
        settings_label.setAlignment(Qt.AlignLeft)

        self.btn_home = QPushButton(" Inicio")
        self.btn_home.setCheckable(True)
        self.btn_home.setChecked(True)
        self.btn_home.setStyleSheet(button_style)
        self.btn_home.clicked.connect(lambda: self.change_view(0))
        self.btn_home.setIcon(QIcon("assets/icons/home-white.svg"))
        self.btn_home.setIconSize(QSize(24, 24))

        self.btn_actuators = QPushButton(" Actuadores")
        self.btn_actuators.setCheckable(True)
        self.btn_actuators.setStyleSheet(button_style)
        self.btn_actuators.clicked.connect(lambda: self.change_view(1))
        self.btn_actuators.setIcon(QIcon("assets/icons/actuators-white.svg"))
        self.btn_actuators.setIconSize(QSize(24, 24))

        self.btn_sensors = QPushButton(" Sensores")
        self.btn_sensors.setCheckable(True)
        self.btn_sensors.setStyleSheet(button_style)
        self.btn_sensors.clicked.connect(lambda: self.change_view(2))
        self.btn_sensors.setIcon(QIcon("assets/icons/sensors-white.svg"))
        self.btn_sensors.setIconSize(QSize(24, 24))

        self.btn_history = QPushButton(" Historial")
        self.btn_history.setCheckable(True)
        self.btn_history.setStyleSheet(button_style)
        self.btn_history.clicked.connect(lambda: self.change_view(3))
        self.btn_history.setIcon(QIcon("assets/icons/history-white.svg"))
        self.btn_history.setIconSize(QSize(24, 24))

        self.btn_alerts = QPushButton(" Avisos")
        self.btn_alerts.setProperty("variant", "outline")
        self.btn_alerts.clicked.connect(self.open_notifications)
        self.btn_alerts.setToolTip("Notificaciones del sistema")
        self.btn_alerts.setIcon(QIcon("assets/icons/notifications.svg"))
        self.btn_alerts.setIconSize(QSize(20, 20))
        self.btn_settings = QPushButton(" Preferencias")
        self.btn_settings.setIcon(QIcon("assets/icons/settings.svg"))
        self.btn_settings.setIconSize(QSize(20, 20))
        self.btn_settings.setToolTip("Configuración y mi cuenta")
        self.btn_settings.setAccessibleName("Configuración y mi cuenta")
        self.btn_settings.setProperty("variant", "outline")
        self.btn_settings.clicked.connect(self.open_settings)

        if self.is_admin:
            self.btn_users = QPushButton(" Gestionar usuarios")
            self.btn_users.setCheckable(True)
            self.btn_users.setStyleSheet(button_style)
            self.btn_users.clicked.connect(lambda: self.change_view(4))
            self.btn_users.setIcon(QIcon("assets/icons/users-white.svg"))
            self.btn_users.setIconSize(QSize(24, 24))

            self.crop_button = QPushButton(" Hortalizas")
            self.crop_button.setCheckable(True)
            self.crop_button.setStyleSheet(button_style)
            self.crop_button.clicked.connect(lambda: self.change_view(5))
            self.crop_button.setIcon(QIcon("assets/icons/crop.svg"))
            self.crop_button.setIconSize(QSize(24, 24))

        if self._can_view_policies:
            self.btn_automation = QPushButton(" Automatizaciones")
            self.btn_automation.setCheckable(True)
            self.btn_automation.setStyleSheet(button_style)
            self.btn_automation.clicked.connect(lambda: self.change_view(6))
            self.btn_automation.setIcon(QIcon("assets/icons/actuators-white.svg"))
            self.btn_automation.setIconSize(QSize(24, 24))

        if self._can_view_policies:
            self.btn_smart_rules = QPushButton(" Reglas inteligentes")
            self.btn_smart_rules.setCheckable(True)
            self.btn_smart_rules.setStyleSheet(button_style)
            self.btn_smart_rules.clicked.connect(lambda: self.change_view(7))
            self.btn_smart_rules.setIcon(QIcon("assets/icons/sensors-white.svg"))
            self.btn_smart_rules.setIconSize(QSize(24, 24))

        spacer = QSpacerItem(20, 40, QSizePolicy.Minimum, QSizePolicy.Expanding)

        logout_button = QPushButton(" Cerrar sesión")
        logout_button.setStyleSheet(button_style)
        logout_button.setIcon(QIcon("assets/icons/logout-white.svg"))
        logout_button.setIconSize(QSize(24, 24))
        logout_button.clicked.connect(self.log_out)

        sidebar_widget = QWidget()
        self.sidebar_widget = sidebar_widget
        sidebar_widget.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Fixed)
        sidebar_widget.setLayout(sidebar)
        sidebar_widget.setFixedWidth(200)
        sidebar_widget.setStyleSheet("""
            background-color: #2c3e50;
            color: white;
            border-radius: 15px;
        """)

        sidebar.addWidget(views_label)
        sidebar.addWidget(self.btn_home)
        sidebar.addWidget(self.btn_actuators)
        sidebar.addWidget(self.btn_sensors)
        sidebar.addWidget(self.btn_history)
        self.btn_history.setVisible(local_ports is None)
        if self.is_admin:
            sidebar.addWidget(self.btn_users)
        sidebar.addItem(spacer)
        sidebar.addWidget(settings_label)
        if self.is_admin:
            sidebar.addWidget(self.crop_button)
        if self._can_view_policies:
            sidebar.addWidget(self.btn_automation)
            sidebar.addWidget(self.btn_smart_rules)
        sidebar.addWidget(logout_button)

        sidebar_container.addSpacing(12)
        sidebar_container.addWidget(sidebar_widget, 0, Qt.AlignHCenter)

        left_container.insertStretch(0, 1)
        left_container.addLayout(sidebar_container)
        left_container.addStretch(1)
        left_panel = QWidget()
        self.left_panel = left_panel
        left_panel.setLayout(left_container)
        left_panel.setMinimumWidth(212)

        self.sidebar_scroll = QScrollArea()
        self.sidebar_scroll.setObjectName("SidebarScroll")
        self.sidebar_scroll.setWidgetResizable(True)
        self.sidebar_scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        self.sidebar_scroll.setFrameShape(QScrollArea.NoFrame)
        self.sidebar_scroll.setFixedWidth(218)
        self.sidebar_scroll.setWidget(left_panel)
        self.sidebar_scroll.setStyleSheet(
            "QScrollArea#SidebarScroll { background: transparent; border: none; }"
        )
        # Utilities are outside navigation and stay at the bottom left.
        self.left_column = QWidget()
        column_layout = QVBoxLayout(self.left_column)
        # Initial inset is reconciled with the actual page gutter by
        # _apply_sidebar_size; it is not a platform-wide Qt margin constant.
        column_layout.setContentsMargins(10, 0, 0, 8)
        column_layout.setSpacing(8)
        column_layout.addWidget(self.sidebar_scroll, 1)
        self.utility_bar = QWidget()
        utilities = QHBoxLayout(self.utility_bar)
        utilities.setContentsMargins(8, 0, 8, 0)
        utilities.setSpacing(6)
        for button in (self.btn_alerts, self.btn_settings):
            button.setStyleSheet("padding: 0 6px; font-size: 12px;")
            utilities.addWidget(button, 1)
        self.btn_alerts.setVisible(local_ports is None)
        column_layout.addWidget(self.utility_bar)
        main_layout.addWidget(self.left_column)

        # Stacked layout
        self.stacked_layout = QStackedLayout()
        # Each page supplies its own margins; an additional inset here made
        # the sidebar's surrounding horizontal space appear asymmetric.
        self.stacked_layout.setContentsMargins(0, 0, 0, 0)

        self._build_pages(api_ports)

        content_widget = QWidget()
        controller = getattr(parent_app, "control_controller", None)
        if isinstance(controller, ControlController):
            self.control_status_panel = ControlStatusPanel(controller, self)
            content_layout = QVBoxLayout(content_widget)
            content_layout.setContentsMargins(0, 0, 0, 0)
            content_layout.addWidget(self.control_status_panel)
            content_layout.addLayout(self.stacked_layout, 1)
        else:
            content_widget.setLayout(self.stacked_layout)
        main_layout.addWidget(content_widget, 1)

        self.setLayout(main_layout)
        self._apply_sidebar_size()

    def _build_pages(self, api_ports):
        if self._local_ports is not None:
            from views.local_home import create_local_pages
            create_local_pages(self, self._local_ports)
            return
        reads = {'api_source': api_ports.monitoring} if api_ports is not None else {}
        self.summary_widget = SummaryView(
            self.parent_app, embed=True, defer_load=True,
            **reads, **({'camera_playback': api_ports.camera} if api_ports is not None else {}))
        self.actuator_widget = ActuatorView(
            self.parent_app,
            embed=True,
            allow_dose_management=self.is_admin,
            can_control=self.is_admin,
            **reads, **({'api_controller': api_ports.control} if api_ports is not None else {}),
        )
        self.sensor_widget = SensorView(self.parent_app, embed=True, defer_load=True, **reads)
        self.history_widget = HistoryView(self.parent_app, embed=True, defer_load=True, **reads)
        self.alert_widget = AlertView(self.parent_app, embed=True, defer_load=True,
            **({'api_source': api_ports.alerts, 'api_controller': api_ports.alert_writer}
               if api_ports is not None else {}))
        if api_ports is not None:
            # This page is outside the stack. Retain it with Home even if its
            # modal is never opened, rather than leaking it under the root.
            self.alert_widget.setParent(self)
            self.alert_widget.hide()
        if self.is_admin:
            self.user_management_widget = UserManagementView(self.parent_app, embed=True, defer_load=True,
                **({'api_controller': api_ports.accounts} if api_ports is not None else {}))
            self.user_management_widget.authentication_required.connect(
                self.parent_app.request_logout if api_ports is not None else lambda: self.log_out(sign_in=True))
            self.crop_management_widget = CropManagementView(self.parent_app, embed=True, defer_load=True,
                **reads, **({'api_selection_controller': api_ports.crop_selection} if api_ports is not None else {}))
            if api_ports is not None:
                self.crop_management_widget.api_crop_changed.connect(self.summary_widget.on_api_crop_changed)
            else:
                self.crop_management_widget.crop_changed.connect(self.summary_widget.on_crop_changed)
        if self._can_view_policies:
            self.automation_widget = AutomationView(self.parent_app, embed=True, defer_load=True,
                api_source=api_ports.automations if api_ports is not None else None,
                api_controller=api_ports.automation_writer if api_ports is not None and self.is_admin else None)
            self.smart_rule_widget = SmartRuleView(self.parent_app, embed=True, defer_load=True,
                api_source=api_ports.smart_rules if api_ports is not None else None,
                api_controller=api_ports.smart_rule_writer if api_ports is not None and self.is_admin else None)

        # Inicio is a bounded dashboard: its panels share the available height.
        # A scroll wrapper instead follows Matplotlib's preferred canvas size.
        self.stacked_layout.addWidget(self.summary_widget)
        self.stacked_layout.addWidget(self.actuator_widget)
        self.stacked_layout.addWidget(self.sensor_widget)
        self.stacked_layout.addWidget(self._scroll_page(self.history_widget))
        if self.is_admin:
            self.stacked_layout.addWidget(self.user_management_widget)
            self.stacked_layout.addWidget(self.crop_management_widget)
        if self._can_view_policies:
            self.stacked_layout.addWidget(self.automation_widget)
            self.stacked_layout.addWidget(self.smart_rule_widget)
        self.stacked_layout.setCurrentIndex(0)


    def _apply_sidebar_size(self):
        extra = max(0, ui_preferences()["font_percent"] - 100) * 2
        navigation = [self.btn_home, self.btn_actuators, self.btn_sensors, self.btn_history]
        if self.is_admin:
            navigation += [self.btn_users, self.crop_button]
        if self._can_view_policies:
            navigation += [self.btn_automation, self.btn_smart_rules]
        for button in navigation:
            button.ensurePolished()
        for button in (self.btn_alerts, self.btn_settings):
            button.ensurePolished()
        utility_width = self.btn_alerts.sizeHint().width() + self.btn_settings.sizeHint().width() + 22
        width = max(200 + extra, max(button.sizeHint().width() for button in navigation) + 20,
                    utility_width - 16)
        self.sidebar_widget.setFixedWidth(width)
        self.left_panel.setMinimumWidth(width + 16)
        self.sidebar_scroll.setFixedWidth(width + 16)
        # Qt's default page margin is platform/style dependent (not always
        # 10 px). Balance the actual leading gutter up to the main card.
        page_layout = self.summary_widget.layout()
        gutter = page_layout.contentsMargins().left() if page_layout is not None else 0
        self.left_column.layout().setContentsMargins(gutter, 0, 0, 8)
        self.left_column.setFixedWidth(width + 16 + gutter)

    @staticmethod
    def _scroll_page(view):
        scroll = QScrollArea()
        scroll.setWidgetResizable(True)
        scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAlwaysOff)
        scroll.setFrameShape(QScrollArea.NoFrame)
        scroll.setWidget(view)
        return scroll

    def open_settings(self):
        if self._local_ports is not None:
            if not self._local_home_current():
                return
            dialog = SettingsDialog(self)
            dialog.tabs.removeTab(1)  # Appearance only; recovery has no central account.
            try:
                dialog.exec_()
            finally:
                dialog.deleteLater()
                self._apply_sidebar_size()
            return
        if not self._api_home_current():
            return
        if self._api_ports is not None:
            dialog = SettingsDialog(self, api_controller=self._api_ports.accounts)
            dialog.authentication_required.connect(self.parent_app.request_logout)
            self._settings_dialog = dialog
            self._modal_depth += 1
            try:
                dialog.exec_()
            finally:
                try:
                    self._settings_dialog = None
                    dialog.deleteLater()
                    self._apply_sidebar_size()
                finally:
                    self._modal_depth -= 1
            return
        session = getattr(self.parent_app, "current_user", None)
        service = ProfileService(session)
        dialog = SettingsDialog(self, session, profile_service=service)
        def update_session(row):
            current = getattr(self.parent_app, "current_user", None)
            if isinstance(current, dict) and current.get("id") == row.get("id"):
                current["name"] = row["name"]
        dialog.profile_saved.connect(update_session)
        if isinstance(session, dict) and session.get("id"):
            dialog.account_status.setText("Cargando datos de tu cuenta…")
            reader = BackgroundCall(dialog)
            reader.start(service.read,
                         lambda row: dialog.set_account(row or {}),
                         lambda error: dialog.set_account({"unavailable": True}))
        dialog.exec_()
        self._apply_sidebar_size()
        dialog.deleteLater()

    def open_notifications(self):
        if self._local_ports is not None:
            return
        if not self._api_home_current():
            return
        dialog = getattr(self, "_notifications_dialog", None)
        if dialog is None:
            dialog = self._notifications_dialog = QDialog(self)
            configure_modal_window(dialog)
            dialog.setWindowTitle("Notificaciones")
            available = self.screen().availableGeometry()
            dialog.resize(min(760, available.width()-48), min(700, available.height()-48))
            layout = QVBoxLayout(dialog)
            layout.addWidget(TitleBar(dialog))
            layout.addWidget(self.alert_widget, 1)
        self.alert_widget.show()
        self._modal_depth += 1
        try:
            dialog.exec_()
        finally:
            try:
                self.alert_widget._stop_reads_safely()
            finally:
                self._modal_depth -= 1


    def log_out(self, _checked=False, *, sign_in=False):
        if self._local_ports is not None and not self._local_home_current():
            return
        dialog = QDialog(self)
        dialog._local_session_scope = self._local_context
        configure_modal_window(dialog)
        dialog.setMinimumWidth(450)
        dialog.setMaximumWidth(560)

        main_layout = QVBoxLayout()
        main_layout.setContentsMargins(10, 5, 10, 15)

        title_bar = TitleBar(dialog)
        main_layout.addWidget(title_bar)

        content_layout = QVBoxLayout()

        label = QLabel(
            ("No hay una sesión autenticada. ¿Deseas volver a iniciar sesión?" if self._api_ports is not None else
             "No hay una sesión autenticada. ¿Deseas volver al selector de usuario para iniciar sesión?")
            if sign_in else "¿Está seguro que desea cerrar sesión?"
        )
        label.setWordWrap(True)
        label.setFont(QFont("Candara", 12))
        label.setStyleSheet("color: white; font:bold;")
        label.setAlignment(Qt.AlignCenter)
        content_layout.addWidget(label)

        button_layout = QHBoxLayout()

        confirm_button = QPushButton(" Aceptar")
        confirm_button.setProperty("variant", "outline")
        confirm_button.setIcon(QIcon("assets/icons/accept-white.svg"))
        confirm_button.setIconSize(QSize(24, 24))
        confirm_button.setStyleSheet("""
            QPushButton {
                color: white;
                border-radius: 5px;
                padding: 10px;
                font-size: 14px;
                font: bold;
            }
        """)
        confirm_button.clicked.connect(lambda: self.confirm_logout(dialog))
        button_layout.addWidget(confirm_button)

        cancel_button = QPushButton(" Regresar")
        cancel_button.setProperty("variant", "outline")
        cancel_button.setIcon(QIcon("assets/icons/back-white.svg"))
        cancel_button.setIconSize(QSize(24, 24))
        cancel_button.setStyleSheet("""
            QPushButton {
                color: white;
                border-radius: 5px;
                padding: 10px;
                font-size: 14px;
                font: bold;
            }
        """)
        cancel_button.clicked.connect(dialog.reject)
        button_layout.addWidget(cancel_button)

        content_layout.addLayout(button_layout)
        main_layout.addLayout(content_layout)

        dialog.setLayout(main_layout)
        self._modal_depth += 1
        try:
            dialog.exec_()
        finally:
            try:
                dialog.deleteLater()
            finally:
                self._modal_depth -= 1

    def confirm_logout(self, dialog):
        dialog.accept()
        if self._local_ports is not None:
            if (self._local_home_current()
                    and getattr(dialog, '_local_session_scope', None) == self._local_context):
                self._local_ports.close_session()
            return
        if isinstance(getattr(self, '_api_ports', None), HomeAPIPorts):
            # The API root, not this page, orders admission/media/identity
            # retirement. Do not invoke the Core logout/OFF fallback.
            if self._api_home_current():
                self.parent_app.request_logout()
            return
        self.hide()
        try:
            self.parent_app.clear_authenticated_user()
        except Exception as error:
            _logout_failed(error, "clear_identity")
            self.parent_app.current_user = None
        # The controller owns media cleanup/OFF and returning to the selector.
        # Do not stop the same camera twice or show a stale authenticated stack.
        try:
            self.parent_app.switch_to_user_selection()
        except Exception as error:
            _logout_failed(error, "return_to_selector")
            try:
                self.summary_widget.release_camera()
            except Exception as camera_error:
                _logout_failed(camera_error, "release_camera")
            try:
                self.parent_app.hide()
            except Exception as hide_error:
                _logout_failed(hide_error, "hide_controller")
            try:
                self.close()
            except Exception as close_error:
                _logout_failed(close_error, "close_home")

    def change_view(self, index):
        if self._local_ports is not None:
            if not self._local_home_current() or index not in (0, 1, 2, 6, 7):
                return
            self.stacked_layout.setCurrentIndex(index)
            for button, target in ((self.btn_home, 0), (self.btn_actuators, 1),
                                   (self.btn_sensors, 2), (self.btn_automation, 6), (self.btn_smart_rules, 7)):
                button.setChecked(index == target)
            self._local_ports.set_camera_visible(index == 0 and self.isVisible())
            return
        if not self._api_home_current():
            return
        if index == 6 and self._can_view_policies:
            self.stacked_layout.setCurrentWidget(self.automation_widget)
        elif index == 7 and self._can_view_policies:
            self.stacked_layout.setCurrentWidget(self.smart_rule_widget)
        elif index in (0, 1, 2, 3) or (self.is_admin and index in (4, 5)):
            self.stacked_layout.setCurrentIndex(index)
        else:
            return

        if self.is_admin:
            self.crop_button.setChecked(False)
            self.btn_users.setChecked(False)
        if self._can_view_policies:
            self.btn_automation.setChecked(False)
            self.btn_smart_rules.setChecked(False)
        self.btn_home.setChecked(False)
        self.btn_actuators.setChecked(False)
        self.btn_sensors.setChecked(False)
        self.btn_history.setChecked(False)
        self.btn_alerts.setChecked(False)

        if index == 0:
            self.btn_home.setChecked(True)
        elif index == 1:
            self.btn_actuators.setChecked(True)
        elif index == 2:
            self.btn_sensors.setChecked(True)
        elif index == 3:
            self.btn_history.setChecked(True)
        elif self.is_admin and index == 4:
            self.btn_users.setChecked(True)
        elif self.is_admin and index == 5:
            self.crop_button.setChecked(True)
        elif index == 6:
            self.btn_automation.setChecked(True)
        elif index == 7:
            self.btn_smart_rules.setChecked(True)

    def _api_home_current(self):
        if self._api_ports is None:
            return True
        try:
            return (not self._retiring and self.isEnabled()
                    and self._api_ports.monitoring.context() == self._api_context
                    and (self._api_ports.session.principal.role_key == 'administrator') == self.is_admin)
        except Exception:
            return False  # Lost identity/config cannot open another user's forms.

    def _local_home_current(self):
        return (not self._retiring and self._local_ports is not None
                and self._local_context is not None
                and self._local_ports.controller.session_scope == self._local_context)

    def bind_local_session(self):
        if self._local_ports is None:
            raise ValueError('A local Home composition is required.')
        self._local_ports.validate()
        self._local_context = self._local_ports.controller.session_scope
        self.change_view(0)
        for page in (self.summary_widget, self.actuator_widget, self.sensor_widget,
                     self.automation_widget, self.smart_rule_widget):
            page.reset_local_view()

    def _api_pages(self):
        names = ('summary_widget', 'actuator_widget', 'sensor_widget', 'history_widget',
                 'alert_widget', 'user_management_widget', 'crop_management_widget',
                 'automation_widget', 'smart_rule_widget')
        return tuple(getattr(self, name) for name in names if hasattr(self, name))

    @property
    def api_work_pending(self):
        """Root's retirement barrier; never wait or join on the Qt thread."""
        if self._api_ports is None:
            return False
        if (self._modal_depth or getattr(self.summary_widget, '_camera_fullscreen', None) is not None
                or any(controller.busy for controller in self._api_ports.controllers)
                or self.summary_widget.camera_controller.busy
                or self.parent_app.history_pdf_controller.state.busy):
            return True
        return any(reader.running for reader in self.findChildren(BackgroundCall))

    def detach_api_views(self):
        """Cut presentation/READ timers, not identity or initiated mutations.

        The root separately closes controller admission and waits for
        api_work_pending before retiring widgets and their shared identity.
        """
        if self._api_ports is None:
            return
        from PyQt5.QtCore import QTimer
        self.setEnabled(False)
        self.summary_widget.camera_controller.close_admission()
        self.summary_widget.stop_range_reads()
        self.actuator_widget.close()
        for page in self._api_pages()[2:]:
            page.stop_reads()
        for dialog in self.findChildren(QDialog):
            dialog.reject()
            dialog.hide()
        for timer in self.findChildren(QTimer):
            timer.stop()
        for reader in self.findChildren(BackgroundCall):
            reader.cancel_delivery()
        for page in self._api_pages():
            page.hide()
        self.hide()

    def retire_control_view(self):
        if isinstance(getattr(self, '_api_ports', None), HomeAPIPorts) and self.api_work_pending:
            raise RuntimeError('The application must await API work before retiring Home.')
        self._retiring = True
        panel = getattr(self, "control_status_panel", None)
        if panel is not None:
            panel.retire()
        # Stop page timers, not the process-scoped controller/bridge timers.
        from PyQt5.QtCore import QTimer
        for timer in self.findChildren(QTimer):
            timer.stop()
        self.actuator_widget.close()
        self.close()
        self.deleteLater()

    def closeEvent(self, event):
        if self._local_ports is not None:
            if not self._retiring:
                event.ignore()
                self._local_ports.close_session()
            else:
                super().closeEvent(event)
            return
        if isinstance(getattr(self, '_api_ports', None), HomeAPIPorts) and not self._retiring:
            event.ignore()
            self.parent_app.request_exit()
            return
        controller = getattr(self.parent_app, "control_controller", None)
        if isinstance(controller, ControlController) and not self._retiring:
            event.ignore()
            self.parent_app.request_exit()
            return
        stop_history = getattr(getattr(self, "history_widget", None), "stop_reads", None)
        try:
            if callable(stop_history):
                stop_history()
        except Exception as error:
            _logout_failed(error, "stop_history_reads")
        for name in ("automation_widget", "smart_rule_widget"):
            stop_rules = getattr(getattr(self, name, None), "stop_reads", None)
            try:
                if callable(stop_rules):
                    stop_rules()
            except Exception as error:
                _logout_failed(error, "stop_rule_reads")
        stop_sensors = getattr(getattr(self, "sensor_widget", None), "stop_reads", None)
        try:
            if callable(stop_sensors):
                stop_sensors()
        except Exception as error:
            _logout_failed(error, "stop_sensor_reads")
        stop_alerts = getattr(getattr(self, "alert_widget", None), "stop_reads", None)
        try:
            if callable(stop_alerts):
                stop_alerts()
        except Exception as error:
            _logout_failed(error, "stop_alert_reads")
        stop_reads = getattr(getattr(self, "summary_widget", None), "stop_range_reads", None)
        try:
            if callable(stop_reads):
                stop_reads()
        except Exception as error:
            _logout_failed(error, "stop_range_reads")
        # ✅ Seguridad extra: libera cámara al cerrar ventana
        try:
            if hasattr(self, "summary_widget") and hasattr(self.summary_widget, "release_camera"):
                self.summary_widget.release_camera()
        except Exception:
            pass
        super().closeEvent(event)
