"""Linux PTYs only: never discover/open USB, ACM or other physical hardware."""

import asyncio
import errno
import os
import sys
import tempfile
import threading
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.serial.pyserial_transport import PySerialTransport
from hydrobox_edge.domain.errors import ConfigurationError, PermanentAdapterError, ProtocolViolation, TransientAdapterError


class NativeSerialConfigurationTests(unittest.IsolatedAsyncioTestCase):
    async def test_constructor_never_opens_device_and_close_is_idempotent(self):
        def forbidden(**unused):
            self.fail('constructor opened a device')
        transport = PySerialTransport('/dev/fixture-no-open', baudrate=9600, dtr=False, rts=False, serial_factory=forbidden)
        self.assertFalse(transport.connected)
        await transport.close()
        await transport.close()

    async def test_device_urls_relative_paths_and_implicit_line_states_are_rejected(self):
        for path in ('loop://', 'rfc2217://fixture', 'COM3', '/tmp/fixture', '/dev/../tmp/fixture', '/dev/fixture\x00'):
            with self.subTest(path=path), self.assertRaises(ConfigurationError):
                PySerialTransport(path, baudrate=9600, dtr=False, rts=False)
        for kwargs in ({'baudrate': True, 'dtr': False, 'rts': False},
                       {'baudrate': 9600, 'dtr': None, 'rts': False},
                       {'baudrate': 9600, 'dtr': False, 'rts': 0}):
            with self.subTest(kwargs=kwargs), self.assertRaises(ConfigurationError):
                PySerialTransport('/dev/fixture', **kwargs)

    async def test_nonlinux_connect_fails_before_any_device_operation(self):
        transport = PySerialTransport('/dev/fixture-no-open', baudrate=9600, dtr=False, rts=False)
        with patch('sys.platform', 'win32'), self.assertRaises(ConfigurationError):
            await transport.connect()


class PySerialPtyFixture:
    async def asyncSetUp(self):
        self.master, slave = os.openpty()
        self.port = os.ttyname(slave)
        os.close(slave)
        os.set_blocking(self.master, False)
        self.addCleanup(self.close_master)
        self.transport = self.make_transport()
        self.addAsyncCleanup(self.transport.close)
        await self.transport.connect()
        await self.transport.handshake()

    def close_master(self):
        if self.master is not None:
            os.close(self.master)
            self.master = None

    def make_transport(self, **options):
        return PySerialTransport(self.port, baudrate=9600, dtr=False, rts=False, **options)

    async def read_master(self):
        loop = asyncio.get_running_loop()
        ready = loop.create_future()
        def readable():
            if not ready.done():
                ready.set_result(None)
        loop.add_reader(self.master, readable)
        try:
            await asyncio.wait_for(ready, 2)
        finally:
            loop.remove_reader(self.master)
        return os.read(self.master, 4096)


