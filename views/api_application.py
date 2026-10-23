"""Main's online composition and retirement barrier, without a Core runtime.

Only this UI's human session/playback are retired. Edge, scheduling, capture
and other viewers are not owned here. No network or TLS initialization on Qt.
"""
from PyQt5.QtCore import QEventLoop, QTimer, Qt, pyqtSignal
from PyQt5.QtWidgets import QApplication, QDialog, QLabel, QPushButton, QVBoxLayout

from config.api import APIConfig
from config.camera_api import CameraAPIConfig
from controllers.api_login_controller import APILoginController
from controllers.history_pdf_controller import HistoryPDFController
from services.api_camera_playback import APICameraPlayback
from services.api_client import APIClient
from services.api_session import APIHumanSession
from views.api_home import HomeAPIPorts
from views.api_login_dialog import APILoginDialog
from views.background import BackgroundCall
from views.history_pdf_export import compute_history_pdf
from views.home_view import HomeView
from views.title_bar import TitleBar
from views.ui_components import configure_modal_window


def create_api_session(config):
    # APIClient loads the CA context. Called ONLY by the initialization worker.
    return APIHumanSession(APIClient(config))


def _authority(principal):
    return (principal.principal_uuid, principal.role_key,
            principal.site_keys, principal.scopes) if principal is not None else None


