"""Optional recovery playback owner; same human channel, no extra login/capture."""
import time

from PyQt5.QtCore import QObject, QTimer, Qt, pyqtSignal

from services.camera_local_decoder import LocalH264Decoder
from services.camera_local_receiver import LocalCameraReceiver
from views.background import BackgroundCall


def create_local_receiver(ticket, path, uid):
    # Retire RGB 100ms early, reserving two UI poll periods. Never extend a lease.
    return LocalCameraReceiver(ticket, path, uid,
        decoder_factory=lambda: LocalH264Decoder(expiry_margin=.1))


class LocalCameraPlayback(QObject):
    updated = pyqtSignal()

    def __init__(self, owner, *, receiver_factory=create_local_receiver, monotonic=time.monotonic):
        super().__init__(owner)
        self.owner, self._factory, self._now = owner, receiver_factory, monotonic
        self.receiver = None
        self._closed = self._wanted = self._waiting_ticket = False
        self._retry_at = 0
        self._cleaner = BackgroundCall(self)
        self._cleaner.finished.connect(self._changed)
        self._timer = QTimer(self)
        self._timer.setTimerType(Qt.PreciseTimer)
        self._timer.setInterval(50)
        self._timer.timeout.connect(self.poll)
        owner.changed.connect(self.poll)
        owner.camera_ticket_finished.connect(self._ticket_ready)

    @property
    def busy(self):
        return self._cleaner.running

    def _changed(self):
        self.updated.emit()
        self.owner.changed.emit()  # lifecycle owner may now retire us

    def set_visible(self, visible):
        if self._closed:
            return
        self._wanted = bool(visible)
        if self._wanted:
            self._timer.start()
        else:
            self._timer.stop()
        self.poll()

    def poll(self):
        eligible = not self._closed and self._wanted and self.owner.camera_available
        if not eligible:
            self._waiting_ticket = False
            self._retire_receiver()
        elif self.receiver is not None:
            if not self.receiver.alive:
                self._retire_receiver()
        elif not self.busy and not self._waiting_ticket and self._now() >= self._retry_at:
            self._waiting_ticket = True
            if not self.owner.request_camera_ticket():
                self._waiting_ticket = False
        self.updated.emit()  # Qt takes at most one RGB; no per-frame queued signal

    def _ticket_ready(self, ticket):
        self._waiting_ticket = False
        self._retry_at = self._now()+1
        if (ticket is None or self._closed or not self._wanted or not self.owner.camera_available
                or self.busy or self.receiver is not None):
            self.updated.emit()
            return
        receiver = None
        try:
            config = self.owner.config
            receiver = self._factory(ticket, config.camera_socket_path, config.camera_server_uid)
            self.receiver = receiver
            receiver.start()
        except Exception:
            # Playback failure cannot close the crop, API or original human session.
            if receiver is not None:
                self.receiver = receiver
                self._retire_receiver()
        self.updated.emit()

    def _retire_receiver(self):
        receiver, self.receiver = self.receiver, None
        if receiver is None:
            return
        receiver.stop()  # invalidate RGB now; native join belongs to background
        self._retry_at = self._now()+1
        self._cleaner.start(receiver.wait_stopped, lambda _: None, lambda _: None)

    def close(self):
        self._closed, self._wanted = True, False
        self._timer.stop()
        self._retire_receiver()
        self.updated.emit()
