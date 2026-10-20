"""Existing human Automation API contracts; synthetic HTTPS, no DB/scheduler."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import json
from pathlib import Path
from threading import Event, Thread
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

from services.api_automations import APIAutomations
from services.api_client import APIClient, APIError, HTTPSJSONTransport, _expiry
from services.api_session import APIHumanSession
from tests.test_api_catalogs import CONFIG, CatalogResponse
from tests.test_api_monitoring import OTHER_UUID, STAMP, page
from tests.test_camera_api import KEY_UUID, PRINCIPAL_DATA, TOKEN_DATA


RULE = {'rule_uuid': KEY_UUID, 'version': 7, 'name': 'Ventilación diaria',
        'action': {'actuator_key': 'fan', 'action_key': 'set_state', 'target_state': 0},
        'schedule': {'schedule_type': 'daily', 'time_of_day': '08:30:00',
                     'timezone_name': 'America/Mexico_City', 'misfire_grace_seconds': 300},
        'is_enabled': False, 'deleted_at': None, 'next_run_at': None, 'updated_at': STAMP}
EXECUTION = {'execution_uuid': OTHER_UUID, 'rule_uuid': KEY_UUID, 'scheduled_for': STAMP,
             'status_key': 'dispatched', 'command_uuid': None, 'error_message': None}


class APIAutomationReadTests(unittest.TestCase):
    def setUp(self):
        self.transport = Mock()
        self.client = APIClient(CONFIG, self.transport)
        self.now = 1000
        self.identity = {**PRINCIPAL_DATA, 'role_key': 'operator', 'scopes': ['profile:read', 'automation:read']}
        self.session = APIHumanSession(self.client, lambda: self.now)
        self.rules_page, self.executions_page = page([deepcopy(RULE)]), page([deepcopy(EXECUTION)])
        self.show = deepcopy(RULE)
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
        if url.endswith('/auth/logout'):
            return None
        if url.endswith('/me'):
            return self.identity
        self.assertEqual(method, 'GET')
        prefix = CONFIG.base_url + '/sites/university-lab/'
        self.assertTrue(url.startswith(prefix))
        resource = url[len(prefix):]
        if resource == 'automations':
            return self.rules_page
        if resource == 'automation-executions':
            return self.executions_page
        if resource == 'automations/' + KEY_UUID:
            return self.show
        raise AssertionError('Unexpected resource')

    def read(self, name='rules', **kwargs):
        return getattr(self.reader, name)(expected_generation=self.session.generation, **kwargs)

    def resource_calls(self):
        return [call for call in self.transport.request.call_args_list if '/sites/' in call.args[1]]

    def test_rules_show_and_executions_share_existing_operator_identity_and_only_get(self):
        rules = self.read()
        item = self.read('rule', rule_uuid=KEY_UUID)
        executions = self.read('executions')
        self.assertEqual(rules.items[0], item)
        self.assertEqual(executions.items[0].rule_uuid, item.rule_uuid)
        calls = self.resource_calls()
        self.assertEqual(len(calls), 3)
        self.assertTrue(all(call.args[0] == 'GET' and call.kwargs['bearer'] == TOKEN_DATA['access_token'] for call in calls))
        self.assertFalse(any('/auth/token' in call.args[1] for call in self.transport.request.call_args_list))

    def test_each_typed_action_preserves_units_and_zero_without_calibration_or_dispatch(self):
        actions = (
            ({'actuator_key': 'fan', 'action_key': 'set_state', 'target_state': 0}, 'target_state', 0),
            ({'actuator_key': 'fan', 'action_key': 'run_for', 'duration_seconds': 123}, 'duration_seconds', 123),
            ({'actuator_key': 'flora_grow_pump', 'action_key': 'nutrient_dose',
              'nutrient_key': 'flora_grow', 'amount_ml': 1.25}, 'amount_ml', 1.25))
        for action, field, value in actions:
            self.rules_page = page([{**RULE, 'action': action}])
            item = self.read().items[0].action
            self.assertEqual(getattr(item, field), value)
            if field == 'amount_ml':
                self.assertIsNone(item.duration_seconds)
            self.assertFalse(hasattr(item, 'actuator_id'))

    def test_schedule_variants_preserve_original_utc_zone_seconds_and_iso_days(self):
        for schedule in (
            {'schedule_type': 'once', 'once_at': STAMP, 'misfire_grace_seconds': 30}, RULE['schedule'],
            {**RULE['schedule'], 'schedule_type': 'weekdays', 'iso_weekdays': [1, 3, 5]}):
            self.rules_page = page([{**RULE, 'schedule': schedule}])
            result = self.read().items[0].schedule
            self.assertEqual(result.schedule_type, schedule['schedule_type'])
            self.assertEqual(result.once_at, schedule.get('once_at'))
            self.assertEqual(result.timezone_name, schedule.get('timezone_name'))
            self.assertEqual(result.time_of_day, schedule.get('time_of_day'))
            self.assertEqual(result.iso_weekdays, tuple(schedule.get('iso_weekdays', [])))

    def test_frozen_nested_snapshots_keep_version_null_next_run_without_local_recalculation(self):
        self.rules_page = page([{**RULE, 'is_enabled': True}])
        item = self.read().items[0]
        self.assertEqual(item.version, 7)
        self.assertIsNone(item.next_run_at)  # Enabled is not proof of a programmed/physical occurrence.
        self.assertEqual(item.updated_at, STAMP)
        for obj, field in ((item, 'version'), (item.action, 'target_state'), (item.schedule, 'time_of_day')):
            with self.assertRaises(FrozenInstanceError):
                setattr(obj, field, 'changed')
        self.assertFalse(hasattr(item, 'automation_rule_id'))

    def test_execution_states_and_nullable_command_do_not_become_ack_or_free_diagnostics(self):
        for state in ('running', 'dispatched', 'skipped', 'failed'):
            self.executions_page = page([{**EXECUTION, 'status_key': state, 'error_message': 'private diagnostic'}])
            item = self.read('executions').items[0]
            self.assertEqual(item.status_key, state)
            self.assertIsNone(item.command_uuid)
            self.assertNotIn('private diagnostic', repr(item))
            self.assertFalse(hasattr(item, 'reported_state'))
        self.executions_page = page([{**EXECUTION, 'command_uuid': KEY_UUID}])
        self.assertEqual(self.read('executions').items[0].command_uuid, KEY_UUID)

    def test_each_list_returns_one_explicit_page_without_silently_following_cursor(self):
        for name, row, attribute in (('rules', RULE, 'rules_page'), ('executions', EXECUTION, 'executions_page')):
            self.transport.request.reset_mock()
            setattr(self, attribute, page([deepcopy(row)], True, 'opaque.next'))
            result = self.read(name, limit=1)
            self.assertTrue(result.has_more)
            self.assertEqual(result.next_cursor, 'opaque.next')
            self.assertEqual(len(self.resource_calls()), 1)
            setattr(self, attribute, page([]))
            self.assertEqual(self.read(name, limit=1, cursor=result.next_cursor).items, ())
            self.assertEqual(self.resource_calls()[-1].kwargs['query'], {'limit': 1, 'cursor': 'opaque.next'})

    def test_empty_complete_page_is_not_a_missing_or_failed_response(self):
        self.rules_page = page([])
        result = self.read()
        self.assertEqual((result.items, result.has_more, result.next_cursor), ((), False, None))
        for invalid in (None, {}, [], {'data': []}, page([], True, 'next')):
            self.rules_page = invalid
            with self.assertRaises(APIError):
                self.read()

    def test_limits_cursors_uuids_and_generation_are_validated_before_network(self):
        for options in ({'limit': 0}, {'limit': 101}, {'limit': True}, {'limit': '5'},
                        {'cursor': ''}, {'cursor': 'x' * 513}, {'cursor': '\nsecret'}):
            with self.subTest(options=options), self.assertRaises(APIError):
                self.read(**options)
        for uuid in (1, '', '../commands', 'not-a-uuid'):
            with self.assertRaises(APIError):
                self.read('rule', rule_uuid=uuid)
        with self.assertRaises(APIError):
            self.reader.rules(expected_generation=True)
        self.transport.request.assert_not_called()

    def test_required_generation_and_unsupported_filters_are_not_inferred(self):
        with self.assertRaises(TypeError):
            self.reader.rules()
        with self.assertRaises(TypeError):
            self.read('executions', rule_uuid=KEY_UUID)
        self.transport.request.assert_not_called()

    def test_rule_invalid_fields_types_soft_deletion_and_numeric_ids_fail_entire_page(self):
        for fields in ({'rule_uuid': 1}, {'version': True}, {'version': 0}, {'name': ''}, {'name': 'x' * 101},
                       {'automation_rule_id': 1}, {'is_enabled': 1}, {'updated_at': None},
                       {'deleted_at': STAMP}, {'next_run_at': '2026-09-06 12:00:00'}):
            self.rules_page = page([deepcopy(RULE), {**RULE, 'rule_uuid': OTHER_UUID, **fields}])
            with self.subTest(fields=fields), self.assertRaises(APIError):
                self.read()

    def test_wrong_union_action_extra_fields_nonfinite_dose_or_mixed_units_are_rejected(self):
        for action in (None, [], {}, {**RULE['action'], 'duration_seconds': 1},
                       {**RULE['action'], 'target_state': True}, {**RULE['action'], 'actuator_key': 7},
                       {**RULE['action'], 'action_key': []},
                       {'actuator_key': 'fan', 'action_key': 'run_for', 'duration_seconds': 0},
                       {'actuator_key': 'fan', 'action_key': 'run_for', 'duration_seconds': 1.5},
                       {'actuator_key': 'flora_grow_pump', 'action_key': 'nutrient_dose',
                        'nutrient_key': 'flora_grow', 'amount_ml': float('nan')},
                       {'actuator_key': 'flora_grow_pump', 'action_key': 'nutrient_dose',
                        'nutrient_key': 'flora_grow', 'amount_ml': 1.0001}):
            self.rules_page = page([{**RULE, 'action': action}])
            with self.subTest(action=action), self.assertRaises(APIError):
                self.read()

    def test_invalid_schedule_discriminators_dates_grace_times_and_zones_are_rejected(self):
        for fields in ({'schedule_type': None}, {'schedule_type': 'monthly'},
                       {'misfire_grace_seconds': 0}, {'misfire_grace_seconds': 3601},
                       {'misfire_grace_seconds': True}, {'once_at': STAMP},
                       {'time_of_day': '8:30'}, {'time_of_day': '24:00:00'}, {'time_of_day': '08:30:00\n'},
                       {'timezone_name': 'Missing/Zone'}, {'timezone_name': ''}, {'iso_weekdays': []}):
            self.rules_page = page([{**RULE, 'schedule': {**RULE['schedule'], **fields}}])
            with self.subTest(fields=fields), self.assertRaises(APIError):
                self.read()
        self.rules_page = page([{**RULE, 'schedule': {'schedule_type': 'once', 'once_at': 'invalid',
                                                    'misfire_grace_seconds': 300}}])
        with self.assertRaises(APIError):
            self.read()

    def test_weekdays_must_be_nonempty_unique_iso_integers_not_coerced(self):
        for days in (None, (), [], [0], [8], [True], ['1'], [1, 1], [{}]):
            self.rules_page = page([{**RULE, 'schedule': {**RULE['schedule'], 'schedule_type': 'weekdays',
                                                       'iso_weekdays': days}}])
            with self.subTest(days=days), self.assertRaises(APIError):
                self.read()

    def test_bad_execution_status_uuid_dates_and_diagnostics_are_rejected(self):
        for fields in ({'execution_uuid': 5}, {'rule_uuid': 7}, {'command_uuid': 9}, {'scheduled_for': 'bad'},
                       {'status_key': 'acknowledged'}, {'status_key': True}, {'error_message': 'x' * 501},
                       {'error_message': {}}, {'reported_state': 1}):
            self.executions_page = page([{**EXECUTION, **fields}])
            with self.subTest(fields=fields), self.assertRaises(APIError):
                self.read('executions')

    def test_duplicate_uuid_excess_rows_and_repeated_cursor_are_rejected(self):
        for name, row, attribute in (('rules', RULE, 'rules_page'), ('executions', EXECUTION, 'executions_page')):
            for value, options in ((page([row, row]), {}), (page([row, row]), {'limit': 1}),
                                   (page([row], True, 'same'), {'cursor': 'same'})):
                setattr(self, attribute, value)
                with self.subTest(name=name, options=options), self.assertRaises(APIError):
                    self.read(name, **options)

    def test_show_must_match_requested_uuid_and_never_return_a_different_rule(self):
        self.show = {**RULE, 'rule_uuid': OTHER_UUID}
        with self.assertRaises(APIError):
            self.read('rule', rule_uuid=KEY_UUID)

    def test_stale_generation_after_logout_cannot_read_or_adopt_a_new_session(self):
        generation = self.session.generation
        self.session.invalidate()
        with self.assertRaises(APIError) as caught:
            self.reader.rules(expected_generation=generation)
        self.assertEqual(caught.exception.code, 'cancelled')
        self.transport.request.assert_not_called()

    def test_rebound_client_or_config_is_rejected_before_io(self):
        for change in ('config', 'client'):
            original_client, original_config = self.session.api, self.client.config
            if change == 'config':
                self.client.config = replace(CONFIG, site_key='another-site')
            else:
                self.session.api = APIClient(CONFIG, Mock())
            with self.assertRaises(APIError):
                self.read()
            self.session.api, self.client.config = original_client, original_config
        self.transport.request.assert_not_called()

    def test_inflight_generation_change_drops_snapshot_without_retry(self):
        entered, release = Event(), Event()
        original = self.request
        def delayed(method, url, **kwargs):
            value = original(method, url, **kwargs)
            if '/sites/' in url:
                entered.set()
                release.wait(3)
            return value
        self.transport.request.side_effect = delayed
        result, errors = [], []
        def work():
            try:
                result.append(self.read())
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
        self.assertEqual((result, errors), ([], ['cancelled']))
        self.assertEqual(len(self.resource_calls()), 1)

    def test_worker_revalidates_scope_and_site_before_get_not_just_cached_role(self):
        self.identity['scopes'] = ['profile:read']
        with self.assertRaises(APIError) as caught:
            self.read()
        self.assertEqual(caught.exception.code, 'forbidden')
        self.assertEqual(self.resource_calls(), [])

    def test_resource_failures_do_not_become_empty_pages_or_automatic_retry(self):
        original = self.request
        for code in ('forbidden', 'unavailable', 'invalid_response'):
            def failed(method, url, **kwargs):
                if '/sites/' in url:
                    raise APIError(code)
                return original(method, url, **kwargs)
            self.transport.request.side_effect = failed
            self.transport.request.reset_mock()
            with self.subTest(code=code), self.assertRaises(APIError):
                self.read()
            self.assertEqual(len(self.resource_calls()), 1)
            self.assertIsNotNone(self.session.principal)

    def test_401_detaches_shared_identity_without_replay_or_core_fallback(self):
        original = self.request
        def denied(method, url, **kwargs):
            if '/sites/' in url:
                raise APIError('unauthorized')
            return original(method, url, **kwargs)
        self.transport.request.side_effect = denied
        with self.assertRaises(APIError):
            self.read()
        self.assertIsNone(self.session.principal)
        self.assertEqual(len(self.resource_calls()), 1)

    def test_token_refresh_is_shared_across_rules_and_executions(self):
        self.now = _expiry(TOKEN_DATA['access_expires_at']) - 10
        self.read()
        self.read('executions')
        self.assertEqual(sum(call.args[1].endswith('/auth/refresh') for call in self.transport.request.call_args_list), 1)
        self.assertTrue(all(call.kwargs['bearer'].startswith('rotated-') for call in self.resource_calls()))

    def test_real_https_transport_client_session_reader_encode_cursor_and_preserve_envelope(self):
        opener = Mock()
        identity = self.identity
        opener.open.side_effect = [CatalogResponse(TOKEN_DATA), CatalogResponse(identity),
            CatalogResponse(identity), CatalogResponse([RULE], meta=page([], True, 'next')['meta']),
            CatalogResponse(identity), CatalogResponse([EXECUTION], meta=page([])['meta']),
            CatalogResponse(identity), CatalogResponse(RULE)]
        session = APIHumanSession(APIClient(CONFIG, HTTPSJSONTransport(CONFIG.base_url, opener)), lambda: 1000)
        session.sign_in('api@example.invalid', 'synthetic-password')
        reader = APIAutomations(session)
        result = reader.rules(limit=1, cursor='opaque+/=&?', expected_generation=session.generation)
        self.assertEqual(result.next_cursor, 'next')
        self.assertEqual(reader.executions(expected_generation=session.generation).items[0].status_key, 'dispatched')
        self.assertEqual(reader.rule(KEY_UUID, expected_generation=session.generation).version, 7)
        request = opener.open.call_args_list[3].args[0]
        self.assertEqual(parse_qs(urlsplit(request.full_url).query), {'limit': ['1'], 'cursor': ['opaque+/=&?']})
        self.assertEqual(request.get_header('Authorization'), 'Bearer ' + TOKEN_DATA['access_token'])

    def test_openapi_matches_existing_read_routes_scopes_and_discriminated_contracts(self):
        root = Path(__file__).resolve().parents[2] / 'Web'
        specification = root / 'docs/api/openapi.json'
        if not specification.exists():
            self.skipTest('Sibling Web OpenAPI is not included in standalone Desktop checkout.')
        contract = json.loads(specification.read_text(encoding='utf-8'))
        for suffix in ('automations', 'automations/{rule_uuid}', 'automation-executions'):
            operation = contract['paths']['/api/v1/sites/{site_key}/' + suffix]['get']
            self.assertEqual(operation['x-required-scopes'], ['automation:read'])
            self.assertIn('200', operation['responses'])
        schemas = contract['components']['schemas']
        self.assertEqual(len(schemas['Schedule']['oneOf']), 3)
        self.assertEqual(len(schemas['AutomationAction']['oneOf']), 3)
        self.assertEqual(schemas['AutomationExecution']['properties']['status_key']['enum'],
                         ['running', 'dispatched', 'skipped', 'failed'])
        self.assertEqual(schemas['Automation']['properties']['version']['minimum'], 1)
        self.assertIn('next_run_at', schemas['Automation']['properties'])