class APIAuthenticationWindow(QDialog):
    shutdown_ready = pyqtSignal()

    def __init__(self, config, *, relay_origin=None, session_factory=create_api_session,
                 home_factory=HomeView):
        if not isinstance(config, APIConfig):
            raise ValueError('An explicit shared API configuration is required.')
        if relay_origin is not None:
            CameraAPIConfig(config.base_url, config.site_key, relay_origin)
        super().__init__()
        configure_modal_window(self)
        self.setWindowTitle('HydroBox — Acceso API')
        self.config, self.relay_origin = config, relay_origin
        self._session_factory, self._home_factory = session_factory, home_factory
        self.session = self.login_controller = self.login_dialog = None
        self.home = self.ports = None
        self._session_token = self._authority = None
        self._identity_generation = self._identity_client = None
        self._exit_requested = self._advancing = self._closed = self._opening_home = False
        self._cleanup_ticket = None
        self.cleanup_confirmed = None
        self.phase = 'initializing'
        self.history_pdf_controller = HistoryPDFController(
            self.get_authenticated_session_token, compute_history_pdf, parent=self)
        self._initializer, self._cleaner = BackgroundCall(self), BackgroundCall(self)
        layout = QVBoxLayout(self)
        layout.addWidget(TitleBar(self))
        self.status = QLabel('Preparando el acceso seguro…')
        self.status.setTextFormat(Qt.PlainText)
        self.status.setWordWrap(True)
        layout.addWidget(self.status)
        self.retry = QPushButton('Reintentar preparación')
        self.retry.setProperty('variant', 'outline')
        self.retry.clicked.connect(self._initialize)
        self.retry.hide()
        layout.addWidget(self.retry)
        self.exit_button = QPushButton('Salir')
        self.exit_button.setProperty('variant', 'outline')
        self.exit_button.clicked.connect(self.request_exit)
        layout.addWidget(self.exit_button)
        self.resize(530, 210)
        QApplication.instance().setQuitOnLastWindowClosed(False)
        # Local lifecycle observation only; page workers own existing API READs.
        self._poll = QTimer(self)
        self._poll.setInterval(100)
        self._poll.timeout.connect(self._advance)
        self._poll.start()
        QTimer.singleShot(0, self._initialize)

    @property
    def closed(self):
        return self._closed

    def get_authenticated_session_token(self):
        return self._session_token if self.phase == 'active' else None

    def _initialize(self):
        if self._exit_requested or self._initializer.running or self.session is not None:
            return
        self.phase = 'initializing'
        self.retry.hide()
        self.status.setText('Preparando el acceso seguro…')
        factory, config = self._session_factory, self.config
        def operation():
            session = factory(config)
            if (not isinstance(session, APIHumanSession) or session.api.config != config
                    or session.principal is not None):
                raise ValueError('A fresh shared API session is required.')
            return session
        def ready(session):
            self.session = session
            self.login_controller = APILoginController(session, parent=self)
            if not self._exit_requested:
                self._show_login()
        def failed(_error):
            if not self._exit_requested:
                self.phase = 'initialization_failed'
                self.status.setText('No fue posible preparar el acceso seguro. No se abrió una sesión local.')
                self.retry.show()
        self._initializer.start(operation, ready, failed)

    def _show_login(self):
        self.phase = 'login'
        self.status.setText('Inicia sesión con la misma cuenta que en Web y Mobile.')
        self.show()
        dialog = self.login_dialog = APILoginDialog(self.login_controller, self)
        dialog.accepted.connect(self._login_accepted)
        dialog.rejected.connect(self.request_exit)
        dialog.open()  # No nested authentication event loop.

    def _login_accepted(self):
        if self.phase == 'login' and not self._exit_requested:
            self.phase = 'opening'
        # Construction happens on the next poll, after login delivery unwinds.

    def _open_home(self):
        self._opening_home = True
        try:
            camera = (APICameraPlayback(self.session, self.relay_origin)
                      if self.relay_origin is not None else None)
            self.ports = HomeAPIPorts.create(self.session, camera=camera)
            principal = self.ports.validate()
            self._authority = _authority(principal)
            self._identity_generation, self._identity_client = self.session.generation, self.session.api
            self._session_token = object()  # New opaque PDF scope on EVERY login.
            self.phase = 'active'
            self.home = self._home_factory(self, api_ports=self.ports)
            self._dispose_login()
            if self.phase == 'active' and not self._exit_requested:
                self.home.show()
                self.hide()
            else:
                self.home.detach_api_views()
                for call in self.home.findChildren(BackgroundCall):
                    call.cancel_pending()
        except Exception:
            # No fallback, fake administrator or credentials in diagnostics.
            self.status.setText('No fue posible abrir la interfaz API. Cerrando esta sesión…')
            self.request_logout()
        finally:
            self._opening_home = False

    def _dispose_login(self):
        dialog, self.login_dialog = self.login_dialog, None
        if dialog is not None:
            # Accepted/rejected forms already detached their controller signals.
            dialog.deleteLater()

    def request_logout(self):
        self._begin_retirement(exit_requested=False)

    def request_exit(self):
        if self.phase == 'exit_unconfirmed':
            self._finish_exit()  # Explicit acknowledgement, not a logout retry.
            return
        self._begin_retirement(exit_requested=True)

    def _begin_retirement(self, *, exit_requested):
        if self.closed:
            return
        self._exit_requested |= exit_requested
        if self.phase in ('draining', 'cleanup'):
            if self._exit_requested:
                self.history_pdf_controller.request_exit()
            return
        previous = self.phase
        self.phase = 'draining'  # Cut UI admission BEFORE emitting/rejecting forms.
        self._session_token = None
        self.retry.hide()
        self.status.setText('Terminando las operaciones iniciadas y cerrando solo esta sesión.\n'
                            'Cerrar esta interfaz no solicita el apagado del cultivo ni de la fuente de cámara.')
        self.show()
        self.history_pdf_controller.invalidate_current()
        if self._exit_requested:
            self.history_pdf_controller.request_exit()
        if self.ports is not None:
            for controller in self.ports.controllers:
                controller.close_admission()
                for call in controller.findChildren(BackgroundCall):
                    call.cancel_pending()
        if self.home is not None:
            self.home.detach_api_views()
            for call in self.home.findChildren(BackgroundCall):
                call.cancel_pending()
        if self.login_controller is not None and previous in ('login', 'initializing'):
            self.login_controller.cancel()
        if self.login_dialog is not None and not self.login_dialog._accepted_login:
            self.login_dialog.reject()

    def _pending(self):
        return (self._opening_home or self._initializer.running or self._cleaner.running
                or (self.login_controller is not None and self.login_controller.busy)
                or self.history_pdf_controller.state.busy
                or (self.home is not None and self.home.api_work_pending)
                or (self.ports is not None and any(c.busy for c in self.ports.controllers)))

    def _advance(self):
        if self.closed or self._advancing:
            return
        self._advancing = True
        try:
            if self.phase == 'opening' and not self.login_controller.busy:
                self._open_home()
            if self.phase == 'active':
                # Memory-only TTL/epoch/authority checks, never another HTTP poll.
                ticket = self.session.expire_if_due()
                if ticket is not None:
                    self._cleanup_ticket = ticket
                if (ticket is not None or _authority(self.session.principal) != self._authority
                        or self.session.generation != self._identity_generation
                        or self.session.api is not self._identity_client
                        or self.session.api.config != self.config):
                    self.request_logout()
            if self.phase == 'draining' and not self._pending():
                # Media cleanup finishes while the current identity still exists.
                # Only then revoke THIS token family; never borrow the next login.
                self.phase = 'cleanup'
                ticket, self._cleanup_ticket = self._cleanup_ticket, None
                if self.session is None:
                    self._cleaned(True)
                else:
                    ticket = ticket if ticket is not None else self.session.invalidate()
                    session = self.session
                    self._cleaner.start(lambda: session.cleanup(ticket), self._cleaned,
                                        lambda _error: self._cleaned(False))
        finally:
            self._advancing = False

    def _cleaned(self, confirmed):
        self.cleanup_confirmed = bool(confirmed)
        if self.home is not None:
            camera = self.home.summary_widget.camera_controller
            self.home.retire_control_view()
            if camera.shared:
                camera.deleteLater()
            self.home = None
        if self.ports is not None:
            for controller in self.ports.controllers:
                controller.deleteLater()
            self.ports = None
        self._dispose_login()
        self._authority = None
        self._identity_generation = self._identity_client = None
        if not confirmed:
            # A bounded, visible result. No automatic logout replay/claim of ACK.
            self.status.setText('Sesión cerrada en este equipo; cierre remoto no confirmado.')
        if self._exit_requested:
            self.history_pdf_controller.request_exit()
            if confirmed:
                self._finish_exit()
            else:
                self.phase = 'exit_unconfirmed'
                self._poll.stop()
                self.exit_button.setText('Cerrar')
                self.show()  # Do not hide an unconfirmed outcome before it can be read.
        else:
            self._show_login()
            if not confirmed:
                self.login_dialog.feedback.setText('La sesión anterior se cerró localmente; '
                                                   'su cierre remoto no fue confirmado.')

    def _finish_exit(self):
        self.phase = 'closed'
        self._closed = True
        self._poll.stop()
        self.hide()
        self.shutdown_ready.emit()
        QTimer.singleShot(0, QApplication.instance().quit)

    def wait_for_shutdown(self):
        """Fallback after external app.quit; keep delivery and the instance lock."""
        if self.closed:
            return
        self.request_exit()
        loop = QEventLoop()
        self.shutdown_ready.connect(loop.quit)
        try:
            if not self.closed:
                loop.exec_()
        finally:
            self.shutdown_ready.disconnect(loop.quit)

    def reject(self):
        self.request_exit()

    def closeEvent(self, event):
        event.ignore()
        self.request_exit()
