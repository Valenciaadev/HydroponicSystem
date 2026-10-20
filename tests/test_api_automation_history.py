"""Opt-in execution snapshots on the shared human API; no DB or hardware."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import json
from pathlib import Path
from threading import Event, Thread
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

from services.api_automations import APIAutomations
from services.api_automation_source import APIAutomationSource
from services.api_client import APIClient, APIError, HTTPSJSONTransport, _expiry
from services.api_session import APIHumanSession
from tests.test_api_automations import EXECUTION
from tests.test_api_catalogs import CONFIG, CatalogResponse
from tests.test_api_monitoring import OTHER_UUID, page
from tests.test_camera_api import KEY_UUID, PRINCIPAL_DATA, TOKEN_DATA


ACTION = {'actuator_key': 'fan', 'action_key': 'set_state', 'target_state': 0}
HISTORY = {**EXECUTION, 'action': ACTION}


class APIAutomationHistoryTests(unittest.TestCase):
    def setUp(self):
        self.transport = Mock()
        self.client = APIClient(CONFIG, self.transport)
        self.now = 1000
        self.identity = {**PRINCIPAL_DATA, 'role_key': 'operator',
                         'scopes': ['profile:read', 'automation:read']}
        self.session = APIHumanSession(self.client, lambda: self.now)
        self.response = page([deepcopy(HISTORY)])
        self.transport.request.side_effect = self.request
        self.session.sign_in('api@example.invalid', 'synthetic-password')
        self.transport.request.reset_mock()
        self.reader = APIAutomations(self.session)

    def request(self, method, url, **kwargs):
        if url.endswith('/auth/token'):
            return TOKEN_DATA
        if url.endswith('/auth/refresh'):
            return {**TOKEN_DATA, 'access_token': 'rotated-' + 'a' * 32, 'refresh_token': 'rotated-' + 'r' * 32,
                    'access_expires_at': '2030-01-01T00:30:00Z'}
        if url.endswith('/me'):
            return self.identity
        self.assertEqual((method, url), ('GET', CONFIG.base_url + '/sites/university-lab/automation-executions'))
        return self.response

    def read(self, **kwargs):
        return self.reader.history(expected_generation=self.session.generation, **kwargs)

    def resource_calls(self):
        return [call for call in self.transport.request.call_args_list if '/sites/' in call.args[1]]

    def test_global_and_filtered_queries_opt_in_on_same_session_and_endpoint(self):
        item = self.read().items[0]
        self.assertEqual(self.read(rule_uuid=KEY_UUID).items[0], item)
        calls = self.resource_calls()
        self.assertEqual([call.kwargs['query'] for call in calls], [
            {'limit': 25, 'projection': 'history'},
            {'limit': 25, 'projection': 'history', 'rule_uuid': KEY_UUID}])
        self.assertTrue(all(call.kwargs['bearer'] == TOKEN_DATA['access_token'] for call in calls))
        self.assertFalse(any('/auth/token' in call.args[1] for call in self.transport.request.call_args_list))

    def test_preserves_each_frozen_historical_action_without_current_rule_lookup(self):
        for action, field, value in (
            (ACTION, 'target_state', 0),
            ({'actuator_key': 'fan', 'action_key': 'run_for', 'duration_seconds': 123}, 'duration_seconds', 123),
            ({'actuator_key': 'flora_grow_pump', 'action_key': 'nutrient_dose',
              'nutrient_key': 'flora_grow', 'amount_ml': 1.125}, 'amount_ml', 1.125)):
            self.response = page([{**HISTORY, 'action': action}])
            item = self.read().items[0]
            self.assertEqual(getattr(item.action, field), value)
            for obj, key in ((item, 'rule_uuid'), (item.action, field)):
                with self.assertRaises(FrozenInstanceError):
                    setattr(obj, key, 'changed')
            self.assertFalse(hasattr(item, 'rule_name'))
            self.assertFalse(hasattr(item, 'version'))
        self.assertEqual(len(self.resource_calls()), 3)

    def test_lean_reader_is_unchanged_and_does_not_silently_accept_opt_in_snapshot(self):
        with self.assertRaises(APIError):
            self.reader.executions(expected_generation=self.session.generation)
        self.response = page([EXECUTION])
        item = self.reader.executions(expected_generation=self.session.generation).items[0]
        self.assertFalse(hasattr(item, 'action'))
        self.assertEqual(self.resource_calls()[-1].kwargs['query'], {'limit': 25})
        with self.assertRaises(APIError):
            self.read()  # No guessed action if the server lacks the extension.

    def test_explicit_page_and_cursor_do_not_trigger_hidden_followup_requests(self):
        self.response = page([HISTORY], True, 'opaque.next')
        result = self.read(rule_uuid=KEY_UUID, limit=1)
        self.assertEqual((result.has_more, result.next_cursor), (True, 'opaque.next'))
        self.assertEqual(len(self.resource_calls()), 1)
        self.response = page([])
        self.assertEqual(self.read(rule_uuid=KEY_UUID, limit=1, cursor=result.next_cursor).items, ())
        self.assertEqual(self.resource_calls()[-1].kwargs['query'],
                         {'limit': 1, 'cursor': 'opaque.next', 'projection': 'history', 'rule_uuid': KEY_UUID})

    def test_invalid_query_or_missing_generation_fails_before_network(self):
        for options in ({'rule_uuid': ''}, {'rule_uuid': '../commands'}, {'rule_uuid': 1},
                        {'limit': 0}, {'limit': True}, {'limit': 101}, {'cursor': ''}, {'cursor': 'x' * 513}):
            with self.subTest(options=options), self.assertRaises(APIError):
                self.read(**options)
        with self.assertRaises(TypeError):
            self.reader.history()
        with self.assertRaises(APIError):
            self.reader.history(expected_generation=True)
        self.transport.request.assert_not_called()

    def test_malformed_or_contradictory_snapshots_fail_entire_page(self):
        for fields in ({'action': None}, {'action': {}}, {'action': {**ACTION, 'target_state': True}},
                       {'action': {**ACTION, 'amount_ml': 5}}, {'action': {**ACTION, 'actuator_key': 'unknown'}},
                       {'rule_name': 'current name is not historical'}, {'automation_rule_id': 42},
                       {'status_key': 'acknowledged'}, {'scheduled_for': None}, {'command_uuid': 'invalid'}):
            self.response = page([{**HISTORY, **fields}])
            with self.subTest(fields=fields), self.assertRaises(APIError):
                self.read()
        self.response = page([{**HISTORY, 'rule_uuid': OTHER_UUID}])
        with self.assertRaises(APIError):
            self.read(rule_uuid=KEY_UUID)
        self.assertEqual(self.read().items[0].rule_uuid, OTHER_UUID)

    def test_duplicate_overfull_or_looping_page_is_not_partial_success(self):
        for response, options in ((page([HISTORY, HISTORY]), {}),
                                  (page([HISTORY, {**HISTORY, 'execution_uuid': KEY_UUID}]), {'limit': 1}),
                                  (page([HISTORY], True, 'same'), {'cursor': 'same'}),
                                  (page([], True, 'next'), {})):
            self.response = response
            with self.subTest(options=options), self.assertRaises(APIError):
                self.read(**options)

    def test_status_and_command_are_not_physical_ack_and_diagnostics_are_not_retained(self):
        for status in ('running', 'dispatched', 'skipped', 'failed'):
            self.response = page([{**HISTORY, 'status_key': status, 'command_uuid': KEY_UUID,
                                   'error_message': 'private server diagnostic'}])
            item = self.read().items[0]
            self.assertEqual((item.status_key, item.command_uuid), (status, KEY_UUID))
            self.assertNotIn('private server diagnostic', repr(item))
            self.assertFalse(hasattr(item, 'reported_state'))

    def test_failures_are_not_empty_history_or_automatic_retry(self):
        original = self.request
        for code in ('not_found', 'forbidden', 'unavailable'):
            def fail(method, url, **kwargs):
                if '/sites/' in url:
                    raise APIError(code)
                return original(method, url, **kwargs)
            self.transport.request.side_effect = fail
            self.transport.request.reset_mock()
            with self.subTest(code=code), self.assertRaises(APIError) as caught:
                self.read()
            self.assertEqual(caught.exception.code, code)
            self.assertEqual(len(self.resource_calls()), 1)

    def test_authorization_and_configuration_are_rechecked_before_history(self):
        self.identity['scopes'] = ['profile:read']
        with self.assertRaises(APIError):
            self.read()
        self.assertEqual(self.resource_calls(), [])
        self.transport.request.reset_mock()
        self.client.config = replace(CONFIG, site_key='other-site')
        with self.assertRaises(APIError):
            self.read()
        self.transport.request.assert_not_called()

    def test_same_session_refresh_is_shared_and_late_logout_drops_result(self):
        self.now = _expiry(TOKEN_DATA['access_expires_at']) - 10
        self.read()
        self.read(rule_uuid=KEY_UUID)
        self.assertEqual(sum(call.args[1].endswith('/auth/refresh') for call in self.transport.request.call_args_list), 1)
        self.assertTrue(all(call.kwargs['bearer'].startswith('rotated-') for call in self.resource_calls()))
        entered, release = Event(), Event()
        original = self.request
        def delayed(method, url, **kwargs):
            value = original(method, url, **kwargs)
            if '/sites/' in url:
                entered.set()
                release.wait(3)
            return value
        self.transport.request.side_effect = delayed
        errors, results = [], []
        def work():
            try:
                results.append(self.read())
            except APIError as error:
                errors.append(error.code)
        thread = Thread(target=work)
        thread.start()
        try:
            self.assertTrue(entered.wait(2))
            self.session.invalidate()
        finally:
            release.set()
            thread.join(3)
        self.assertFalse(thread.is_alive())
        self.assertEqual((results, errors), ([], ['cancelled']))

    def test_real_https_transport_encodes_filter_projection_and_opaque_cursor(self):
        opener = Mock()
        opener.open.side_effect = [CatalogResponse(TOKEN_DATA), CatalogResponse(self.identity),
            CatalogResponse(self.identity), CatalogResponse([HISTORY], meta=page([])['meta'])]
        session = APIHumanSession(APIClient(CONFIG, HTTPSJSONTransport(CONFIG.base_url, opener)), lambda: 1000)
        session.sign_in('api@example.invalid', 'synthetic-password')
        result = APIAutomations(session).history(rule_uuid=KEY_UUID, cursor='opaque+/=&?',
                                                 expected_generation=session.generation)
        self.assertEqual(result.items[0].action.target_state, 0)
        request = opener.open.call_args_list[-1].args[0]
        self.assertEqual(parse_qs(urlsplit(request.full_url).query),
                         {'limit': ['25'], 'rule_uuid': [KEY_UUID], 'projection': ['history'], 'cursor': ['opaque+/=&?']})

    def test_source_preserves_latest_200_window_and_server_filter_without_catalog_reads(self):
        rows = [{**HISTORY, 'execution_uuid': f'99999999-9999-4999-8999-{index:012d}'} for index in range(200)]
        original = self.request
        def paged(method, url, **kwargs):
            if '/sites/' not in url:
                return original(method, url, **kwargs)
            self.assertEqual(kwargs['query']['rule_uuid'], KEY_UUID)
            self.assertEqual(kwargs['query']['limit'], 100)
            return page(rows[100:], True, 'more-than-200') if kwargs['query'].get('cursor') else page(rows[:100], True, 'second')
        self.transport.request.side_effect = paged
        result = APIAutomationSource(self.session).history(rule_uuid=KEY_UUID, expected_generation=self.session.generation)
        self.assertEqual(len(result), 200)
        self.assertEqual(len(self.resource_calls()), 2)
        self.assertTrue(all(call.args[1].endswith('/automation-executions') for call in self.resource_calls()))

    def test_source_duplicate_or_late_failure_does_not_return_partial_history(self):
        original = self.request
        for value in (APIError('unavailable'), page([HISTORY])):
            def paged(method, url, **kwargs):
                if '/sites/' not in url:
                    return original(method, url, **kwargs)
                if not kwargs['query'].get('cursor'):
                    return page([HISTORY], True, 'second')
                if isinstance(value, APIError):
                    raise value
                return value
            self.transport.request.side_effect = paged
            with self.subTest(value=value), self.assertRaises(APIError):
                APIAutomationSource(self.session).history(expected_generation=self.session.generation)

    def test_openapi_keeps_lean_contract_and_documents_opt_in_history(self):
        specification = Path(__file__).resolve().parents[2] / 'Web/docs/api/openapi.json'
        if not specification.exists():
            self.skipTest('Sibling Web OpenAPI is not included in standalone Desktop checkout.')
        contract = json.loads(specification.read_text(encoding='utf-8'))
        operation = contract['paths']['/api/v1/sites/{site_key}/automation-executions']['get']
        self.assertEqual(operation['x-required-scopes'], ['automation:read'])
        options = {parameter['name']: parameter for parameter in operation['parameters'] if 'name' in parameter}
        self.assertFalse(options['rule_uuid']['required'])
        self.assertEqual(options['projection']['schema']['enum'], ['history'])
        self.assertFalse(options['projection']['required'])
        schemas = contract['components']['schemas']
        self.assertNotIn('action', schemas['AutomationExecution']['properties'])
        self.assertIn('action', schemas['AutomationExecutionHistory']['required'])
        self.assertNotIn('rule_name', schemas['AutomationExecutionHistory']['properties'])
        self.assertEqual(schemas['AutomationExecutionHistory']['properties']['action']['$ref'],
                         '#/components/schemas/AutomationAction')
