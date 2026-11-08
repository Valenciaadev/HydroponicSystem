import asyncio
import json
import struct
from pathlib import Path
import unittest
from unittest.mock import AsyncMock, Mock, patch

from hydrobox_edge.camera.local_auth_client import (
    LocalCameraAuthError, UnixLocalCameraAuthClient,
)


TICKET = 'lcam-ticket-1.'+'a'*64
LEASE = 'lcam-lease-1.'+'b'*64


class FakeWriter:
    def __init__(self):
        self.request = None
        self.requests = []
        self.closed = False

    def write(self, wire):
        self.request = json.loads(wire)
        self.requests.append(self.request)

    async def drain(self):
        pass

    def close(self):
        self.closed = True

    async def wait_closed(self):
        pass


class CameraLocalAuthClientTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.now = 10.
        self.client = UnixLocalCameraAuthClient(path=Path('/tmp/test-auth.sock').resolve(), server_uid=0,
            site_key='university-lab', device_key='edge_main', monotonic=lambda: self.now)
        self.addAsyncCleanup(self.client.close)
        self.writer = FakeWriter()
        self.delay = 0
        self.duration = 1000
        self.code = None
        self.token = LEASE
        self.block = None
        self.waiting = asyncio.Event()
        self.corrupt = False
        async def readuntil(_):
            self.waiting.set()
            if self.block is not None:
                await self.block.wait()
            self.now += self.delay
            request = self.writer.request
            if self.corrupt:
                return b'not-json\n'
            response = {'v': 1, 'id': request['id'], 'ok': self.code is None}
            if self.code is not None:
                response['error'] = {'code': self.code}
            else:
                response['data'] = {} if request['op'] == 'release' else {
                    'lease': self.token, 'scope': 'camera.local.read', 'site_key': 'university-lab',
                    'device_key': 'edge_main', 'valid_for_ms': self.duration}
            return (json.dumps(response)+'\n').encode()
        class Reader:
            pass
        self.reader = Reader()
        self.reader.readuntil = readuntil
        async def connect():
            if self.client._writer is None:
                self.client._writer, self.client._reader = self.writer, self.reader
                self.client._channel = object()
        self.connection = patch.object(self.client, '_connect', side_effect=connect)
        self.connect_mock = self.connection.start()
        self.addCleanup(self.connection.stop)

    async def consume(self):
        return await self.client.consume(TICKET, viewer_uid=1000)

    async def test_deadline_is_request_start_not_response_arrival(self):
        self.delay = .20
        lease = await self.consume()
        self.assertEqual(lease.deadline, 11.)
        self.now = 10.999
        self.assertTrue(self.client.authorized(lease))
        self.now = 11.
        self.assertFalse(self.client.authorized(lease))
        self.assertNotIn(TICKET, repr(lease))
        self.assertNotIn(LEASE, repr(lease))

    async def test_small_original_session_budget_is_not_rejuvenated(self):
        self.duration, self.delay = 20, .019
        lease = await self.consume()
        self.assertTrue(self.client.authorized(lease))
        self.now = 10.020
        self.assertFalse(self.client.authorized(lease))

    async def test_response_after_its_granted_budget_is_denied(self):
        self.duration, self.delay = 20, .021
        with self.assertRaises(LocalCameraAuthError) as error:
            await self.consume()
        self.assertEqual(error.exception.code, 'denied')
        self.assertEqual(self.client._leases, {})

    async def test_rpc_total_latency_is_bounded_even_when_transport_returns_success(self):
        self.delay = .250
        with self.assertRaises(LocalCameraAuthError) as error:
            await self.consume()
        self.assertEqual(error.exception.code, 'timeout')
        self.assertTrue(self.writer.closed)

    async def test_renew_replaces_exact_lease_but_cannot_revive_expired_one(self):
        lease = await self.consume()
        self.now += .5
        updated = await self.client.renew(lease)
        self.assertFalse(self.client.authorized(lease))
        self.assertTrue(self.client.authorized(updated))
        self.assertEqual(updated.deadline, 11.5)
        self.now = 11.5
        count = len(self.writer.requests)
        with self.assertRaises(LocalCameraAuthError):
            await self.client.renew(updated)
        self.assertEqual(len(self.writer.requests), count)

    async def test_denied_renew_removes_only_its_viewer_and_does_not_disconnect_another(self):
        lease = await self.consume()
        self.token = 'lcam-lease-1.'+'c'*64
        other = await self.consume()
        self.code = 'denied'
        with self.assertRaises(LocalCameraAuthError):
            await self.client.renew(lease)
        self.assertFalse(self.client.authorized(lease))
        self.assertTrue(self.client.authorized(other))
        self.assertFalse(self.writer.closed)

    async def test_release_invalidates_before_waiting_for_reply(self):
        lease = await self.consume()
        self.block = asyncio.Event()
        self.waiting.clear()
        task = asyncio.create_task(self.client.release(lease))
        await self.waiting.wait()
        self.assertFalse(self.client.authorized(lease))
        self.block.set()
        await task

    async def test_close_cancels_and_drains_pending_rpc_no_late_permission(self):
        self.block = asyncio.Event()
        task = asyncio.create_task(self.consume())
        await self.waiting.wait()
        await self.client.close()
        self.assertTrue(task.done())
        self.assertTrue(task.cancelled())
        self.assertIsNone(self.client._writer)
        self.assertEqual(self.client._leases, {})
        self.assertTrue(self.writer.closed)

    async def test_busy_does_not_queue_or_repeat_another_request(self):
        self.block = asyncio.Event()
        task = asyncio.create_task(self.consume())
        await self.waiting.wait()
        with self.assertRaises(LocalCameraAuthError) as error:
            await self.consume()
        self.assertEqual(error.exception.code, 'busy')
        self.assertEqual(len(self.writer.requests), 1)
        self.block.set()
        await task

    async def test_corrupt_reply_disconnects_and_invalidates_all_its_leases(self):
        lease = await self.consume()
        self.corrupt = True
        with self.assertRaises(LocalCameraAuthError) as error:
            await self.client.renew(lease)
        self.assertEqual(error.exception.code, 'invalid_response')
        self.assertFalse(self.client.authorized(lease))
        self.assertIsNone(self.client._channel)

    async def test_clock_regression_invalidates_leases(self):
        lease = await self.consume()
        self.now = 9.
        self.assertFalse(self.client.authorized(lease))
        self.now = 10.
        self.assertFalse(self.client.authorized(lease))

    async def test_old_lease_cannot_be_renewed_on_a_new_service_connection(self):
        lease = await self.consume()
        await self.client._disconnect()
        with self.assertRaises(LocalCameraAuthError):
            await self.client.renew(lease)
        self.assertEqual(len(self.writer.requests), 1)

    async def test_closed_client_never_reconnects_or_sends_a_ticket(self):
        await self.client.close()
        with self.assertRaises(LocalCameraAuthError) as error:
            await self.consume()
        self.assertEqual(error.exception.code, 'cancelled')
        self.assertEqual(self.writer.requests, [])

    async def test_invalid_ticket_does_not_open_socket_or_send_data(self):
        with self.assertRaises(LocalCameraAuthError) as error:
            await self.client.consume('master-secret-must-not-leak', viewer_uid=1000)
        self.assertEqual(error.exception.code, 'invalid_request')
        self.assertNotIn('master-secret', str(error.exception))
        self.connect_mock.assert_not_called()

    async def test_four_lease_limit_has_no_pending_queue(self):
        for char in 'abcd':
            self.token = 'lcam-lease-1.'+char*64
            await self.consume()
        with self.assertRaises(LocalCameraAuthError) as error:
            await self.consume()
        self.assertEqual(error.exception.code, 'busy')
        self.assertEqual(len(self.writer.requests), 4)

    async def test_real_timeout_drops_connection_without_a_retry(self):
        self.block = asyncio.Event()
        with self.assertRaises(LocalCameraAuthError) as error:
            await asyncio.wait_for(self.consume(), 1)
        self.assertEqual(error.exception.code, 'timeout')
        self.assertEqual(len(self.writer.requests), 1)
        self.assertIsNone(self.client._writer)
        self.assertEqual(self.client._leases, {})

    async def test_close_during_open_drains_operation_and_sends_no_ticket(self):
        opening, release = asyncio.Event(), asyncio.Event()
        async def slow_open():
            opening.set()
            await release.wait()
        self.connect_mock.side_effect = slow_open
        task = asyncio.create_task(self.consume())
        await opening.wait()
        await self.client.close()
        release.set()
        self.assertTrue(task.cancelled())
        self.assertIsNone(self.client._writer)
        self.assertEqual(self.writer.requests, [])

    async def test_wrong_kernel_peer_is_rejected_before_any_ticket_is_written(self):
        self.connection.stop()
        for pid, uid, gid in ((0, 0, 0), (123, 1000, 0), (123, 0, -1)):
            peer = Mock()
            peer.getsockopt.return_value = struct.pack('3i', pid, uid, gid)
            self.writer.get_extra_info = lambda _: peer
            with patch('hydrobox_edge.camera.local_auth_client.sys.platform', 'linux'), \
                 patch('hydrobox_edge.camera.local_auth_client.socket.SO_PEERCRED', 17, create=True), \
                 patch.object(self.client, '_endpoint', return_value=(1, 2)), \
                 patch('hydrobox_edge.camera.local_auth_client.asyncio.open_unix_connection',
                       new=AsyncMock(return_value=(self.reader, self.writer)), create=True):
                with self.assertRaises(LocalCameraAuthError) as error:
                    await self.consume()
            self.assertEqual(error.exception.code, 'untrusted')
            self.assertEqual(self.writer.requests, [])

    async def test_replaced_endpoint_inode_is_rejected_before_any_ticket_is_written(self):
        self.connection.stop()
        peer = Mock()
        peer.getsockopt.return_value = struct.pack('3i', 123, 0, 0)
        self.writer.get_extra_info = lambda _: peer
        with patch('hydrobox_edge.camera.local_auth_client.sys.platform', 'linux'), \
             patch('hydrobox_edge.camera.local_auth_client.socket.SO_PEERCRED', 17, create=True), \
             patch.object(self.client, '_endpoint', side_effect=[(1, 2), (1, 3)]), \
             patch('hydrobox_edge.camera.local_auth_client.asyncio.open_unix_connection',
                   new=AsyncMock(return_value=(self.reader, self.writer)), create=True):
            with self.assertRaises(LocalCameraAuthError) as error:
                await self.consume()
        self.assertEqual(error.exception.code, 'untrusted')
        self.assertEqual(self.writer.requests, [])
