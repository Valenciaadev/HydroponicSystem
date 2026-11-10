"""One local playback worker; no capture, API password, Core or physical I/O.

Caller supplies a fresh one-use ticket from the SAME human recovery connection.
Socket/boot/scope verified; RGB expires independently of native decode progress.
UI/config composition and automatic ticket renewal/reconnect are separate.
"""
from datetime import datetime
from pathlib import Path
from threading import Event, Lock, Thread
import time
from uuid import UUID

from services.camera_api import CameraAPIError
from services.camera_local_decoder import LocalH264Decoder
from services.camera_local_protocol import (
    InvalidLocalFrame, decode_header, encode_watch, header_length, validate_payload,
    encode_api_hello, decode_api_challenge, encode_api_watch,
)
from services.api_local_camera import APILocalAdmission
from services.local_read_client import LocalCameraTicket, LocalReadError, UnixReadConnection


def local_boot_id():
    try:
        value = Path('/proc/sys/kernel/random/boot_id').read_text(encoding='ascii').strip()
        if str(UUID(value)) != value:
            raise ValueError
        return value
    except (OSError, ValueError, UnicodeError):
        raise CameraAPIError('unavailable') from None


class UnixLocalMediaConnection(UnixReadConnection):
    """Reuse filesystem/peer verification, then bounded binary reads in worker."""
    def __init__(self, path, server_uid, ticket, *, boot_id, monotonic=time.monotonic):
        if type(ticket) is not LocalCameraTicket:
            raise CameraAPIError('invalid_response')
        # Verify shape BEFORE any socket, then verify server BEFORE sending ticket.
        watch = encode_watch(ticket.token)
        self._ticket_scope = (ticket.site_key, ticket.device_key)
        self._boot, self._monotonic = boot_id, monotonic
        self._socket = None
        try:
            if type(boot_id) is not str or str(UUID(boot_id)) != boot_id:
                raise CameraAPIError('invalid_response')
            super().__init__(path, server_uid, .25)
            self._socket.sendall(watch)
        except BaseException:
            self.close()
            raise

    def _read(self, size, deadline):
        received = bytearray()
        while len(received) < size:
            remaining = deadline-self._monotonic()
            if remaining <= 0:
                raise CameraAPIError('unavailable')
            connection = self._socket
            if connection is None:
                raise CameraAPIError('unavailable')
            connection.settimeout(remaining)
            chunk = connection.recv(min(65536, size-len(received)))
            if not chunk:
                raise CameraAPIError('unavailable')
            received.extend(chunk)
        if self._monotonic() >= deadline:
            raise CameraAPIError('unavailable')
        return bytes(received)

    def read_frame(self):
        try:
            # Startup can wait for capture; an old RGB expires independently.
            deadline = self._monotonic()+5
            size = header_length(self._read(4, deadline))
            header = decode_header(self._read(size, deadline), boot_id=self._boot,
                site_key=self._ticket_scope[0], device_key=self._ticket_scope[1],
                now_ms=int(self._monotonic()*1000))
            valid_until = header['deadline_ms']/1000
            payload = self._read(header['bytes'], min(deadline, valid_until))
            validate_payload(header, payload, now_ms=int(self._monotonic()*1000))
            stamp = datetime.fromisoformat(header['captured_at'][:-1]+'+00:00')
            return header['sequence'], stamp, payload, valid_until
        except (OSError, LocalReadError, InvalidLocalFrame, ValueError):
            raise CameraAPIError('unavailable') from None


