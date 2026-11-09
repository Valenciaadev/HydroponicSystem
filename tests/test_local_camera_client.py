"""Explicit v3 shares one human login with readings/control; no media I/O."""
import json
from threading import Thread
import unittest
from uuid import uuid4

from services.local_read_client import (
    CAMERA_SCOPE, CONTROL_SCOPE, SCOPES, LocalCameraControlClient, LocalReadError,
)
from tests.test_local_read_client import Connection, PASSWORD, PRINCIPAL, TOKEN
from tests.test_local_control_client import control_snapshot


class CameraConnection(Connection):
    def __init__(self):
        super().__init__()
        self.response = self.respond
        self.scopes = [*SCOPES, CONTROL_SCOPE, CAMERA_SCOPE]
        self.version = 3
        self.error = None
        self.data = {'ticket': 'lcam-ticket-1.'+'b'*64, 'scope': CAMERA_SCOPE,
                     'site_key': 'university-lab', 'device_key': 'edge_main', 'valid_for_ms': 5000}

    def respond(self, request):
        if self.error:
            return (json.dumps({'v': self.version, 'id': request['id'], 'ok': False,
                                'error': {'code': self.error}})+'\n').encode()
        if request['op'] == 'login':
            data = {'token': TOKEN, 'principal_uuid': PRINCIPAL, 'scopes': self.scopes}
        elif request['op'] == 'camera_ticket':
            data = self.data
        elif request['op'] == 'snapshot':
            data = control_snapshot()
        elif request['op'] == 'logout':
            data = {}
        else:
            data = {'command': {'command_uuid': request['command_uuid'], 'actuator_key': request['actuator_key'],
                               'requested_state': request['state'], 'status': 'received'}}
        return (json.dumps({'v': self.version, 'id': request['id'], 'ok': True, 'data': data})+'\n').encode()


class LocalCameraClientTests(unittest.TestCase):
    def client(self):
        connection = CameraConnection()
        client = LocalCameraControlClient('/run/hydrobox/read.sock', 1000, connector=lambda *args: connection)
        self.addCleanup(client.close)
        return client, connection

    def test_ticket_readings_and_control_share_original_login_token_and_connection(self):
        client, port = self.client()
        client.login(PASSWORD)
        ticket = client.camera_ticket()
        self.assertEqual((ticket.site_key, ticket.device_key), ('university-lab', 'edge_main'))
        self.assertNotIn(ticket.token, repr(ticket))
        self.assertNotIn(TOKEN, repr(ticket))
        client.snapshot()
        self.assertEqual(client.set_state(str(uuid4()), 'fan', 1).status, 'received')
        client.logout()
        self.assertEqual([r['op'] for r in port.requests], ['login', 'camera_ticket', 'snapshot', 'set_state', 'logout'])
        self.assertTrue(all(r['v'] == 3 for r in port.requests))
        self.assertTrue(all(r['token'] == TOKEN for r in port.requests[1:]))

    def test_old_server_version_is_not_retried_or_downgraded_with_password(self):
        client, port = self.client()
        port.version = 2
        with self.assertRaises(LocalReadError):
            client.login(PASSWORD)
        self.assertEqual(len(port.requests), 1)
        self.assertTrue(port.closed)

    def test_camera_scope_does_not_grant_actuator_control(self):
        client, port = self.client()
        port.scopes = [*SCOPES, CAMERA_SCOPE]
        client.login(PASSWORD)
        client.camera_ticket()
        with self.assertRaises(LocalReadError) as error:
            client.set_state(str(uuid4()), 'fan', 1)
        self.assertEqual(error.exception.code, 'blocked')
        self.assertEqual(len(port.requests), 2)

    def test_missing_camera_scope_is_not_an_implicit_read_only_fallback(self):
        client, port = self.client()
        port.scopes = [*SCOPES, CONTROL_SCOPE]
        with self.assertRaises(LocalReadError):
            client.login(PASSWORD)
        self.assertTrue(port.closed)

    def test_malformed_ticket_scope_or_ttl_is_not_forwarded_or_retained(self):
        invalid = ({'ticket': TOKEN}, {'ticket': 'lcam-lease-1.'+'b'*64}, {'scope': CONTROL_SCOPE},
                   {'site_key': '../other'}, {'device_key': True}, {'valid_for_ms': True},
                   {'valid_for_ms': 0}, {'valid_for_ms': 5001}, {'password': 'never-echo'})
        for changes in invalid:
            with self.subTest(changes=changes):
                client, port = self.client()
                client.login(PASSWORD)
                port.data.update(changes)
                with self.assertRaises(LocalReadError) as error:
                    client.camera_ticket()
                self.assertEqual(error.exception.code, 'invalid_response')
                self.assertNotIn('never-echo', str(error.exception))
                self.assertTrue(port.closed)

    def test_busy_ticket_response_keeps_original_session_for_later_automatic_retry(self):
        client, port = self.client()
        client.login(PASSWORD)
        port.error = 'busy'
        with self.assertRaises(LocalReadError) as error:
            client.camera_ticket()
        self.assertEqual(error.exception.code, 'busy')
        self.assertFalse(port.closed)
        port.error = None
        client.camera_ticket()
        client.snapshot()
        self.assertEqual(sum(r['op'] == 'login' for r in port.requests), 1)

    def test_close_during_pending_ticket_discards_late_permission(self):
        client, port = self.client()
        client.login(PASSWORD)
        port.entered.clear()
        port.release.clear()
        output = []
        def run():
            try: output.append(client.camera_ticket())
            except LocalReadError as error: output.append(error.code)
        worker = Thread(target=run)
        worker.start()
        self.assertTrue(port.entered.wait(1))
        client.close()
        worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(output, ['cancelled'])

    def test_before_login_and_after_close_never_request_ticket(self):
        client, port = self.client()
        for closed in (False, True):
            if closed: client.close()
            with self.assertRaises(LocalReadError): client.camera_ticket()
        self.assertEqual(port.requests, [])
