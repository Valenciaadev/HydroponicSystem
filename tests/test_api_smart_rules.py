"""Shared-session human Smart Rules; synthetic HTTPS, no DB/Edge/hardware."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
from decimal import Decimal, localcontext
import json
from pathlib import Path
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

from services.api_client import APIClient, APIError, HTTPSJSONTransport
from services.api_session import APIHumanSession
from services.api_smart_rules import APISmartRules, _FIELDS, _fields, _rule
from tests.test_api_catalogs import CONFIG, CatalogResponse
from tests.test_api_control import ControlFixture
from tests.test_api_monitoring import OTHER_UUID, STAMP, page
from tests.test_camera_api import KEY_UUID, PRINCIPAL_DATA, TOKEN_DATA, Response


RULE = {'rule_uuid': KEY_UUID, 'version': 7, 'name': 'Ventilar', 'sensor_key': 'air_temperature',
        'direction': 'above', 'threshold': '25.1234', 'hysteresis': '0.0000',
        'debounce_seconds': 0, 'cooldown_seconds': 60, 'freshness_seconds': 30,
        'priority': 0, 'actuator_key': 'fan', 'actuator_type': 'fan',
        'active_state': 1, 'inactive_state': 0, 'is_enabled': False,
        'deleted_at': None, 'created_at': STAMP, 'updated_at': None}


def definition(**patch):
    return {**{key: RULE[key] for key in _FIELDS}, **patch}


class SmartRuleFixture(ControlFixture):
    def __init__(self):
        super().__init__()
        self.identity['scopes'] += ['automation:read', 'automation:write']
        self.rules = {KEY_UUID: deepcopy(RULE)}
        self.listing = page([deepcopy(RULE)])
        self.write_hook = self.read_hook = None
        self.port = APISmartRules(self.session)

    def request(self, method, url, **kwargs):
        prefix = CONFIG.base_url + '/sites/university-lab/smart-rules'
        if not url.startswith(prefix):
            return super().request(method, url, **kwargs)
        key = url[len(prefix):].lstrip('/')
        if method == 'GET':
            if not key:
                row = deepcopy(self.listing)
            else:
                if key not in self.rules:
                    raise APIError('forbidden')  # Existing transport masks404.
                row = deepcopy(self.rules[key])
            return self.read_hook(row) if self.read_hook else row
        if method == 'POST':
            row = {**deepcopy(RULE), **deepcopy(kwargs['payload']), 'version': 1}
            key = row['rule_uuid']
            self.rules[key] = deepcopy(row)
        else:
            if key not in self.rules:
                raise APIError('forbidden')
            row = deepcopy(self.rules[key])
            if kwargs['headers']['If-Match'] != '"' + str(row['version']) + '"':
                raise APIError('version_conflict')
            if row['is_enabled'] or row['version'] == 4294967295:
                raise APIError('conflict')
            if method == 'DELETE':
                del self.rules[key]
                row = None
            elif method == 'PATCH':
                row.update(deepcopy(kwargs['payload']), version=row['version'] + 1, updated_at=STAMP)
                self.rules[key] = deepcopy(row)
            else:
                raise AssertionError('Unexpected method')
        return self.write_hook(row) if self.write_hook else row

    def create(self, values=None):
        return self.port.create(definition() if values is None else values, expected_generation=self.session.generation)

    def update(self, patch=None, version=7):
        return self.port.update(KEY_UUID, version, {'name': 'Editada'} if patch is None else patch,
                                expected_generation=self.session.generation)

    def delete(self, version=7):
        return self.port.delete(KEY_UUID, version, expected_generation=self.session.generation)


class APISmartRuleTests(unittest.TestCase):
    def setUp(self):
        self.f = SmartRuleFixture()

    def read(self, **kwargs):
        return self.f.port.rules(expected_generation=self.f.session.generation, **kwargs)

    def test_operator_reads_shared_identity_without_relogin_edge_feed_or_core_ids(self):
        self.f.identity['role_key'] = 'operator'
        item = self.read().items[0]
        self.assertEqual(item, self.f.port.rule(KEY_UUID, expected_generation=self.f.session.generation))
        self.assertEqual(len(self.f.calls('GET')), 2)
        self.assertTrue(all(call.kwargs['bearer'] == TOKEN_DATA['access_token'] for call in self.f.calls('GET')))
        self.assertFalse(hasattr(item, 'smart_rule_id'))
        self.assertFalse(hasattr(item, 'reported_state'))
        self.assertFalse(any('/sync/' in call.args[1] or '/auth/token' in call.args[1]
                             for call in self.f.transport.request.call_args_list))

    def test_decimal_dto_is_exact_immutable_and_preserves_null_zero_and_enabled_configuration(self):
        for enabled in (False, True):
            self.f.listing = page([{**RULE, 'threshold': '-99999999.9999', 'is_enabled': enabled}])
            with localcontext() as context:
                context.prec = 2
                item = self.read().items[0]
            self.assertEqual(item.threshold, Decimal('-99999999.9999'))
            self.assertEqual(item.hysteresis, Decimal('0.0000'))
            self.assertIsNone(item.updated_at)
            self.assertEqual((item.debounce_seconds, item.priority, item.inactive_state), (0, 0, 0))
            self.assertEqual(item.is_enabled, enabled)  # Not execution evidence.
            with self.assertRaises(FrozenInstanceError):
                item.version = 8

    def test_reads_one_explicit_page_with_opaque_cursor_without_following_url(self):
        self.f.listing = page([RULE], True, 'opaque+/=&?')
        result = self.read(limit=1)
        self.assertEqual((result.has_more, result.next_cursor), (True, 'opaque+/=&?'))
        self.assertEqual(len(self.f.calls('GET')), 1)
        self.f.listing = page([])
        self.assertEqual(self.read(limit=1, cursor=result.next_cursor).items, ())
        self.assertEqual(self.f.calls('GET')[-1].kwargs['query'], {'limit': 1, 'cursor': 'opaque+/=&?'})

    def test_malformed_pages_never_become_empty_success(self):
        for invalid in (None, {}, [], page([], True, 'next'), page([RULE, RULE]),
                        page([RULE, {**RULE, 'rule_uuid': OTHER_UUID}]), page([RULE], True, 'same')):
            self.f.listing = invalid
            with self.subTest(page=invalid), self.assertRaises(APIError):
                self.read(limit=1, cursor='same')

    def test_rejects_missing_extra_deleted_or_inconsistent_response_fields(self):
        invalid = [{key: value for key, value in RULE.items() if key != 'updated_at'},
                   {**RULE, 'smart_rule_id': 1}, {**RULE, 'deleted_at': STAMP},
                   {**RULE, 'actuator_type': 'dosing_pump'}, {**RULE, 'actuator_key': 'flora_grow_pump'},
                   {**RULE, 'is_enabled': 1}, {**RULE, 'version': True}, {**RULE, 'version': 4294967296},
                   {**RULE, 'threshold': '25.1'}, {**RULE, 'threshold': 25.1234},
                   {**RULE, 'created_at': 'yesterday'}, {**RULE, 'updated_at': False}]
        for row in invalid:
            with self.subTest(row=row), self.assertRaises(APIError):
                _rule(row)

    def test_show_rejects_another_uuid(self):
        self.f.read_hook = lambda row: {**row, 'rule_uuid': OTHER_UUID}
        with self.assertRaises(APIError):
            self.f.port.rule(KEY_UUID, expected_generation=self.f.session.generation)

    def test_sensor_and_reversible_actuator_keys_preserve_domain_types(self):
        for sensor in ('ph', 'water_temperature', 'orp', 'water_level', 'air_temperature', 'air_humidity'):
            for actuator, kind in (('fan', 'fan'), ('water_pump', 'water_pump'), ('led_lamp', 'light')):
                row = {**RULE, 'sensor_key': sensor, 'actuator_key': actuator, 'actuator_type': kind,
                       'direction': 'below', 'active_state': 0, 'inactive_state': 1}
                item = _rule(row)
                self.assertEqual((item.sensor_key, item.actuator_key, item.actuator_type), (sensor, actuator, kind))
                self.assertEqual((item.active_state, item.inactive_state), (0, 1))

    def test_invalid_list_uuid_or_generation_does_no_network_io(self):
        for options in ({'limit': True}, {'limit': 0}, {'limit': 101}, {'cursor': ''}, {'cursor': 'x' * 513}):
            with self.assertRaises(APIError):
                self.read(**options)
        with self.assertRaises(APIError):
            self.f.port.rule('../rules', expected_generation=0)
        with self.assertRaises(APIError):
            self.f.port.rules(expected_generation=-1)
        self.f.transport.request.assert_not_called()

    def test_create_once_with_distinct_uuid_and_idempotency_returns_paused_version_one(self):
        result = self.f.create(definition(name=' Ventilar ', threshold='-0.0', hysteresis='2.5'))
        post, get = self.f.calls('POST'), self.f.calls('GET')
        self.assertEqual((len(post), len(get)), (1, 1))
        self.assertEqual(result.write_status, 'confirmed')
        self.assertEqual(result.registered, result.current)
        self.assertEqual((result.registered.version, result.registered.is_enabled), (1, False))
        self.assertEqual(UUID(result.rule_uuid).version, 4)
        self.assertEqual(UUID(result.idempotency_key).version, 4)
        self.assertNotEqual(result.rule_uuid, result.idempotency_key)
        call = post[0].kwargs
        self.assertEqual(call['expected'], 201)
        self.assertEqual(call['headers'], {'Idempotency-Key': result.idempotency_key})
        self.assertEqual(call['payload']['threshold'], '0.0000')
        self.assertEqual(call['payload']['hysteresis'], '2.5000')
        self.assertEqual(call['payload']['name'], 'Ventilar')
        self.assertEqual(set(call['payload']), set(_FIELDS) | {'rule_uuid'})
        self.assertTrue(get[0].args[1].endswith('/smart-rules/' + result.rule_uuid))
        self.assertEqual(call['bearer'], get[0].kwargs['bearer'])

    def test_partial_patch_sends_only_normalized_changed_fields_and_strong_version(self):
        result = self.f.update({'threshold': '-99999999.9999', 'cooldown_seconds': 0})
        call = self.f.calls('PATCH')[0].kwargs
        self.assertEqual(call['headers'], {'If-Match': '"7"'})
        self.assertEqual(call['expected'], 200)
        self.assertEqual(call['payload'], {'threshold': '-99999999.9999', 'cooldown_seconds': 0})
        self.assertEqual((result.operation, result.expected_version, result.registered.version), ('update', 7, 8))
        self.assertIsNone(result.idempotency_key)
        self.assertEqual(self.f.calls('POST'), [])

    def test_delete_confirms_only_explicit_empty_204_not_masked_get_404(self):
        result = self.f.delete()
        call = self.f.calls('DELETE')[0].kwargs
        self.assertEqual((call['expected'], call['payload'], call['headers']), (204, None, {'If-Match': '"7"'}))
        self.assertEqual((result.operation, result.write_status, result.reconciled), ('delete', 'confirmed', False))
        self.assertEqual(result.reconcile_error_code, 'forbidden')
        self.assertIsNone(result.registered)
        self.assertEqual((len(self.f.calls('DELETE')), len(self.f.calls('GET'))), (1, 1))

    def test_active_409_and_stale_412_remain_rejected_without_pause_or_retry(self):
        for kind in ('update', 'delete'):
            for version, expected in ((7, 'conflict'), (6, 'version_conflict')):
                self.f = SmartRuleFixture()
                self.f.rules[KEY_UUID]['is_enabled'] = True
                result = getattr(self.f, kind)(version=version)
                self.assertEqual((result.write_status, result.error_code), ('rejected', expected))
                self.assertTrue(result.current.is_enabled)
                self.assertEqual(result.current.version, 7)
                self.assertEqual(len(self.f.calls('PATCH' if kind == 'update' else 'DELETE')), 1)
                self.assertEqual(self.f.calls('POST'), [])

    def test_max_uint_version_is_sent_exactly_and_exhaustion_is_not_overwrite(self):
        self.f.rules[KEY_UUID]['version'] = 4294967295
        result = self.f.update(version=4294967295)
        self.assertEqual(result.error_code, 'conflict')
        self.assertEqual(self.f.calls('PATCH')[0].kwargs['headers'], {'If-Match': '"4294967295"'})
        self.assertEqual(result.current.version, 4294967295)

    def test_no_float_rounding_exponent_nan_boolean_null_or_out_of_range_input(self):
        cases = {'threshold': (1, 1.25, Decimal('1.25'), True, None, 'NaN', 'Infinity', '1e2', '+1', '01',
                               '100000000', '1.23456', '1\n'),
                 'hysteresis': ('-0.1', '-0.0000'), 'debounce_seconds': (True, -1, 3601, '1', 1.0),
                 'cooldown_seconds': (86401,), 'freshness_seconds': (0, 3601), 'priority': (101,),
                 'active_state': (2, True), 'inactive_state': (1,),
                 'direction': ('up', [], None), 'sensor_key': ('unknown_sensor',),
                 'actuator_key': ('flora_micro_pump',), 'name': ('', ' ', 'x' * 101)}
        for field, values in cases.items():
            for value in values:
                with self.subTest(field=field, value=value), self.assertRaises(APIError):
                    self.f.create(definition(**{field: value}))
        self.f.transport.request.assert_not_called()

    def test_input_decimal_normalization_does_not_use_decimal_context_rounding(self):
        with localcontext() as context:
            context.prec = 2
            fields = _fields(definition(threshold='99999999.9999', hysteresis='0'), partial=False)
        self.assertEqual((fields['threshold'], fields['hysteresis']), ('99999999.9999', '0.0000'))

    def test_unknown_or_empty_patch_cannot_toggle_enable_or_supply_ids_or_actor(self):
        for patch in ({}, {'is_enabled': True}, {'rule_uuid': KEY_UUID}, {'version': 7},
                      {'created_by_user_id': 1}, {'sensor_id': 2}, {'threshold': None},
                      {'active_state': 0, 'inactive_state': 0}):
            with self.subTest(patch=patch), self.assertRaises(APIError):
                self.f.update(patch)
        self.f.transport.request.assert_not_called()

    def test_invalid_uuid_and_uint_version_rejected_before_auth(self):
        for kind in ('update', 'delete'):
            for version in (True, 0, -1, 1.0, '7', 4294967296):
                with self.assertRaises(APIError):
                    getattr(self.f, kind)(version=version)
        with self.assertRaises(APIError):
            self.f.port.update('../bad', 7, {'name': 'Changed'}, expected_generation=0)
        self.f.transport.request.assert_not_called()

    def test_input_detached_before_identity_revalidation(self):
        values = definition()
        self.f.auth_hook = lambda: values.update(name='Surprise', threshold='3.0000', is_enabled=True)
        result = self.f.create(values)
        self.assertEqual(result.registered.name, RULE['name'])
        self.assertEqual(result.registered.threshold, Decimal(RULE['threshold']))
        self.assertNotIn('is_enabled', self.f.calls('POST')[0].kwargs['payload'])

    def test_lost_write_response_stays_uncertain_even_if_get_matches(self):
        for kind, verb in (('create', 'POST'), ('update', 'PATCH'), ('delete', 'DELETE')):
            self.f = SmartRuleFixture()
            def fail(_row):
                raise APIError('unavailable')
            self.f.write_hook = fail
            result = getattr(self.f, kind)()
            self.assertEqual((result.write_status, result.error_code), ('unconfirmed', 'unavailable'))
            self.assertEqual((len(self.f.calls(verb)), len(self.f.calls('GET'))), (1, 1))
            self.assertEqual(result.reconciled, kind != 'delete')
            self.assertIsNone(result.registered)

    def test_malformed_success_never_confirms_another_uuid_version_enabled_or_field(self):
        for patch in ({'rule_uuid': OTHER_UUID}, {'version': 50}, {'is_enabled': True}, {'name': 'Different'},
                      {'threshold': 25.1234}, {'created_by_user_id': 1}):
            self.f = SmartRuleFixture()
            self.f.write_hook = lambda row: {**row, **patch}
            result = self.f.create()
            self.assertEqual((result.write_status, result.error_code), ('unconfirmed', 'invalid_response'))
            self.assertTrue(result.reconciled)
            self.assertEqual(len(self.f.calls('POST')), 1)
        self.f = SmartRuleFixture()
        self.f.write_hook = lambda row: {}
        self.assertEqual(self.f.delete().write_status, 'unconfirmed')

    def test_current_definition_kept_separate_from_valid_registered_response(self):
        def concurrent(row):
            self.f.rules[KEY_UUID].update(name='Another writer', version=9, is_enabled=True)
            return row
        self.f.write_hook = concurrent
        result = self.f.update()
        self.assertEqual((result.registered.name, result.registered.version), ('Editada', 8))
        self.assertEqual((result.current.name, result.current.version), ('Another writer', 9))
        self.assertTrue(result.current.is_enabled)
        self.assertEqual(result.write_status, 'confirmed')

    def test_read_failure_after_confirmed_write_does_not_reclassify_or_resend(self):
        def fail(_row):
            raise APIError('unavailable')
        self.f.read_hook = fail
        result = self.f.update()
        self.assertEqual(result.write_status, 'confirmed')
        self.assertEqual(result.reconcile_error_code, 'unavailable')
        self.assertIsNone(result.current)
        self.assertEqual(len(self.f.calls('PATCH')), 1)

    def test_each_operation_revalidates_role_scope_site_and_account(self):
        for identity in ({'role_key': 'operator'}, {'scopes': ['profile:read', 'automation:read']},
                         {'site_keys': []}, {'principal_uuid': OTHER_UUID}):
            self.f = SmartRuleFixture()
            self.f.identity.update(identity)
            result = self.f.create()
            self.assertEqual(result.write_status, 'not_sent')
            self.assertEqual(self.f.calls('POST'), [])

    def test_read_scope_is_not_implied_by_write_permission(self):
        self.f.identity['scopes'] = ['profile:read', 'automation:write']
        result = self.f.create()
        self.assertEqual(result.write_status, 'confirmed')
        self.assertEqual(result.reconcile_error_code, 'forbidden')
        self.assertEqual(self.f.calls('GET'), [])

    def test_stale_generation_config_or_client_never_dispatches(self):
        for change in ('generation', 'config', 'client'):
            self.f = SmartRuleFixture()
            generation = self.f.session.generation
            if change == 'generation':
                self.f.session.invalidate()
            elif change == 'config':
                self.f.client.config = replace(CONFIG, site_key='another-site')
            else:
                self.f.session.api = APIClient(CONFIG, Mock())
            result = self.f.port.create(definition(), expected_generation=generation)
            self.assertEqual((result.write_status, result.error_code), ('not_sent', 'cancelled'))
            self.f.transport.request.assert_not_called()

    def test_identity_invalidated_during_authorization_never_dispatches(self):
        self.f.auth_hook = self.f.session.invalidate
        result = self.f.create()
        self.assertEqual((result.write_status, result.error_code), ('not_sent', 'cancelled'))
        self.assertEqual(self.f.calls('POST'), [])
        self.assertEqual(self.f.calls('GET'), [])

    def test_read_config_or_generation_change_discards_received_data(self):
        for kind in ('config', 'generation'):
            self.f = SmartRuleFixture()
            def detach(row):
                if kind == 'config':
                    self.f.client.config = replace(CONFIG, site_key='another-site')
                else:
                    self.f.session.invalidate()
                return row
            self.f.read_hook = detach
            with self.assertRaises(APIError) as raised:
                self.read()
            self.assertEqual(raised.exception.code, 'cancelled')

    def test_invalidation_after_valid_response_drops_payload_not_confirmed_outcome(self):
        for kind in ('create', 'update', 'delete'):
            self.f = SmartRuleFixture()
            def detach(row):
                self.f.session.invalidate()
                return row
            self.f.write_hook = detach
            result = getattr(self.f, kind)()
            self.assertEqual(result.write_status, 'confirmed')
            self.assertIsNone(result.registered)
            self.assertIsNone(result.current)
            self.assertFalse(result.reconciled)
            self.assertEqual(self.f.calls('GET'), [])

    def test_invalidation_during_followup_get_cannot_leak_previous_identity_payload(self):
        def detach(row):
            self.f.session.invalidate()
            return row
        self.f.read_hook = detach
        result = self.f.update()
        self.assertEqual(result.write_status, 'confirmed')
        self.assertIsNone(result.registered)
        self.assertIsNone(result.current)
        self.assertFalse(result.reconciled)

    def test_reads_refresh_existing_session_but_unauthorized_does_not_relogin(self):
        self.f.now = 1893456890
        self.read()
        self.assertEqual(sum('/auth/refresh' in call.args[1] for call in self.f.transport.request.call_args_list), 1)
        self.assertEqual(self.f.calls('GET')[0].kwargs['bearer'], 'rotated-' + 'a' * 32)
        def deny(_row):
            raise APIError('unauthorized')
        self.f.read_hook = deny
        with self.assertRaises(APIError):
            self.read()
        self.assertIsNone(self.f.session.principal)

    def test_real_transport_encodes_cursor_and_decimal_strings_on_existing_paths(self):
        opener = Mock()
        identity = {**PRINCIPAL_DATA, 'scopes': ['profile:read', 'automation:read']}
        opener.open.side_effect = [CatalogResponse(TOKEN_DATA), CatalogResponse(identity),
                                   CatalogResponse(identity), CatalogResponse([RULE], meta=page([RULE])['meta'])]
        client = APIClient(CONFIG, HTTPSJSONTransport(CONFIG.base_url, opener))
        session = APIHumanSession(client, lambda: 1000)
        session.sign_in('api@example.invalid', 'synthetic-password')
        result = APISmartRules(session).rules(limit=1, cursor='opaque+/=&?', expected_generation=session.generation)
        request = opener.open.call_args.args[0]
        self.assertEqual(parse_qs(urlsplit(request.full_url).query), {'limit': ['1'], 'cursor': ['opaque+/=&?']})
        self.assertEqual(result.items[0].threshold, Decimal('25.1234'))
        transport = HTTPSJSONTransport(CONFIG.base_url, opener)
        opener.open.side_effect = None
        opener.open.return_value = CatalogResponse(RULE)
        transport.request('PATCH', CONFIG.base_url + '/sites/university-lab/smart-rules/' + KEY_UUID,
                          payload={'threshold': '99999999.9999'}, headers={'If-Match': '"7"'})
        request = opener.open.call_args.args[0]
        self.assertEqual(json.loads(request.data), {'threshold': '99999999.9999'})
        self.assertEqual(request.get_header('If-match'), '"7"')
        opener.open.return_value = Response(b'', status=204)
        self.assertIsNone(transport.request('DELETE', CONFIG.base_url + '/sites/university-lab/smart-rules/' + KEY_UUID,
                                            expected=204, headers={'If-Match': '"7"'}))

    def test_human_openapi_matches_paths_scopes_fields_and_decimal_bounds_not_edge_feed(self):
        specification = Path(__file__).resolve().parents[2] / 'Web/docs/api/openapi.json'
        if not specification.exists():
            self.skipTest('Sibling Web OpenAPI is not included in standalone Desktop checkout.')
        contract = json.loads(specification.read_text(encoding='utf-8'))
        root = '/api/v1/sites/{site_key}/smart-rules'
        for path, method, scope, status in ((root, 'get', 'read', '200'), (root, 'post', 'write', '201'),
                                           (root + '/{rule_uuid}', 'get', 'read', '200'),
                                           (root + '/{rule_uuid}', 'patch', 'write', '200'),
                                           (root + '/{rule_uuid}', 'delete', 'write', '204')):
            operation = contract['paths'][path][method]
            self.assertEqual(operation['x-required-scopes'], ['automation:' + scope])
            self.assertIn(status, operation['responses'])
        fields = contract['components']['schemas']['HumanSmartRuleFields']['properties']
        self.assertEqual(set(fields), set(_FIELDS))
        self.assertEqual(fields['threshold']['type'], 'string')
        self.assertEqual(fields['direction']['enum'], ['above', 'below'])
        self.assertNotIn('is_enabled', fields)
        self.assertNotIn('actuator_id', fields)
        for name in ('threshold', 'hysteresis'):
            self.assertRegex(RULE[name], fields[name]['pattern'])
        props = contract['components']['schemas']['HumanSmartRule']['allOf'][1]['properties']
        self.assertEqual(props['version']['maximum'], 4294967295)
        self.assertEqual(props['actuator_type']['enum'], ['water_pump', 'light', 'fan'])
