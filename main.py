import atexit
import logging
import os
import signal
import sys

from PyQt5.QtCore import QEventLoop, Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication,
    QDialog,
    QStackedWidget,
    QVBoxLayout,
)

from config.runtime import DEVELOPMENT_MODE, HYDROBOX_MODE
from config.api import APIConfig
from config.local_read import LocalReadConfig
from config.logging_config import configure_logging, get_logger, log_event
from models.repositories.actuator_repository import ActuatorRepository
from services.actuator_command_service import ActuatorCommandService
from services.application_lifecycle import ApplicationInstanceLock
from controllers.application_control import ApplicationControlRuntime
from controllers.alert_tick_controller import AlertTickController
from services.alert_service import AlertService
from services.edge_command_gateway import (
    DisabledEdgeCommandGateway,
    SimulatedEdgeCommandGateway,
)
from views.admin_login_view import AdminLoginView
from views.user_selection_view import UserSelectionView
from views.worker_login_view import WorkerLoginView
from views.home_view import HomeView
from views.title_bar import TitleBar
from views.theme import apply_application_theme
from views.display import center_on_available_screen, configure_high_dpi


LOGGER = get_logger(__name__)

SAFE_OFF_ACTUATOR_KEYS = (
    "led_lamp",
    "fan",
    "flora_micro_pump",
    "flora_grow_pump",
    "flora_bloom_pump",
    "water_pump",
)

# Legacy fallback only. Selecting the API root must not construct Core ports.
ACTUATOR_REPOSITORY = ACTUATOR_COMMAND_SERVICE = None

_app_closing = False  # evita limpieza duplicada


def _create_default_edge_gateway():
    """Build the local Desktop boundary without selecting a real transport."""
    if DEVELOPMENT_MODE:
        return SimulatedEdgeCommandGateway()
    return DisabledEdgeCommandGateway()


def request_safe_off(edge_gateway, reason="salida"):
    """Persist and submit the six logical OFF commands through Edge."""
    availability = getattr(edge_gateway, "is_available", None)
    if not callable(availability) or not availability():
        LOGGER.info(
            "Estado seguro no enviado (%s): gateway Edge no disponible.",
            reason,
        )
        return False

    global ACTUATOR_REPOSITORY, ACTUATOR_COMMAND_SERVICE
    if ACTUATOR_COMMAND_SERVICE is None:
        ACTUATOR_REPOSITORY = ActuatorRepository()
        ACTUATOR_COMMAND_SERVICE = ActuatorCommandService(ACTUATOR_REPOSITORY)
    all_accepted = True
    for actuator_key in SAFE_OFF_ACTUATOR_KEYS:
        try:
            ACTUATOR_COMMAND_SERVICE.request_set_state(
                actuator_key,
                0,
                edge_gateway,
                requested_by_user_id=None,
                restore_desired_state_on_failure=False,
            )
        except Exception as error:
            all_accepted = False
            _log_lifecycle_failure(error, actuator_key)

    return all_accepted


def _wire_edge_consumers(app_obj, home_view):
    """Connect Qt-safe Edge event signals to one Home view."""
    summary_view = getattr(home_view, "summary_widget", None)
    if summary_view is None:
        return
    runtime = getattr(app_obj, "control_runtime", None)
    if isinstance(runtime, ApplicationControlRuntime):
        summary_view._control_session = runtime.controller.state.session

    telemetry_signal = getattr(app_obj, "edge_telemetry_received", None)
    if telemetry_signal is None:
        return

    try:
        telemetry_signal.disconnect(summary_view.receive_sensor_data)
    except (TypeError, RuntimeError):
        pass
    telemetry_signal.connect(summary_view.receive_sensor_data)


def _release_home_camera(home_view):
    """Release the camera owned by a home summary view, if present."""
    if home_view is None:
        return

    summary_view = getattr(home_view, "summary_widget", None)
    if summary_view is None:
        return

    try:
        summary_view.release_camera()
    except Exception as error:
        _log_lifecycle_failure(error, "release_camera")


def _log_lifecycle_failure(error, operation):
    log_event(LOGGER, logging.WARNING, "desktop.lifecycle.operation.failed",
              component="application_lifecycle", operation=operation,
              exception_type=type(error).__name__, outcome="unconfirmed")

