import atexit
import logging
import signal
import sys

from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtWidgets import (
    QApplication,
    QDialog,
    QStackedWidget,
    QVBoxLayout,
)

from config.runtime import DEVELOPMENT_MODE, HYDROBOX_MODE
from config.logging_config import configure_logging, get_logger, log_event
from models.repositories.actuator_repository import ActuatorRepository
from services.actuator_command_service import ActuatorCommandService
from services.application_lifecycle import ApplicationInstanceLock
from services.automation_engine import AutomationEngine
from services.alert_service import AlertService
from services.edge_command_gateway import (
    DisabledEdgeCommandGateway,
    SimulatedEdgeCommandGateway,
)
from services.edge_telemetry_ingestion_service import (
    EdgeTelemetryIngestionService,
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

ACTUATOR_REPOSITORY = ActuatorRepository()
ACTUATOR_COMMAND_SERVICE = ActuatorCommandService(ACTUATOR_REPOSITORY)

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

    def __init__(self, edge_gateway=None, edge_telemetry_service=None, alert_service=None):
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

        self.edge_gateway = (
            edge_gateway
            if edge_gateway is not None
            else _create_default_edge_gateway()
        )
        self.edge_telemetry_service = (
            edge_telemetry_service
            if edge_telemetry_service is not None
            else EdgeTelemetryIngestionService()
        )
        self._edge_unsubscribers = []
        self._subscribe_to_edge_events()
        self._start_edge_gateway_if_needed()
        self.automation_engine = AutomationEngine(
            lambda: self.edge_gateway
        )
        self.automation_timer = QTimer(self)
        self.automation_timer.setInterval(5000)
        self.automation_timer.timeout.connect(
            self._run_automation_tick
        )
        self.automation_timer.start()
        QTimer.singleShot(
            0,
            self._recover_automation_executions,
        )
        self.alert_service = alert_service or AlertService()
        self._alert_runtime_error = None
        self.alert_timer = QTimer(self)
        self.alert_timer.setInterval(30000)
        self.alert_timer.timeout.connect(self._run_alert_tick)
        self.alert_timer.start()
        QTimer.singleShot(1000, self._run_alert_tick)

    def _recover_automation_executions(self):
        try:
            recovered = self.automation_engine.recover_abandoned()
            if recovered:
                log_event(
                    LOGGER,
                    logging.WARNING,
                    "automation.recovery.completed",
                    component="automation",
                    outcome="recovered",
                    failed=recovered,
                )
        except Exception as error:
            log_event(
                LOGGER,
                logging.WARNING,
                "automation.recovery.failed",
                component="automation",
                outcome="failed",
                exception_type=type(error).__name__,
                exc_info=True,
            )

    def _run_automation_tick(self):
        # No se reclaman ocurrencias sin un gateway Edge operativo.
        if not self.edge_available():
            return
        try:
            summary = self.automation_engine.tick()
        except Exception as error:
            log_event(
                LOGGER,
                logging.WARNING,
                "automation.tick.failed",
                component="automation",
                outcome="failed",
                exception_type=type(error).__name__,
                exc_info=True,
            )

    def _run_alert_tick(self):
        try:
            if not self.alert_service.repository.is_schema_ready():
                raise RuntimeError("Core v6 de alertas aún no está instalado.")
            summary = self.alert_service.tick()
        except Exception as error:
            signature = (type(error).__name__, str(error))
            if signature != self._alert_runtime_error:
                LOGGER.warning(
                    "Evaluación de alertas suspendida: %s",
                    error,
                )
            self._alert_runtime_error = signature
            return

        if self._alert_runtime_error is not None:
            LOGGER.info("Evaluación de alertas reanudada.")
        self._alert_runtime_error = None
        if any(summary.values()):
            log_event(
                LOGGER,
                logging.INFO,
                "alerts.runtime.tick",
                component="alerts",
                outcome="completed",
                **summary,
            )

    def set_authenticated_user(
        self,
        user_data,
    ):
        """
        Store the current authenticated Desktop session.

        Only non-sensitive identity/authorization fields are
        retained. Password data must never enter this object.
        """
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

    def _subscribe_to_edge_events(self):
        subscriptions = (
            (
                "subscribe_telemetry",
                self._ingest_edge_telemetry,
            ),
        )
        for method_name, callback in subscriptions:
            subscriber = getattr(self.edge_gateway, method_name, None)
            if not callable(subscriber):
                continue
            unsubscribe = subscriber(callback)
            if callable(unsubscribe):
                self._edge_unsubscribers.append(unsubscribe)

    def _ingest_edge_telemetry(self, payload):
        try:
            result = self.edge_telemetry_service.ingest(payload)
        except Exception as error:
            LOGGER.warning(
                "Telemetría Edge rechazada: %s",
                error,
                exc_info=True,
            )
            return

        if result["disposition"] == "duplicate":
            return
        self.edge_telemetry_received.emit(result["view_payload"])
        self.edge_measurement_saved.emit(result["measurement"])

    def _start_edge_gateway_if_needed(self):
        starter = getattr(self.edge_gateway, "start", None)
        if callable(starter) and not self.edge_available():
            starter()
        if self.edge_available():
            self.edge_ready.emit(self.edge_gateway)

    def edge_available(self):
        checker = getattr(self.edge_gateway, "is_available", None)
        try:
            return bool(checker and checker())
        except Exception:
            return False

    def edge_status(self):
        snapshot = getattr(self.edge_gateway, "status_snapshot", None)
        if callable(snapshot):
            try:
                return snapshot()
            except Exception:
                pass
        return {
            "connection_state": "online" if self.edge_available() else "unknown",
            "mode": "unknown",
            "observed_at": None,
        }

    def show_admin_panel(self):
        if hasattr(self, 'admin_home'):
            _release_home_camera(self.admin_home)
            self.admin_home.close()
            del self.admin_home

        self.admin_home = HomeView(self, is_admin=True)
        _wire_edge_consumers(self, self.admin_home)

        self.admin_home.showFullScreen()
        self.hide()

    def show_worker_panel(self):
        if hasattr(self, 'worker_home'):
            _release_home_camera(self.worker_home)
            self.worker_home.close()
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
                home.close()
            except Exception as error:
                _log_lifecycle_failure(error, "close_home")
            finally:
                delattr(self, name)

        try:
            request_safe_off(
                self.edge_gateway,
                reason="cerrar_sesion",
            )
        except Exception as error:
            _log_lifecycle_failure(error, "logout_safe_off")
        if navigation_failed:
            raise RuntimeError("No fue posible volver al selector de usuario.") from None


def _shutdown_safely(
    window: AuthenticationWindow,
    reason="aboutToQuit/atexit/signal",
):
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


def run_desktop_application(
    argv=None,
    *,
    application_factory=QApplication,
    window_factory=AuthenticationWindow,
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
        window = window_factory()

        LOGGER.info("HYDROBOX_MODE=%s", HYDROBOX_MODE)

        if DEVELOPMENT_MODE:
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
            except Exception:
                pass
        instance_lock.release()


if __name__ == "__main__":
    sys.exit(run_desktop_application())
