import copy
from dataclasses import FrozenInstanceError
import json
from pathlib import Path
import threading
import unittest

from services.local_policy_client import (
    LocalCalendarDefinition, LocalPolicyClient, LocalSmartDefinition, POLICY_SCOPE,
)
from services.local_read_client import CAMERA_SCOPE, CONTROL_SCOPE, SCOPES, LocalReadError
from tests.test_local_read_client import Connection, PASSWORD, TOKEN, PRINCIPAL, NOW, snapshot


GOLDEN = json.loads((Path(__file__).resolve().parents[1]/'protocol'/'automation'/'v1'/
                     'golden_definitions.json').read_text())['definitions']


def smart():
    return dict(rule_uuid=PRINCIPAL, version=1, sensor_key='air_temperature', direction='above',
                threshold=30, hysteresis=2, debounce_seconds=30, cooldown_seconds=300,
                freshness_seconds=60, priority=50, actuator_key='fan', actuator_type='fan',
                active_state=1, inactive_state=0, is_enabled=True)


class PolicyConnection(Connection):
    def __init__(self):
        super().__init__()
        self.failure = None
        self.scopes = [*SCOPES, POLICY_SCOPE]
        self.page = dict(collection='automations', revision='a'*64,
                         items=[dict(definition=copy.deepcopy(GOLDEN[0]), received_at=NOW)], next_after=None)

    def exchange(self, wire, timeout):
        request = json.loads(wire)
        self.requests.append(request)
        self.entered.set()
        if not self.release.wait(2):
            raise AssertionError('fixture was not released')
        response = dict(v=4, id=request['id'], ok=True)
        if request['op'] == 'login':
            response['data'] = dict(token=TOKEN, principal_uuid=PRINCIPAL, scopes=self.scopes)
        elif request['op'] == 'policy_page':
            if self.failure:
                response.update(ok=False, error=dict(code=self.failure))
            else:
                response['data'] = self.page
        elif request['op'] == 'snapshot':
            response['data'] = {**snapshot(), 'control': None}
        else:
            response['data'] = {}
        return (json.dumps(response)+'\n').encode()


