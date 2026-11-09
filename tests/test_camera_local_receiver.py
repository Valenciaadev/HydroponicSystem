"""Bounded local reads and receiver lifecycle; synthetic AUs, no capture."""
from datetime import datetime, timezone
import json
from pathlib import Path
import struct
from threading import Event, Thread
import time
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from services.camera_api import CameraAPIError
from services.camera_local_decoder import LocalH264Decoder
from services.camera_local_protocol import encode_header
from services.camera_local_receiver import LocalCameraReceiver, UnixLocalMediaConnection
from services.camera_media import RGBFrame
from services.local_read_client import LocalCameraTicket, LocalReadError


BOOT = '11111111-1111-4111-8111-111111111111'
SCOPE = {'boot_id': BOOT, 'site_key': 'university-lab', 'device_key': 'edge_main'}
TICKET = LocalCameraTicket('lcam-ticket-1.'+'a'*64, SCOPE['site_key'], SCOPE['device_key'])
NOW = datetime(2026, 11, 8, tzinfo=timezone.utc)
IDR = b'\x00\x00\x01\x67synthetic\x00\x00\x01\x68synthetic\x00\x00\x01\x65synthetic'
RGB = RGBFrame(2, 2, 6, b'x'*12)


def packet(payload=b'xyz', **changes):
    header = {'v': 1, 'codec': 'h264-annexb', 'sequence': 7,
              'captured_at': '2026-11-08T00:00:00.000000Z', 'bytes': len(payload),
              'deadline_ms': 11000, **SCOPE, **changes}
    return encode_header(header, **SCOPE, now_ms=10000)+payload


class WireSocket:
    def __init__(self, wire):
        self.wire = bytearray(wire)
        self.sent, self.sizes, self.timeouts = [], [], []
        self.chunk = 65536
        self.on_receive = lambda: None
        self.closed = False
    def sendall(self, wire): self.sent.append(wire)
    def settimeout(self, timeout): self.timeouts.append(timeout)
    def recv(self, size):
        self.sizes.append(size)
        self.on_receive()
        size = min(size, self.chunk)
        data = bytes(self.wire[:size])
        del self.wire[:size]
        return data
    def shutdown(self, _): pass
    def close(self): self.closed = True


class LocalMediaConnectionTests(unittest.TestCase):
    def connect(self, raw, **options):
        self.now = 10.
        self.socket = WireSocket(raw)
        def connect(owner, *args): owner._socket = self.socket
        with patch('services.camera_local_receiver.UnixReadConnection.__init__', new=connect):
            connection = UnixLocalMediaConnection('/run/hydrobox/media.sock', 1001, TICKET,
                boot_id=options.get('boot_id', BOOT), monotonic=lambda: self.now)
        self.addCleanup(connection.close)
        return connection

    def test_one_watch_and_fragmented_binary_frame_preserve_original_deadline(self):
        connection = self.connect(packet())
        self.socket.chunk = 1
        sequence, stamp, data, expiry = connection.read_frame()
        self.assertEqual((sequence, stamp, data, expiry), (7, NOW, b'xyz', 11.))
        self.assertEqual(json.loads(self.socket.sent[0]), {'v': 1, 'op': 'watch', 'ticket': TICKET.token})
        self.assertEqual(len(self.socket.sent), 1)

    def test_oversized_header_is_rejected_after_only_four_prefix_bytes(self):
        connection = self.connect(struct.pack('!I', 513)+b'x'*1000)
        with self.assertRaises(CameraAPIError): connection.read_frame()
        self.assertEqual(self.socket.sizes, [4])
        self.assertEqual(len(self.socket.wire), 1000)

    def test_wrong_boot_or_scope_is_rejected_before_reading_payload(self):
        for changes in ({'boot_id': '22222222-2222-4222-8222-222222222222'},
                        {'site_key': 'other-site'}, {'device_key': 'other-device'}):
            header = {'v': 1, 'codec': 'h264-annexb', 'sequence': 0, 'captured_at': '2026-11-08T00:00:00.000000Z',
                      'bytes': 3, 'deadline_ms': 11000, **SCOPE, **changes}
            raw = json.dumps(header).encode()
            connection = self.connect(struct.pack('!I', len(raw))+raw+b'xyz')
            with self.assertRaises(CameraAPIError): connection.read_frame()
            self.assertEqual(self.socket.wire, b'xyz')

    def test_payload_arriving_after_original_permission_is_not_returned(self):
        connection = self.connect(packet())
        def advance():
            if len(self.socket.sizes) == 3: self.now = 11.
        self.socket.on_receive = advance
        with self.assertRaises(CameraAPIError): connection.read_frame()

    def test_slow_drip_cannot_renew_total_read_deadline_per_recv(self):
        connection = self.connect(packet())
        self.socket.chunk = 1
        self.socket.on_receive = lambda: setattr(self, 'now', self.now+.1)
        with self.assertRaises(CameraAPIError): connection.read_frame()
        self.assertLess(len(self.socket.sizes), 60)

    def test_truncated_payload_does_not_become_empty_rgb(self):
        connection = self.connect(packet()[:-1])
        with self.assertRaises(CameraAPIError): connection.read_frame()

    def test_untrusted_endpoint_receives_no_ticket_and_malformed_ticket_opens_nothing(self):
        with patch('services.camera_local_receiver.UnixReadConnection.__init__',
                   side_effect=LocalReadError('untrusted')) as connect:
            with self.assertRaises(LocalReadError):
                UnixLocalMediaConnection('/run/hydrobox/media.sock', 1001, TICKET, boot_id=BOOT)
            connect.assert_called_once()
        with patch('services.camera_local_receiver.UnixReadConnection.__init__') as connect:
            with self.assertRaises(ValueError):
                UnixLocalMediaConnection('/run/hydrobox/media.sock', 1001,
                    LocalCameraTicket('master-token', 'university-lab', 'edge_main'), boot_id=BOOT)
            connect.assert_not_called()