@unittest.skipUnless(sys.platform == 'linux', 'native serial PTY requires Linux')
class PySerialPtyTests(PySerialPtyFixture, unittest.IsolatedAsyncioTestCase):
    async def test_exact_nonblocking_offer_and_fragmented_bounded_read(self):
        await self.transport.send(b'fixture-bytes\n')
        self.assertEqual(await self.read_master(), b'fixture-bytes\n')
        stream = self.transport.events()
        self.addAsyncCleanup(stream.aclose)
        reading = asyncio.create_task(anext(stream))
        os.write(self.master, b'fragment')
        self.assertEqual(await asyncio.wait_for(reading, 2), b'fragment')
        os.write(self.master, b'x'*600)
        self.assertEqual(len(await asyncio.wait_for(anext(stream), 2)), 512)
        self.assertEqual(len(await asyncio.wait_for(anext(stream), 2)), 88)

    async def test_only_one_reader_and_close_wakes_pending_iterator(self):
        first = self.transport.events()
        self.addAsyncCleanup(first.aclose)
        reading = asyncio.create_task(anext(first))
        await asyncio.sleep(0)
        second = self.transport.events()
        with self.assertRaises(ProtocolViolation):
            await anext(second)
        await self.transport.close()
        with self.assertRaises(StopAsyncIteration):
            await asyncio.wait_for(reading, 2)
        await asyncio.wait_for(self.transport.wait_until_disconnected(), 2)

    async def test_cancelled_reader_releases_ownership_for_a_new_reader(self):
        first = self.transport.events()
        reading = asyncio.create_task(anext(first))
        await asyncio.sleep(0)
        reading.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await reading
        await first.aclose()
        second = self.transport.events()
        self.addAsyncCleanup(second.aclose)
        reading = asyncio.create_task(anext(second))
        os.write(self.master, b'new-reader')
        self.assertEqual(await asyncio.wait_for(reading, 2), b'new-reader')

    async def test_reopen_generation_prevents_old_iterator_releasing_new_reader(self):
        first = self.transport.events()
        os.write(self.master, b'old')
        self.assertEqual(await asyncio.wait_for(anext(first), 2), b'old')
        await self.transport.close()
        await self.transport.connect()
        await self.transport.handshake()
        second = self.transport.events()
        self.addAsyncCleanup(second.aclose)
        reading = asyncio.create_task(anext(second))
        await asyncio.sleep(0)
        await first.aclose()
        with self.assertRaises(ProtocolViolation):
            await anext(self.transport.events())
        os.write(self.master, b'new')
        self.assertEqual(await asyncio.wait_for(reading, 2), b'new')

    async def test_partial_write_disconnects_without_resending_remaining_bytes(self):
        native_write = os.write
        def partial(fd, payload):
            return native_write(fd, payload[:2])
        with patch('hydrobox_edge.adapters.serial.pyserial_transport.os.write', side_effect=partial) as offered:
            with self.assertRaisesRegex(TransientAdapterError, 'partial'):
                await self.transport.send(b'fixture-partial')
            self.assertEqual(offered.call_count, 1)
        self.assertFalse(self.transport.connected)
        self.assertEqual(await self.read_master(), b'fi')
        with self.assertRaises(TransientAdapterError):
            await self.transport.send(b'fixture-partial')

    async def test_eagain_or_device_error_offers_once_and_never_spins_or_retries(self):
        for error in (BlockingIOError(errno.EAGAIN, 'fixture-full'), OSError(errno.EIO, 'fixture-disconnected')):
            with self.subTest(error=error.errno):
                await self.transport.close()
                await self.transport.connect()
                await self.transport.handshake()
                with patch('hydrobox_edge.adapters.serial.pyserial_transport.os.write', side_effect=error) as offered:
                    with self.assertRaises(TransientAdapterError):
                        await asyncio.wait_for(self.transport.send(b'fixture'), 2)
                    self.assertEqual(offered.call_count, 1)
                self.assertFalse(self.transport.connected)

    async def test_invalid_write_never_touches_descriptor_or_disconnects_valid_port(self):
        with patch('hydrobox_edge.adapters.serial.pyserial_transport.os.write') as offered:
            for payload in (b'', b'x'*513, 'text', bytearray(b'bytes')):
                with self.subTest(payload_type=type(payload)), self.assertRaises(ProtocolViolation):
                    await self.transport.send(payload)
            offered.assert_not_called()
        self.assertTrue(self.transport.connected)

    async def test_peer_hangup_ends_reader_and_reports_disconnect(self):
        stream = self.transport.events()
        self.addAsyncCleanup(stream.aclose)
        reading = asyncio.create_task(anext(stream))
        await asyncio.sleep(0)
        self.close_master()
        with self.assertRaises((StopAsyncIteration, TransientAdapterError)):
            await asyncio.wait_for(reading, 2)
        await asyncio.wait_for(self.transport.wait_until_disconnected(), 2)

    async def test_exclusive_open_is_released_after_close(self):
        second = self.make_transport()
        self.addAsyncCleanup(second.close)
        with self.assertRaises(TransientAdapterError):
            await second.connect()
        self.assertIsNone(second._backend)
        await self.transport.close()
        await second.connect()
        await second.handshake()
        await second.send(b'next-owner')
        self.assertEqual(await self.read_master(), b'next-owner')

    async def test_regular_dev_file_is_rejected_before_serial_factory(self):
        with tempfile.TemporaryDirectory(prefix='hydrobox-serial-fixture-', dir='/dev/shm') as directory:
            path = directory+'/regular-file'
            with open(path, 'wb') as handle:
                handle.write(b'original')
            def forbidden(**unused):
                self.fail('serial factory opened a regular file')
            transport = PySerialTransport(path, baudrate=9600, dtr=False, rts=False, serial_factory=forbidden)
            with self.assertRaises(PermanentAdapterError):
                await transport.connect()
            with open(path, 'rb') as handle:
                self.assertEqual(handle.read(), b'original')

    async def test_blocking_descriptor_is_closed_before_it_can_offer_bytes(self):
        await self.transport.close()
        with patch('hydrobox_edge.adapters.serial.pyserial_transport.os.get_blocking', return_value=True):
            with self.assertRaises(PermanentAdapterError):
                await self.transport.connect()
        self.assertFalse(self.transport.connected)
        self.assertIsNone(self.transport._backend)
        self.assertIsNone(self.transport._fd)

    async def test_close_during_slow_open_never_publishes_a_late_connection(self):
        from serial import Serial
        started, release = asyncio.Event(), threading.Event()
        loop = asyncio.get_running_loop()
        captured = []
        def factory(**kwargs):
            backend = Serial(**kwargs)
            captured.append(backend)
            native_open = backend.open
            def delayed():
                loop.call_soon_threadsafe(started.set)
                if not release.wait(3):
                    raise RuntimeError('fixture release missing')
                native_open()
            backend.open = delayed
            return backend
        await self.transport.close()
        transport = self.make_transport(serial_factory=factory)
        self.addAsyncCleanup(transport.close)
        opening = asyncio.create_task(transport.connect())
        await asyncio.wait_for(started.wait(), 2)
        closing = asyncio.create_task(transport.close())
        try:
            await asyncio.sleep(0)
            self.assertFalse(transport.connected)
            self.assertFalse(closing.done())
        finally:
            release.set()
        with self.assertRaises(TransientAdapterError):
            await asyncio.wait_for(opening, 2)
        await asyncio.wait_for(closing, 2)
        self.assertFalse(transport.connected)
        self.assertFalse(captured[0].is_open)
        self.assertIsNone(transport._backend)

    async def test_cancelled_open_drains_late_handle_and_closes_it_once(self):
        from serial import Serial
        started, release = asyncio.Event(), threading.Event()
        loop = asyncio.get_running_loop()
        captured = []
        def factory(**kwargs):
            backend = Serial(**kwargs)
            captured.append(backend)
            native_open = backend.open
            def delayed():
                loop.call_soon_threadsafe(started.set)
                if not release.wait(3):
                    raise RuntimeError('fixture release missing')
                native_open()
            backend.open = delayed
            return backend
        await self.transport.close()
        transport = self.make_transport(serial_factory=factory)
        self.addAsyncCleanup(transport.close)
        opening = asyncio.create_task(transport.connect())
        try:
            await asyncio.wait_for(started.wait(), 2)
            opening.cancel()
            await asyncio.sleep(0)
            opening.cancel()
            await asyncio.sleep(0)
            self.assertFalse(opening.done())
        finally:
            release.set()
        with self.assertRaises(asyncio.CancelledError):
            await asyncio.wait_for(opening, 2)
        self.assertFalse(transport.connected)
        self.assertFalse(captured[0].is_open)
        self.assertIsNone(transport._backend)

    async def test_cancelled_close_drains_native_work_before_returning(self):
        backend = self.transport._backend
        native_close = backend.close
        started, release = asyncio.Event(), threading.Event()
        loop = asyncio.get_running_loop()
        def delayed():
            loop.call_soon_threadsafe(started.set)
            if not release.wait(3):
                raise RuntimeError('fixture release missing')
            native_close()
        backend.close = delayed
        closing = asyncio.create_task(self.transport.close())
        try:
            await asyncio.wait_for(started.wait(), 2)
            closing.cancel()
            await asyncio.sleep(0)
            closing.cancel()
            await asyncio.sleep(0)
            self.assertFalse(closing.done())
        finally:
            release.set()
        with self.assertRaises(asyncio.CancelledError):
            await asyncio.wait_for(closing, 2)
        backend.close = native_close
        self.assertFalse(backend.is_open)
        self.assertIsNone(self.transport._backend)

    async def test_close_failure_keeps_handle_for_explicit_cleanup_retry(self):
        backend = self.transport._backend
        native_close = backend.close
        calls = 0
        def fail_once():
            nonlocal calls
            calls += 1
            if calls == 1:
                raise OSError('fixture close failed')
            native_close()
        backend.close = fail_once
        with self.assertRaises(OSError):
            await self.transport.close()
        self.assertIs(self.transport._backend, backend)
        self.assertFalse(self.transport.connected)
        await self.transport.close()
        backend.close = native_close
        self.assertEqual(calls, 2)
        self.assertFalse(backend.is_open)
        self.assertIsNone(self.transport._backend)