class LocalCameraReceiver:
    def __init__(self, ticket, path, server_uid, *, decoder_factory=LocalH264Decoder,
                 connector=UnixLocalMediaConnection, boot_loader=local_boot_id):
        if type(ticket) not in (LocalCameraTicket, APILocalAdmission):
            raise CameraAPIError('invalid_response')
        if type(ticket) is LocalCameraTicket:
            encode_watch(ticket.token)
        else:
            if not callable(ticket.issue):
                raise CameraAPIError('invalid_response')
            if connector is UnixLocalMediaConnection:
                connector = UnixAPILocalMediaConnection
        self._ticket, self._path, self._uid = ticket, path, server_uid
        self._connector, self._boot_loader = connector, boot_loader
        self._decoder = decoder_factory()  # no codec import/capture at construction
        self.frames = self._decoder.frames
        self._stop, self._lock = Event(), Lock()
        self._thread = self._connection = None
        self.failure_type = self.failure_phase = None

    def start(self):
        if self._thread is not None or self._stop.is_set():
            raise CameraAPIError('conflict')
        self._thread = Thread(target=self._run, name='hydrobox-local-camera-receiver', daemon=True)
        self._thread.start()

    def stop(self):
        self._stop.set()
        self._decoder.request_stop()  # clears its mailbox immediately, no join/codec on Qt
        with self._lock:
            connection = self._connection
        if connection is not None:
            self._close_connection(connection)  # no exception can escape a Qt stop callback

    def _close_connection(self, connection):
        try:
            connection.close()
        except Exception as error:
            self.failure_type, self.failure_phase = type(error).__name__, 'cleanup'

    def wait_stopped(self):
        if self._thread is not None:
            self._thread.join()  # caller must use its existing background cleanup owner

    @property
    def alive(self):
        return self._thread is not None and self._thread.is_alive()

    def _run(self):
        connection = None
        try:
            if self._stop.is_set():
                return
            self.failure_phase = 'connect'
            boot = self._boot_loader()
            if self._stop.is_set():
                return
            connection = self._connector(self._path, self._uid, self._ticket, boot_id=boot)
            self._ticket = None
            with self._lock:
                self._connection = connection
            while not self._stop.is_set():
                self.failure_phase = 'receive'
                sequence, stamp, payload, valid_until = connection.read_frame()
                if self._stop.is_set():
                    break
                self.failure_phase = 'decode'
                self._decoder.feed(sequence, stamp, payload, valid_until=valid_until)
        except Exception as error:
            self.failure_type = type(error).__name__  # no message, path, token or wire data
        finally:
            self._ticket = None
            if connection is not None:
                self._close_connection(connection)
            with self._lock:
                self._connection = None
            try:
                self._decoder.close()  # native context retired in its owning worker
            except Exception as error:
                self.failure_type, self.failure_phase = type(error).__name__, 'cleanup'
            finally:
                self.frames.finish('closed' if self._stop.is_set() and self.failure_phase != 'cleanup' else 'unavailable')


class UnixAPILocalMediaConnection(UnixLocalMediaConnection):
    """Same frame reader/decoder; admission is bound to this verified peer/boot."""
    def __init__(self, path, server_uid, admission, *, boot_id, monotonic=time.monotonic):
        if type(admission) is not APILocalAdmission or not callable(admission.issue):
            raise CameraAPIError('invalid_response')
        if type(boot_id) is not str or str(UUID(boot_id)) != boot_id:
            raise CameraAPIError('invalid_response')
        self._ticket_scope = (admission.site_key, admission.device_key)
        self._boot, self._monotonic = boot_id, monotonic
        self._provider, self._ready = admission.issue, False
        UnixReadConnection.__init__(self, path, server_uid, .25)

    def read_frame(self):
        if not self._ready:
            try:
                challenge = decode_api_challenge(self.exchange(encode_api_hello(), .25), boot_id=self._boot,
                    site_key=self._ticket_scope[0], device_key=self._ticket_scope[1],
                    now_ms=int(self._monotonic()*1000))
                provider, self._provider = self._provider, None
                proof = provider(challenge['challenge'])
                connection = self._socket
                remaining = challenge['deadline_ms']/1000-self._monotonic()
                if connection is None or remaining <= 0:
                    raise CameraAPIError('cancelled')
                connection.settimeout(min(.25, remaining))
                connection.sendall(encode_api_watch(challenge['challenge'], proof))
                proof = provider = None
                self._ready = True
            except Exception:
                self.close()
                raise CameraAPIError('unavailable') from None
        return super().read_frame()

    def close(self):
        self._provider = None
        super().close()