class LocalPolicyClientTests(unittest.TestCase):
    def client(self):
        port = PolicyConnection()
        client = LocalPolicyClient('/run/hydrobox/read.sock', 1000, connector=lambda *args: port)
        self.addCleanup(client.close)
        client.login(PASSWORD)
        return client, port

    def test_same_connection_typed_immutable_reads_never_emit_writes(self):
        client, port = self.client()
        page = client.policy_page('automations')
        self.assertIsInstance(page.items[0].definition, LocalCalendarDefinition)
        self.assertEqual(page.items[0].definition.name, GOLDEN[0]['name'])
        with self.assertRaises(FrozenInstanceError):
            page.items[0].definition.name = 'changed'
        client.snapshot()
        client.logout()
        self.assertEqual([r['op'] for r in port.requests], ['login', 'policy_page', 'snapshot', 'logout'])
        self.assertTrue(all(r['v'] == 4 for r in port.requests))
        self.assertTrue(port.closed)

    def test_all_calendar_actions_and_schedules_use_existing_pure_parsers(self):
        for definition in GOLDEN:
            with self.subTest(action=definition['action']['action_key']):
                client, port = self.client()
                port.page['items'][0]['definition'] = definition
                page = client.policy_page('automations')
                self.assertEqual(page.items[0].definition.action.action_key, definition['action']['action_key'])

    def test_smart_rule_keeps_disabled_flag_without_inventing_a_name(self):
        client, port = self.client()
        definition = {**smart(), 'is_enabled': False}
        port.page.update(collection='smart_rules', items=[dict(definition=definition, received_at=NOW)])
        entry = client.policy_page('smart_rules').items[0]
        self.assertIsInstance(entry.definition, LocalSmartDefinition)
        self.assertFalse(entry.definition.is_enabled)
        self.assertFalse(hasattr(entry.definition, 'name'))

    def test_changed_is_recoverable_with_same_login_and_fresh_first_page(self):
        client, port = self.client()
        port.failure = 'changed'
        with self.assertRaises(LocalReadError) as result:
            client.policy_page('automations', after=PRINCIPAL, revision='b'*64)
        self.assertEqual(result.exception.code, 'changed')
        self.assertFalse(port.closed)
        client.snapshot()
        port.failure = None
        self.assertEqual(client.policy_page('automations').revision, 'a'*64)
        self.assertEqual(sum(r['op'] == 'login' for r in port.requests), 1)

    def test_invalid_request_or_busy_slot_does_not_use_connection(self):
        client, port = self.client()
        for args in (dict(collection='journal'), dict(collection='automations', after=PRINCIPAL),
                     dict(collection='automations', revision='bad')):
            with self.assertRaises(LocalReadError) as result:
                client.policy_page(**args)
            self.assertEqual(result.exception.code, 'invalid_request')
        client._operation.acquire()
        try:
            with self.assertRaises(LocalReadError) as result:
                client.policy_page('automations')
            self.assertEqual(result.exception.code, 'busy')
        finally:
            client._operation.release()
        self.assertEqual(len(port.requests), 1)

    def test_bad_page_shape_revision_order_or_fields_close_only_this_client(self):
        for change in (
            lambda p: p.update(revision='BAD'),
            lambda p: p.update(collection='smart_rules'),
            lambda p: p.update(next_after=PRINCIPAL),
            lambda p: p.update(items=p['items']*2),
            lambda p: p['items'][0]['definition'].update(version=True),
            lambda p: p['items'][0]['definition'].update(extra='private'),
            lambda p: p['items'][0].update(received_at='bad'),
            lambda p: p.update(items=p['items']*9),
        ):
            with self.subTest(change=change):
                client, port = self.client()
                change(port.page)
                with self.assertRaises(LocalReadError) as result:
                    client.policy_page('automations')
                self.assertEqual(result.exception.code, 'invalid_response')
                self.assertTrue(port.closed)

    def test_scopes_are_explicit_and_camera_control_remain_optional(self):
        for control in ([], [CONTROL_SCOPE]):
            for camera in ([], [CAMERA_SCOPE]):
                client = LocalPolicyClient('/run/hydrobox/read.sock', 1000)
                self.addCleanup(client.close)
                self.assertTrue(client._valid_scopes([*SCOPES, *control, *camera, POLICY_SCOPE]))
                self.assertFalse(client._valid_scopes([*SCOPES, *control, *camera]))

    def test_invalid_smart_rules_are_not_returned_as_installed_capabilities(self):
        for change in (dict(threshold=True), dict(hysteresis=-1), dict(direction='other'),
                       dict(actuator_type='dosing'), dict(sensor_key='../ph'),
                       dict(priority=101), dict(active_state=0), dict(is_enabled=1)):
            with self.subTest(change=change):
                client, port = self.client()
                port.page.update(collection='smart_rules',
                    items=[dict(definition={**smart(), **change}, received_at=NOW)])
                with self.assertRaises(LocalReadError) as error:
                    client.policy_page('smart_rules')
                self.assertEqual(error.exception.code, 'invalid_response')
                self.assertTrue(port.closed)

    def test_close_while_reading_retires_late_result(self):
        client, port = self.client()
        port.entered.clear()
        port.release.clear()
        errors = []
        def read():
            try:
                client.policy_page('automations')
            except LocalReadError as error:
                errors.append(error.code)
        worker = threading.Thread(target=read)
        worker.start()
        try:
            self.assertTrue(port.entered.wait(1))
            client.close()
        finally:
            port.release.set()
            worker.join(2)
        self.assertFalse(worker.is_alive())
        self.assertEqual(errors, ['cancelled'])