class AuthenticationWindow(QDialog):
    edge_ready = pyqtSignal(object)
    edge_telemetry_received = pyqtSignal(dict)
    edge_measurement_saved = pyqtSignal(dict)

    def __init__(self, *, control_ports_factory=None, control_repository_factory=ActuatorRepository,
                 alert_service_factory=AlertService):
        super().__init__()

        self.setWindowTitle("Sistema Hidropónico")
        self.resize(500, 500)
        self.setStyleSheet("background-color: #1E1B2E;")
        self.setWindowFlags(Qt.FramelessWindowHint)

        self.stack = QStackedWidget()

        # Sesión autenticada actual del Desktop.
        #
        # Nunca guardar password ni password hash aquí.
        self.current_user = None

        self.worker_login_view = WorkerLoginView(parent_app=self)
        self.user_selection_view = UserSelectionView(self.switch_to_admin, self.switch_to_worker)
        self.admin_login_view = AdminLoginView(parent_app=self)

        self.stack.addWidget(self.user_selection_view)
        self.stack.addWidget(self.admin_login_view)
        self.stack.addWidget(self.worker_login_view)

        layout = QVBoxLayout()
        self.title_bar = TitleBar(
            self,
            height=40,
            allow_minimize=True,
            allow_maximize=True,
            contents_margins=(10, 0, 0, 10),
        )
        layout.addWidget(self.title_bar)
        layout.addWidget(self.stack)
        layout.setContentsMargins(0, 0, 0, 0)
        self.setLayout(layout)
        self.stack.setCurrentWidget(self.user_selection_view)
        center_on_available_screen(self)

        self.alert_controller = AlertTickController(alert_service_factory, parent=self)
        self.control_runtime = ApplicationControlRuntime(
            self, development=DEVELOPMENT_MODE, ports_factory=control_ports_factory,
            repository_factory=control_repository_factory,
        )
        self.alert_controller.start()

    @property
    def control_controller(self):
        return self.control_runtime.controller

    @property
    def history_pdf_controller(self):
        return self.control_runtime.pdf

    def get_authenticated_session_token(self):
        """Issued identity changes on every login, including actor-less DEV."""
        state = self.control_controller.state
        return None if state.closing else state.session

    def _recover_automation_executions(self):
        # Startup recovery is inseparable from owner startup; never run on Qt.
        return None

    def _run_automation_tick(self):
        return self.control_controller.tick()

    def _run_alert_tick(self):
        runtime = getattr(self, "control_runtime", None)
        if runtime is not None and runtime.controller.state.closing:
            return False
        return self.alert_controller.request_tick()

    def set_authenticated_user(
        self,
        user_data,
    ):
        """
        Store the current authenticated Desktop session.

        Only non-sensitive identity/authorization fields are
        retained. Password data must never enter this object.
        """
        if self.control_controller.state.closing:
            raise ValueError("La aplicación se está cerrando.")
        if not isinstance(
            user_data,
            dict,
        ):
            raise ValueError(
                "user_data debe ser un diccionario."
            )

        try:
            user_id = int(
                user_data.get("id")
            )

        except (
            TypeError,
            ValueError,
        ) as error:
            raise ValueError(
                "El usuario autenticado no tiene "
                "un id válido."
            ) from error

        if user_id <= 0:
            raise ValueError(
                "El id del usuario autenticado "
                "debe ser mayor a 0."
            )

        name = str(
            user_data.get("name") or ""
        ).strip()

        role = str(
            user_data.get("role") or ""
        ).strip()

        role_key = str(
            user_data.get("role_key") or ""
        ).strip()

        if not name:
            raise ValueError(
                "El usuario autenticado no tiene nombre."
            )

        if role_key not in {
            "administrator",
            "operator",
        }:
            raise ValueError(
                "El usuario autenticado tiene "
                "un role_key inválido."
            )

        self.current_user = None
        session = self.control_runtime.activate(user_id, role_key)
        if session is None:
            raise ValueError("La sesión cambió durante el inicio de sesión.")
        self.current_user = {
            "id": user_id,
            "name": name,
            "role": role,
            "role_key": role_key,
        }

        return dict(
            self.current_user
        )

    def clear_authenticated_user(self):
        """
        Clear the current Desktop session.
        """
        self.current_user = None
        runtime = getattr(self, "control_runtime", None)
        if runtime is not None:
            runtime.pdf.invalidate_current()
            if runtime.controller.state.session is not None:
                runtime.controller.logout()

    def get_authenticated_user_id(self):
        """
        Return the authenticated DB v2 user id, or None.
        """
        user = self.current_user

        if not isinstance(
            user,
            dict,
        ):
            return None

        user_id = user.get(
            "id"
        )

        try:
            user_id = int(
                user_id
            )

        except (
            TypeError,
            ValueError,
        ):
            return None

        return (
            user_id
            if user_id > 0
            else None
        )

    def edge_available(self):
        state = self.control_controller.state
        return state.executor.gateway.available and not state.closing

    def edge_status(self):
        state = self.control_controller.state.executor.gateway
        return {
            "connection_state": state.connection_state,
            "mode": state.mode,
            "observed_at": state.observed_at,
        }

    def show_admin_panel(self):
        if self.control_controller.state.closing:
            return
        if self.current_user is None:
            if not DEVELOPMENT_MODE:
                return
            self.control_runtime.activate(None, "administrator")
        elif self.current_user["role_key"] != "administrator":
            return
        if hasattr(self, 'admin_home'):
            _release_home_camera(self.admin_home)
            self.admin_home.retire_control_view()
            del self.admin_home

        self.admin_home = HomeView(self, is_admin=True)
        _wire_edge_consumers(self, self.admin_home)

        self.admin_home.showFullScreen()
        self.hide()

    def show_worker_panel(self):
        if (self.control_controller.state.closing or self.current_user is None
                or self.current_user["role_key"] != "operator"):
            return
        if hasattr(self, 'worker_home'):
            _release_home_camera(self.worker_home)
            self.worker_home.retire_control_view()
            del self.worker_home

        self.worker_home = HomeView(self, is_admin=False)
        _wire_edge_consumers(self, self.worker_home)

        self.worker_home.showFullScreen()
        self.hide()

    def switch_to_admin(self):
        self.stack.setCurrentWidget(self.admin_login_view)

    def switch_to_worker(self):
        self.stack.setCurrentWidget(self.worker_login_view)

    def switch_to_user_selection(self):
        # Local identity is invalid before any best-effort media/control I/O.
        self.clear_authenticated_user()
        runtime = getattr(self, "control_runtime", None)
        if runtime is not None and runtime.controller.state.session is not None:
            runtime.controller.logout()
        navigation_failed = False
        try:
            self.stack.setCurrentWidget(self.user_selection_view)
            self.show()
        except Exception as error:
            navigation_failed = True
            _log_lifecycle_failure(error, "logout_navigation")
        for name in ("admin_home", "worker_home"):
            home = getattr(self, name, None)
            if home is None:
                continue
            _release_home_camera(home)
            try:
                home.hide()
            except Exception as error:
                _log_lifecycle_failure(error, "hide_home")
            try:
                for timer in home.findChildren(QTimer):
                    timer.stop()
            except Exception as error:
                _log_lifecycle_failure(error, "stop_home_timers")
            try:
                retire = getattr(home, "retire_control_view", None)
                if runtime is not None and callable(retire):
                    retire()
                else:
                    home.close()
            except Exception as error:
                _log_lifecycle_failure(error, "close_home")
            finally:
                delattr(self, name)

        # Legacy standalone callers have no runtime. The active application
        # always takes the worker-owned logout barrier above.
        if runtime is None:
            try:
                request_safe_off(self.edge_gateway, reason="cerrar_sesion")
            except Exception as error:
                _log_lifecycle_failure(error, "logout_safe_off")
        if navigation_failed:
            raise RuntimeError("No fue posible volver al selector de usuario.") from None

    def release_control_views(self):
        for name in ("admin_home", "worker_home"):
            home = getattr(self, name, None)
            if home is not None:
                try:
                    home.retire_control_view()
                except Exception as error:
                    _log_lifecycle_failure(error, "retire_home")
                finally:
                    delattr(self, name)
        try:
            self.hide()
        except Exception as error:
            _log_lifecycle_failure(error, "hide_authentication")

    def request_exit(self):
        self.control_runtime.request_exit()

    def closeEvent(self, event):
        event.ignore()
        self.request_exit()


