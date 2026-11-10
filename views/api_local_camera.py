"""Native Qt preview on the normal human API identity, using the shared worker."""
import time

from PyQt5.QtCore import Qt
from PyQt5.QtGui import QImage, QPixmap

from services.camera_local_decoder import LocalH264Decoder
from services.camera_local_receiver import LocalCameraReceiver
from views.camera_controller import CameraController


def create_native_receiver(admission, config):
    return LocalCameraReceiver(admission, config.socket_path, config.server_uid,
        decoder_factory=lambda: LocalH264Decoder(expiry_margin=.1))


class APILocalCameraController(CameraController):
    def __init__(self, summary, *, playback, receiver_factory=None, monotonic=time.monotonic):
        super().__init__(summary, playback=playback)
        self._native_factory, self._now = receiver_factory or create_native_receiver, monotonic
        self._wanted = self._paused = False
        self._retry_at = 0.
        self._timer.setInterval(50)
        self._timer.setTimerType(Qt.PreciseTimer)
        self._set_message('Cámara local\n\nConecta para ver vídeo.')

    @property
    def recovery_available(self):
        return self._paused and not self._closing

    def _set_message(self, text):
        super()._set_message(text.replace('Cámara remota', 'Cámara local'))

    def connect_camera(self):
        if self._closing:
            return False
        # A new show can precede delivery/cleanup from an earlier hide. Keep
        # the visible intent, but never overlap a worker or revive its result.
        self._wanted = True
        self._timer.start()
        if self.busy or self.receiver is not None:
            return False
        self._wanted, self._paused = True, False
        self._timer.start()
        playback = self.session
        generation, pg, hg = self._generation, playback.generation, playback.session.generation
        factory, config = self._native_factory, self.config
        def operation():
            admission = playback.open_camera(expected_generation=pg, expected_session_generation=hg)
            return factory(admission, config)
        def ready(receiver):
            self._delivering = True
            try:
                if (self._closing or not self._wanted or generation != self._generation
                        or not playback.active() or playback.session.generation != hg):
                    receiver.stop()
                    return
                self.receiver = receiver
                receiver.start()
                self._set_message('Cámara local\n\nEsperando vídeo autorizado…')
            except Exception:
                failed(None)
            finally:
                self._delivering = False
        def failed(_error):
            if generation == self._generation and not self._closing:
                self._pause()
        self._set_message('Cámara local\n\nConectando con tu sesión actual…')
        return self._reader.start(operation, ready, failed)

    def _pause(self):
        wanted = self._wanted
        super().stop()  # clear RGB now, join this receiver only in existing cleanup worker
        self._wanted, self._paused = wanted, True
        self._retry_at = self._now()+2
        self._set_message('Cámara local\n\nSin imagen autorizada. Intentando recuperar la conexión.\n'
                          'Puedes elegir Recuperación local si el servidor no está disponible.')
        if wanted and not self._closing:
            self._timer.start()

    def poll(self):
        if self._closing or not self._wanted:
            return
        if self.receiver is None:
            if not self.busy and self._now() >= self._retry_at:
                self.connect_camera()
            return
        receiver = self.receiver
        if not self.session.active():
            self._pause()
            return
        frame, state = receiver.frames.take()
        if state in ('unavailable', 'closed') or not receiver.alive:
            self._pause()
            return
        if frame is not None:
            image = QImage(frame.pixels, frame.width, frame.height, frame.stride, QImage.Format_RGB888).copy()
            self._pixmap = QPixmap.fromImage(image)
        if receiver.frames.state != 'live':
            self._pixmap = None
            self.message = 'Cámara local\n\nEsperando imagen autorizada…'
        elif self._pixmap is not None:
            self._paused = False
            self.message = 'Cámara local · Vídeo recibido'
        self._paint()

    def _paint(self):
        self.message = self.message.replace('Cámara remota', 'Cámara local')
        receiver = self.receiver
        for label in (self.summary.camera_label if self.summary is not None else None, self._preview):
            if label is None:
                continue
            scaled = None
            if self._pixmap is not None and receiver is not None:
                scaled = self._pixmap.scaled(label.size(), Qt.KeepAspectRatio, Qt.SmoothTransformation)
            # Recheck AFTER Qt scaling too; an old image cannot cross a lease boundary.
            if (scaled is None or self._closing or not self._wanted or self.receiver is not receiver
                    or not self.session.active() or receiver.frames.state != 'live'):
                self._pixmap = None
                label.clear()
                label.setText(self.message if scaled is None else 'Cámara local\n\nSin imagen autorizada.')
            else:
                label.setPixmap(scaled)

    def stop(self, ticket=None):
        self._wanted = self._paused = False
        super().stop(ticket)
