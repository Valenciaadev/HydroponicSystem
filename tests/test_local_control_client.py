import json
import unittest
from uuid import uuid4

from services.local_read_client import LocalControlClient, LocalReadError, CONTROL_SCOPE, SCOPES
from tests.test_local_read_client import Connection, PASSWORD, TOKEN, PRINCIPAL, snapshot


def control_snapshot(command=None):
    return {**snapshot(), 'control': {'authority': [
        {'actuator_key': key, 'mode': 'automatic', 'remaining_ms': 0, 'clock_status': 'not_required'}
        for key in ('fan', 'led_lamp', 'water_pump')], 'command': command}}


class ControlConnection(Connection):
    def __init__(self):
        super().__init__()
        self.command = None
        self.scopes = [*SCOPES, CONTROL_SCOPE]
        self.fail = None

    def exchange(self, wire, timeout):
        request = json.loads(wire)
        self.requests.append(request)
        if self.fail is not None:
            return self.fail(request)
        if request['op'] == 'login':
            data = {'token': TOKEN, 'principal_uuid': PRINCIPAL, 'scopes': self.scopes}
        elif request['op'] == 'snapshot':
            data = control_snapshot(self.command)
        elif request['op'] == 'logout':
            data = {}
        else:
            if request['op'] == 'set_state':
                self.command = {'command_uuid': request['command_uuid'], 'actuator_key': request['actuator_key'],
                                'requested_state': request['state'], 'status': 'received'}
            data = {'command': self.command}
        return (json.dumps({'v': 2, 'id': request['id'], 'ok': True, 'data': data})+'\n').encode()


class LocalControlClientTests(unittest.TestCase):
    def client(self):
        port = ControlConnection()
        client = LocalControlClient('/run/hydrobox/read.sock', 1000, connector=lambda *args: port)
        self.addCleanup(client.close)
        return client, port

    def test_one_write_and_read_status_never_change_reported_values_or_repeat(self):
        client, port = self.client()
        self.assertIn(CONTROL_SCOPE, client.login(PASSWORD).scopes)
        identifier = str(uuid4())
        result = client.set_state(identifier, 'fan', 1)
        self.assertEqual(result.status, 'received')
        self.assertEqual(client.command_status(identifier), result)
        data = client.snapshot()
        self.assertEqual(data.command, result)
        self.assertTrue(all(a.reported_state is None for a in data.actuators))
        self.assertEqual([r['op'] for r in port.requests], ['login', 'set_state', 'command_status', 'snapshot'])
        self.assertTrue(all(r['v'] == 2 for r in port.requests))

    def test_read_only_grant_never_emits_control(self):
        client, port = self.client()
        port.scopes = list(SCOPES)
        client.login(PASSWORD)
        with self.assertRaises(LocalReadError) as error:
            client.set_state(str(uuid4()), 'fan', 1)
        self.assertEqual(error.exception.code, 'blocked')
        self.assertEqual(len(port.requests), 1)
        client.snapshot()

    def test_invalid_actuator_state_or_uuid_never_reaches_socket(self):
        client, port = self.client()
        client.login(PASSWORD)
        for actuator, state, identifier in (('flora_micro_pump', 1, str(uuid4())), ('fan', True, str(uuid4())), ('fan', 1, 'bad')):
            with self.subTest(actuator=actuator, state=state), self.assertRaises(LocalReadError):
                client.set_state(identifier, actuator, state)
        self.assertEqual(len(port.requests), 1)

    def test_timeout_or_mismatched_command_is_not_retried_and_closes_channel(self):
        for malformed in (True, False):
            client, port = self.client()
            client.login(PASSWORD)

            def fail(request):
                if not malformed:
                    raise LocalReadError('timeout')
                return (json.dumps({'v':2, 'id':request['id'], 'ok':True, 'data':{'command':{
                    'command_uuid':str(uuid4()), 'actuator_key':'fan', 'requested_state':1, 'status':'received'}}})+'\n').encode()

            port.fail = fail
            with self.assertRaises(LocalReadError):
                client.set_state(str(uuid4()), 'fan', 1)
            self.assertEqual(len([r for r in port.requests if r['op']=='set_state']), 1)
            self.assertTrue(port.closed)

    def test_blocked_order_keeps_read_channel(self):
        client, port = self.client()
        client.login(PASSWORD)
        port.fail = lambda r: (json.dumps({'v':2, 'id':r['id'], 'ok':False, 'error':{'code':'blocked'}})+'\n').encode()
        with self.assertRaises(LocalReadError):
            client.set_state(str(uuid4()), 'fan', 0)
        self.assertFalse(port.closed)
        port.fail = None
        client.snapshot()

    def test_strict_snapshot_authority_and_result_types(self):
        for mutate in (lambda data: data['control']['authority'][0].update(remaining_ms=True),
                       lambda data: data['control']['authority'][0].update(actuator_key='flora_bloom_pump'),
                       lambda data: data['control'].update(command={'command_uuid':str(uuid4()), 'actuator_key':'fan', 'requested_state':True, 'status':'completed'})):
            client, port = self.client()
            client.login(PASSWORD)
            data = control_snapshot()
            mutate(data)
            port.fail = lambda r: (json.dumps({'v':2, 'id':r['id'], 'ok':True, 'data':data})+'\n').encode()
            with self.assertRaises(LocalReadError):
                client.snapshot()

    def test_v1_response_never_causes_automatic_downgrade_or_secret_replay(self):
        client, port = self.client()
        port.fail = lambda r: (json.dumps({'v':1, 'id':None, 'ok':False, 'error':{'code':'invalid_request'}})+'\n').encode()
        with self.assertRaises(LocalReadError):
            client.login(PASSWORD)
        self.assertEqual(len(port.requests), 1)
        self.assertTrue(port.closed)