def _shutdown_safely(
    window: AuthenticationWindow,
    reason="aboutToQuit/atexit/signal",
):
    from views.api_application import APIAuthenticationWindow
    if isinstance(window, APIAuthenticationWindow):
        window.request_exit()
        return  # Never fall through to Core six-OFF/gateway shutdown.
    runtime = getattr(window, "control_runtime", None)
    if isinstance(runtime, ApplicationControlRuntime):
        if not runtime.closed:
            window.request_exit()
        return
    global _app_closing
    if _app_closing:
        return
    _app_closing = True

    LOGGER.info("Cierre ordenado invocado (%s)", reason)

    try:
        if hasattr(window, "admin_home"):
            _release_home_camera(window.admin_home)
        if hasattr(window, "worker_home"):
            _release_home_camera(window.worker_home)
    except Exception as error:
        _log_lifecycle_failure(error, "shutdown_camera")

    edge_gateway = getattr(window, "edge_gateway", None)
    try:
        request_safe_off(edge_gateway, reason=reason)
    except Exception as error:
        _log_lifecycle_failure(error, "shutdown_safe_off")

    for unsubscribe in getattr(window, "_edge_unsubscribers", ()):
        try:
            unsubscribe()
        except Exception as error:
            _log_lifecycle_failure(error, "unsubscribe_edge")

    closer = getattr(edge_gateway, "close", None)
    if callable(closer):
        try:
            closer()
        except Exception as error:
            _log_lifecycle_failure(error, "close_gateway")


