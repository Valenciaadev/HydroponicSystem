"""Qt playback presentation; B uses the application's shared human identity.

All signalling/auth/decoding stays off the UI thread. Poll one latest frame,
never enqueue a signal per frame or write video/passwords/tokens to settings.
"""
import importlib.util
import logging
import os

from PyQt5.QtCore import QCoreApplication, QObject, QTimer, Qt, pyqtSignal
from PyQt5.QtGui import QImage, QPixmap
from PyQt5.QtWidgets import QDialog, QLabel, QLineEdit, QPushButton, QVBoxLayout

from config.camera_api import CameraAPIConfig
from config.logging_config import get_logger, log_event
from services.camera_api import CameraAPI, CameraAPIError
from services.camera_media import CameraReceiver
from services.camera_session import CameraSession
from views.background import BackgroundCall
from views.display import available_screen_size, center_on_available_screen
from views.title_bar import TitleBar
from views.ui_components import configure_modal_window


_ENVIRONMENT = object()
LOGGER = get_logger(__name__)


class CameraLoginDialog(QDialog):
    def __init__(self, controller, parent):
        if controller.shared:
            raise ValueError("Shared API camera does not collect separate credentials.")
        super().__init__(parent)
        configure_modal_window(self)
        self.setWindowTitle("Sesión API para cámara")
        layout = QVBoxLayout(self)
        layout.setContentsMargins(20, 12, 20, 20)
        layout.addWidget(TitleBar(self))
        notice = QLabel("Acceso adicional solo para cámara. No cambia tu sesión local.\n"
                        "No se guardarán contraseña ni tokens en este equipo.\n"
                        "Al desconectar se retira esta conexión, no la cámara de otros clientes.\n"
                        "API: " + controller.config.base_url + "\nSitio: " + controller.config.site_key)
        notice.setTextFormat(Qt.PlainText)
        notice.setWordWrap(True)
        layout.addWidget(notice)
        self.email = QLineEdit()
        self.email.setPlaceholderText("Correo de tu cuenta API")
        self.email.setMaxLength(256)
        self.password = QLineEdit()
        self.password.setPlaceholderText("Contraseña de tu cuenta API")
        self.password.setEchoMode(QLineEdit.Password)
        self.password.setMaxLength(4096)
        self.password.setAttribute(Qt.WA_InputMethodEnabled, False)
        layout.addWidget(self.email)
        layout.addWidget(self.password)
        self.feedback = QLabel("")
        self.feedback.setTextFormat(Qt.PlainText)
        self.feedback.setWordWrap(True)
        layout.addWidget(self.feedback)
        self.submit = QPushButton("Conectar cámara")
        self.submit.clicked.connect(lambda: controller.submit_login(self))
        self.password.returnPressed.connect(self.submit.click)
        layout.addWidget(self.submit)
        cancel = QPushButton("Cancelar")
        cancel.clicked.connect(self.reject)
        layout.addWidget(cancel)
        size = available_screen_size(parent)
        self.resize(min(560, size.width() - 40), min(440, size.height() - 40))

    def reject(self):
        self.password.clear()
        super().reject()