class PlaybackPort:
    def __init__(self):
        self.closed = False
        self.reads = 0
        self.wake = Event()
    def read_frame(self):
        self.reads += 1
        if self.reads == 1:
            return 0, NOW, IDR, time.monotonic()+.9
        if not self.wake.wait(3): raise RuntimeError('fixture was not closed')
        raise OSError('closed synthetic socket')
    def close(self):
        self.closed = True
        self.wake.set()


class LocalCameraReceiverTests(unittest.TestCase):
    def receiver(self, **options):
        self.port = PlaybackPort()
        self.backend = SimpleNamespace(decode=Mock(return_value=RGB))
        factory = lambda: LocalH264Decoder(backend_factory=lambda: self.backend, now_utc=lambda: NOW)
        receiver = LocalCameraReceiver(TICKET, '/run/hydrobox/media.sock', 1001,
            decoder_factory=factory, connector=options.get('connector', lambda *args, **kwargs: self.port),
            boot_loader=lambda: BOOT)
        def cleanup():
            receiver.stop()
            self.port.close()
            receiver.wait_stopped()
        self.addCleanup(cleanup)
        return receiver

    def test_constructor_and_stop_before_start_do_not_connect_or_load_codec(self):
        connector = Mock()
        receiver = self.receiver(connector=connector)
        connector.assert_not_called()
        self.backend.decode.assert_not_called()
        receiver.stop()
        with self.assertRaises(CameraAPIError): receiver.start()
        self.assertEqual(receiver.frames.take(), (None, 'closed'))

    def test_worker_passes_expiry_and_stop_unblocks_receive_without_native_work_on_caller(self):
        receiver = self.receiver()
        ready = Event()
        self.backend.decode.side_effect = lambda _: (ready.set() or RGB)
        receiver.start()
        self.assertTrue(ready.wait(2))
        # Join barrier is exercised after requesting stop, never in a Qt callback.
        receiver.stop()
        receiver.wait_stopped()
        self.assertFalse(receiver.alive)
        self.assertTrue(self.port.closed)
        self.assertIsNone(receiver._ticket)
        self.assertEqual(receiver.frames.take(), (None, 'closed'))

    def test_close_during_connect_retires_late_owned_connection_without_late_rgb(self):
        entered, release = Event(), Event()
        def connect(*args, **kwargs):
            entered.set()
            if not release.wait(2): raise RuntimeError('fixture timeout')
            return self.port
        receiver = self.receiver(connector=connect)
        receiver.start()
        self.assertTrue(entered.wait(1))
        receiver.stop()
        release.set()
        receiver.wait_stopped()
        self.assertTrue(self.port.closed)
        self.assertEqual(self.port.reads, 0)
        self.assertEqual(receiver.frames.take(), (None, 'closed'))

    def test_connect_failure_is_sanitized_and_not_retried_with_retained_ticket(self):
        connector = Mock(side_effect=RuntimeError('private path ticket master password'))
        receiver = self.receiver(connector=connector)
        receiver.start()
        receiver.wait_stopped()
        self.assertEqual(receiver.failure_type, 'RuntimeError')
        self.assertEqual(receiver.frames.take(), (None, 'unavailable'))
        self.assertIsNone(receiver._ticket)
        connector.assert_called_once()

    def test_socket_cleanup_error_does_not_escape_stop_or_skip_decoder_retirement(self):
        receiver = self.receiver()
        ready = Event()
        self.backend.decode.side_effect = lambda _: (ready.set() or RGB)
        original = self.port.close
        calls = []
        def close():
            calls.append(1)
            if len(calls) == 1:
                raise RuntimeError('private socket path must not escape stop')
            original()
        self.port.close = close
        receiver.start()
        self.assertTrue(ready.wait(1))
        receiver.stop()  # no propagated provider diagnostic or exception on caller
        self.port.wake.set()
        receiver.wait_stopped()
        self.assertTrue(self.port.closed)
        self.assertIsNone(receiver._decoder._backend)
        self.assertIsNone(receiver.frames.take()[0])