def create_authentication_window():
    """Explicit API/local settings; errors never select an implicit fallback."""
    config = APIConfig.from_environment(os.environ)
    local_config = LocalReadConfig.from_environment(os.environ)
    from config.api_local_camera import APILocalCameraConfig
    local_camera = APILocalCameraConfig.from_environment(os.environ, config, local_config)
    if config is None and local_config is None and DEVELOPMENT_MODE:
        return AuthenticationWindow()  # Explicit development compatibility only.
    from views.api_application import APIAuthenticationWindow
    relay = os.environ.get('HYDROBOX_CAMERA_RELAY_ORIGIN', '').strip() or None
    options = {'local_camera_config': local_camera} if local_camera is not None else {}
    return APIAuthenticationWindow(config, relay_origin=relay, local_config=local_config, **options)


def run_desktop_application(
    argv=None,
    *,
    application_factory=QApplication,
    window_factory=None,
    instance_lock_factory=ApplicationInstanceLock,
    logging_configurator=configure_logging,
):
    """Run one guarded Desktop instance and return its exit code."""
    logging_configurator()
    configure_high_dpi()
    app = application_factory(sys.argv if argv is None else argv)
    app.setOrganizationName("HydroBox")
    app.setApplicationName("HydroBox Desktop")

    instance_lock = instance_lock_factory()
    if not instance_lock.acquire():
        LOGGER.warning(
            "HydroBox Desktop ya está ejecutándose para este usuario."
        )
        return 2

    window = None
    try:
        apply_application_theme(app)

        # The lock is held before this constructor schedules Automation
        # recovery or creates any hardware-facing application state.
        window = (window_factory or create_authentication_window)()

        LOGGER.info("HYDROBOX_MODE=%s", HYDROBOX_MODE)

        from views.api_application import APIAuthenticationWindow
        if isinstance(window, APIAuthenticationWindow):
            LOGGER.info("Acceso explícito API/local; development no omite la autenticación.")
            window.show()
        elif DEVELOPMENT_MODE:
            LOGGER.info("Modo development: entrada directa al panel Admin.")
            LOGGER.info("Gateway Edge simulado activo; no existe I/O físico.")
            window.show_admin_panel()
        else:
            window.show()

        def _on_about_to_quit():
            _shutdown_safely(window, reason="aboutToQuit")

        app.aboutToQuit.connect(_on_about_to_quit)
        atexit.register(lambda: _shutdown_safely(window, reason="atexit"))

        try:
            signal.signal(
                signal.SIGINT,
                lambda s, f: _shutdown_safely(window, reason="SIGINT"),
            )
            signal.signal(
                signal.SIGTERM,
                lambda s, f: _shutdown_safely(window, reason="SIGTERM"),
            )
        except Exception:
            pass

        return app.exec_()
    finally:
        if window is not None:
            try:
                _shutdown_safely(window, reason="finally")
                from views.api_application import APIAuthenticationWindow
                if isinstance(window, APIAuthenticationWindow) and not window.closed:
                    window.wait_for_shutdown()
                runtime = getattr(window, "control_runtime", None)
                if isinstance(runtime, ApplicationControlRuntime) and not runtime.closed:
                    # Defensive fallback for direct third-party QApplication.quit
                    # or event-loop exit. Normal Home/login close waits BEFORE
                    # quit. Keep Qt delivery alive even on this fallback path.
                    runtime.wait_for_shutdown()
            except Exception:
                pass
        instance_lock.release()


if __name__ == "__main__":
    sys.exit(run_desktop_application())