class CameraController(QObject):
    changed = pyqtSignal()

    def __init__(self, summary, configuration=_ENVIRONMENT, session=None,
                 receiver_factory=CameraReceiver, *, playback=None):
        if playback is not None and (configuration is not _ENVIRONMENT or session is not None):
            raise ValueError("Shared playback cannot use a separate camera login/configuration.")
        parent = QCoreApplication.instance() if playback is not None else summary
        if parent is None:
            raise RuntimeError("Shared camera playback requires an application owner.")
        super().__init__(parent)
        self.summary = summary
        self.shared = playback is not None
        self._closing = self._delivering = False
        self.config = None
        self._configuration_error = False
        try:
            self.config = (playback.config if self.shared else CameraAPIConfig.from_environment(os.environ)
                           if configuration is _ENVIRONMENT else configuration)
        except ValueError:
            self._configuration_error = True
        self.session = playback if self.shared else session or (CameraSession(CameraAPI(self.config)) if self.config else None)
        self._receiver_factory = receiver_factory
        self.receiver = None
        self._generation = 0
        self._preview = None
        self._login = None
        self._pixmap = None
        self.message = summary.camera_label.text()
        self._reader = BackgroundCall(self)
        self._cleaner = BackgroundCall(self)
        self._reader.finished.connect(self.changed)
        self._cleaner.finished.connect(self.changed)
        self._timer = QTimer(self)
        self._timer.setInterval(66)
        self._timer.timeout.connect(self.poll)
        summary.destroyed.connect(self._summary_destroyed)

    def _summary_destroyed(self):
        self.summary = self._preview = None
        self.close_admission()

    def close_admission(self):
        self._closing = True
        self.stop()

    def attach_preview(self, label):
        self._preview = label
        self._paint()

    def detach_preview(self):
        self._preview = None

    def _set_message(self, text):
        self.message = text
        self._pixmap = None
        self._paint()
        self.changed.emit()

    def _paint(self):
        if self.shared and self._pixmap is not None and not self.session.active():
            self._pixmap = None
            self.message = "Cámara remota\n\nLa sesión de vídeo ya no está activa."
        for label in (self.summary.camera_label if self.summary is not None else None, self._preview):
            if label is None:
                continue
            if self._pixmap is None:
                if label.text() != self.message:
                    label.clear()
                    label.setText(self.message)
                label.setProperty("cameraFrameKey", None)
            else:
                # The label's existing size owns layout; frames never set size hints.
                size = label.size()
                key = (self._pixmap.cacheKey(), size.width(), size.height())
                if label.property("cameraFrameKey") != key:
                    label.setPixmap(self._pixmap.scaled(size, Qt.KeepAspectRatio, Qt.SmoothTransformation))
                    label.setProperty("cameraFrameKey", key)

    @property
    def busy(self):
        return self._reader.running or self._cleaner.running or self._delivering

    @property
    def identity_text(self):
        principal = self.session.principal if self.session else None
        return ("Cuenta API: " + principal.email + " · Sitio: " + self.config.site_key
                if principal and self.config else "Sin cuenta API conectada")

    def open_login(self, parent):
        if self.shared:
            return self.connect_camera()  # No extra email/password form in B.
        if self.busy or self._closing:
            return
        if self.config is None:
            self._set_message("Cámara remota\n\nFalta configurar la API HTTPS, el sitio y el relay."
                              if not self._configuration_error else
                              "Cámara remota\n\nLa configuración API no es válida. No se conectará.")
            return
        if importlib.util.find_spec("aiortc") is None:
            self._set_message("Cámara remota\n\nFalta instalar el receptor opcional de vídeo.\n"
                              "Consulta requirements/camera-receiver.txt.")
            return
        dialog = self._login = CameraLoginDialog(self, parent)
        dialog.show()
        center_on_available_screen(dialog)
        dialog.exec_()
        if dialog.result() != QDialog.Accepted:
            self.stop()
        dialog.password.clear()
        self._login = None
        dialog.deleteLater()

    def submit_login(self, dialog):
        if self.shared or self.busy or self._closing or self.session is None:
            return
        email, password = dialog.email.text().strip(), dialog.password.text()
        dialog.password.clear()
        if not email or not password:
            dialog.feedback.setText("Introduce el correo y la contraseña de tu cuenta API.")
            return
        dialog.submit.setEnabled(False)
        dialog.submit.setText("Conectando…")
        dialog.feedback.setText("Autenticando y solicitando sesión de cámara…")
        generation, session = self._generation, self.session
        session_generation = session.generation
        receiver_factory, relay_origin = self._receiver_factory, self.config.relay_origin
        self._set_message("Cámara remota\n\nConectando de forma segura…")

        def connect():
            session.sign_in(email, password, expected_generation=session_generation)
            grant = session.open_camera(expected_generation=session_generation)
            # TLS trust-store loading belongs off UI too, not in ready().
            return receiver_factory(grant, relay_origin)

        def ready(receiver):
            if generation != self._generation:
                receiver.stop()
                self.changed.emit()
                return
            try:
                self.receiver = receiver
                self.receiver.start()
                self._timer.start()
                self._set_message("Cámara remota\n\nEsperando vídeo del relay…")
                dialog.accept()
            except Exception:
                failed(CameraAPIError())

        def failed(error):
            if generation != self._generation:
                self.changed.emit()
                return
            self.stop()
            text = str(error) if isinstance(error, CameraAPIError) else str(CameraAPIError())
            dialog.feedback.setText(text)
            dialog.submit.setText("Conectar cámara")
            dialog.submit.setEnabled(True)
            self._set_message("Cámara remota\n\n" + text)

        self._reader.start(connect, ready, failed)
        self.changed.emit()

    def connect_camera(self):
        """Admit one B viewer on the existing session; Main supplies its owner."""
        if not self.shared or self.busy or self._closing:
            return False
        if importlib.util.find_spec("aiortc") is None:
            self._set_message("Cámara remota\n\nFalta instalar el receptor opcional de vídeo.\n"
                              "Consulta requirements/camera-receiver.txt.")
            return False
        playback = self.session
        generation, playback_generation = self._generation, playback.generation
        human_generation = playback.session.generation
        factory, relay = self._receiver_factory, self.config.relay_origin

        def connect():
            grant = playback.open_camera(expected_generation=playback_generation,
                                         expected_session_generation=human_generation)
            return factory(grant, relay)

        def ready(receiver):
            self._delivering = True
            try:
                if (generation != self._generation or self._closing or not playback.active()
                        or human_generation != playback.session.generation):
                    receiver.stop()  # It was never started; cannot restore old video.
                    return
                self.receiver = receiver
                try:
                    receiver.start()
                    self._timer.start()
                    self._set_message("Cámara remota\n\nEsperando vídeo del relay…")
                except Exception:
                    failed(CameraAPIError())
            finally:
                self._delivering = False

        def failed(error):
            if generation != self._generation:
                return
            self.stop()
            text = str(error) if isinstance(error, CameraAPIError) else str(CameraAPIError())
            self._set_message("Cámara remota\n\n" + text)

        if not self._reader.start(connect, ready, failed):
            return False
        self._set_message("Cámara remota\n\nConectando con tu sesión actual…")
        return True

    def poll(self):
        if self.receiver is None:
            return
        ticket = self.session.expire_if_due()
        if ticket is not None:
            self.stop(ticket)
            self._set_message("Cámara remota\n\nLa sesión de vídeo expiró o cambió. Puedes reconectar.")
            return
        frame, state = self.receiver.frames.take()
        if state in ("unavailable", "closed", "expired"):
            self.stop()
            self._set_message("Cámara remota\n\nEl vídeo terminó o no está disponible. Puedes reconectar.")
            return
        if frame is not None:
            image = QImage(frame.pixels, frame.width, frame.height, frame.stride, QImage.Format_RGB888).copy()
            self._pixmap = QPixmap.fromImage(image)
            self.message = "Cámara remota · Vídeo recibido"
        self._paint()

    def stop(self, ticket=None):
        self._generation += 1
        self._timer.stop()
        if self.session is not None:
            ticket = self.session.invalidate() if ticket is None else ticket
        receiver, self.receiver = self.receiver, None
        if receiver is not None:
            try:
                receiver.stop()
            except Exception as error:
                log_event(LOGGER, logging.WARNING, "camera.receiver.stop.failed",
                          component="camera_controller", operation="stop_receiver",
                          exception_type=type(error).__name__, outcome="failed")
        self._pixmap = None
        self.message = "Cámara remota\n\nSin sesión segura activa.\nConecta para ver vídeo."
        if self.session is not None:
            if (self.shared and (ticket is not None or receiver is not None)
                    or not self.shared and ticket.pair is not None):
                session = self.session
                generation = self._generation
                def finished(ok):
                    if generation != self._generation:
                        return
                    if not ok:
                        self._set_message("Cámara remota\n\nDesconectada en este equipo.\n"
                                          "No se pudo confirmar el cierre remoto.")
                    self.changed.emit()
                def cleanup():
                    # This owner remains busy until receiver/media cleanup ends.
                    # Only flags/frame removal occur on Qt; joining is worker-only.
                    waiter = getattr(receiver, "wait_stopped", None) if self.shared else None
                    try:
                        if waiter is not None:
                            waiter()
                    finally:
                        ok = session.cleanup(ticket)
                    return ok
                self._cleaner.start(cleanup, finished, lambda error: finished(False))
        self._paint()
        self.changed.emit()
