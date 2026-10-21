"""Definition writes on the shared API; synthetic HTTPS, never schedules/hardware."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import json
from pathlib import Path
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError
from uuid import UUID

from services.api_automations import APIAutomations
from services.api_client import APIError, HTTPSJSONTransport
from tests.test_api_automations import RULE
from tests.test_api_catalogs import CONFIG
from tests.test_api_control import ControlFixture
from tests.test_camera_api import KEY_UUID, Response


class AutomationWriteFixture(ControlFixture):
    def __init__(self):
        super().__init__()
        self.identity['scopes'] += ['automation:read', 'automation:write']
        self.rules = {KEY_UUID: deepcopy(RULE)}
        self.write_hook = self.read_hook = None
        self.port = APIAutomations(self.session)

    def request(self, method, url, **kwargs):
        prefix = CONFIG.base_url + '/sites/university-lab/automations'
        if not url.startswith(prefix):
            return super().request(method, url, **kwargs)
        key = url[len(prefix):].lstrip('/')
        if method == 'POST':
            payload = deepcopy(kwargs['payload'])
            key = payload['rule_uuid']
            row = {**deepcopy(RULE), **payload, 'version': 1, 'is_enabled': False}
            self.rules[key] = deepcopy(row)
        elif method == 'PATCH':
            if key not in self.rules:
                raise APIError('forbidden')
            row = deepcopy(self.rules[key])
            if kwargs['headers']['If-Match'] != '"' + str(row['version']) + '"':
                raise APIError('version_conflict')
            row.update(deepcopy(kwargs['payload']), version=row['version'] + 1, next_run_at=None)
            self.rules[key] = deepcopy(row)
        elif method == 'GET':
            if key not in self.rules:
                raise APIError('forbidden')  # Existing transport masks404.
            row = deepcopy(self.rules[key])
            return self.read_hook(row) if self.read_hook else row
        elif method == 'DELETE':
            if key not in self.rules:
                raise APIError('forbidden')
            if kwargs['headers']['If-Match'] != '"' + str(self.rules[key]['version']) + '"':
                raise APIError('version_conflict')
            del self.rules[key]  # Fixture hides the soft-deleted row, like GET.
            return self.write_hook(None) if self.write_hook else None
        else:
            raise AssertionError('Unexpected method')
        return self.write_hook(row) if self.write_hook else row

    def create(self, **kwargs):
        return self.port.create(RULE['name'], deepcopy(RULE['action']), deepcopy(RULE['schedule']),
                                expected_generation=self.session.generation, **kwargs)

    def update(self, patch=None, version=7):
        return self.port.update(KEY_UUID, version, {'name': 'Editada'} if patch is None else patch,
                                expected_generation=self.session.generation)


class APIAutomationWriteTests(unittest.TestCase):
    def setUp(self):
        self.f = AutomationWriteFixture()

    def test_delete_uses_one_versioned_204_without_body_or_idempotency_and_does_not_infer_404(self):
        result = self.f.port.delete(KEY_UUID, 7, expected_generation=self.f.session.generation)
        call = self.f.calls('DELETE')[0]
        self.assertEqual(call.kwargs['headers'], {'If-Match': '"7"'})
        self.assertIsNone(call.kwargs['payload'])
        self.assertEqual(call.kwargs['expected'], 204)
        self.assertEqual((result.operation, result.expected_version, result.write_status), ('delete', 7, 'confirmed'))
        self.assertIsNone(result.registered)
        self.assertIsNone(result.idempotency_key)
        self.assertFalse(result.reconciled)
        self.assertEqual(result.reconcile_error_code, 'forbidden')  # 403/404 masking is NOT absence evidence.
        self.assertEqual((len(self.f.calls('DELETE')), len(self.f.calls('GET'))), (1, 1))
        self.assertEqual(self.f.calls('POST') + self.f.calls('PATCH'), [])

    def test_delete_stale_version_rejects_without_overwrite_then_reads_current_definition(self):
        self.f.rules[KEY_UUID]['version'] = 8
        result = self.f.port.delete(KEY_UUID, 7, expected_generation=self.f.session.generation)
        self.assertEqual((result.write_status, result.error_code), ('rejected', 'version_conflict'))
        self.assertEqual(result.current.version, 8)
        self.assertTrue(result.reconciled)
        self.assertIn(KEY_UUID, self.f.rules)
        self.assertEqual(len(self.f.calls('DELETE')), 1)

    def test_lost_delete_or_invalid_success_stays_uncertain_even_when_get_is_masked_404(self):
        for response in (APIError('unavailable'), {}):
            self.f = AutomationWriteFixture()
            def fail(_row):
                if isinstance(response, APIError):
                    raise response
                return response
            self.f.write_hook = fail
            result = self.f.port.delete(KEY_UUID, 7, expected_generation=self.f.session.generation)
            self.assertEqual(result.write_status, 'unconfirmed')
            self.assertEqual(result.reconcile_error_code, 'forbidden')
            self.assertFalse(result.reconciled)
            self.assertEqual((len(self.f.calls('DELETE')), len(self.f.calls('GET'))), (1, 1))

    def test_delete_validates_uuid_version_and_generation_before_any_io(self):
        for key, version in (('../rule', 1), (KEY_UUID, True), (KEY_UUID, 0), (KEY_UUID, '7')):
            with self.assertRaises(APIError):
                self.f.port.delete(key, version, expected_generation=self.f.session.generation)
        self.f.transport.request.assert_not_called()
        result = self.f.port.delete(KEY_UUID, 7, expected_generation=-1)
        self.assertEqual(result.write_status, 'not_sent')
        self.f.transport.request.assert_not_called()

    def test_delete_revalidates_role_and_drops_old_account_payload_after_valid_204(self):
        self.f.identity['role_key'] = 'operator'
        result = self.f.port.delete(KEY_UUID, 7, expected_generation=self.f.session.generation)
        self.assertEqual(result.write_status, 'not_sent')
        self.assertEqual(self.f.calls('DELETE'), [])
        self.f = AutomationWriteFixture()
        def detach(_row):
            self.f.session.invalidate()
            return None
        self.f.write_hook = detach
        result = self.f.port.delete(KEY_UUID, 7, expected_generation=self.f.session.generation)
        self.assertEqual(result.write_status, 'confirmed')  # Valid response, not rollback; no UI ownership.
        self.assertIsNone(result.current)
        self.assertFalse(result.reconciled)
        self.assertEqual(self.f.calls('GET'), [])

    def test_real_delete_transport_accepts_only_empty_204_with_exact_precondition(self):
        opener = Mock()
        opener.open.return_value = Response(b'', status=204)
        transport = HTTPSJSONTransport(CONFIG.base_url, opener)
        self.assertIsNone(transport.request('DELETE', CONFIG.base_url + '/sites/university-lab/automations/' + KEY_UUID,
                                            expected=204, headers={'If-Match': '"7"'}))
        request = opener.open.call_args.args[0]
        self.assertEqual(request.get_method(), 'DELETE')
        self.assertEqual(request.get_header('If-match'), '"7"')
        self.assertIsNone(request.data)
        for raw, status in ((b'{}', 204), (b'', 200)):
            opener.open.return_value = Response(raw, status=status)
            with self.assertRaises(APIError):
                transport.request('DELETE', CONFIG.base_url + '/sites/university-lab/automations/' + KEY_UUID, expected=204)

    def test_create_posts_once_with_new_uuid_and_idempotency_then_reads_same_paused_rule(self):
        result = self.f.create()
        post, get = self.f.calls('POST'), self.f.calls('GET')
        self.assertEqual((len(post), len(get)), (1, 1))
        self.assertEqual(post[0].kwargs['expected'], 201)
        self.assertEqual(post[0].kwargs['headers'], {'Idempotency-Key': result.idempotency_key})
        self.assertEqual(UUID(result.rule_uuid).version, 4)
        self.assertEqual(UUID(result.idempotency_key).version, 4)
        self.assertNotEqual(result.rule_uuid, result.idempotency_key)
        self.assertTrue(get[0].args[1].endswith('/automations/' + result.rule_uuid))
        self.assertEqual(post[0].kwargs['bearer'], get[0].kwargs['bearer'])
        self.assertEqual(result.write_status, 'confirmed')
        self.assertTrue(result.reconciled)
        self.assertFalse(result.registered.is_enabled)
        self.assertIsNone(result.registered.next_run_at)
        self.assertEqual(result.registered.version, 1)
        self.assertNotIn('is_enabled', post[0].kwargs['payload'])

    def test_update_requires_exact_version_as_strong_if_match_and_does_not_send_a_new_create(self):
        result = self.f.update({'name': ' Editada ', 'action': deepcopy(RULE['action'])})
        patch = self.f.calls('PATCH')
        self.assertEqual(len(patch), 1)
        self.assertEqual(self.f.calls('POST'), [])
        self.assertEqual(patch[0].kwargs['headers'], {'If-Match': '"7"'})
        self.assertEqual(patch[0].kwargs['expected'], 200)
        self.assertEqual(result.expected_version, 7)
        self.assertEqual(result.registered.version, 8)
        self.assertEqual(result.registered.name, 'Editada')
        self.assertEqual(result.registered.action.target_state, 0)
        self.assertIsNone(result.idempotency_key)
        self.assertEqual(set(patch[0].kwargs['payload']), {'name', 'action'})

    def test_edit_does_not_toggle_an_already_enabled_rule_or_invent_next_run(self):
        self.f.rules[KEY_UUID]['is_enabled'] = True
        result = self.f.update()
        self.assertTrue(result.registered.is_enabled)
        self.assertIsNone(result.registered.next_run_at)
        self.assertNotIn('is_enabled', self.f.calls('PATCH')[0].kwargs['payload'])

    def test_stale_412_is_explicit_rejection_and_get_does_not_overwrite_newer_definition(self):
        result = self.f.update(version=6)
        self.assertEqual((result.write_status, result.error_code), ('rejected', 'version_conflict'))
        self.assertIsNone(result.registered)
        self.assertEqual(result.current.version, 7)
        self.assertEqual(result.current.name, RULE['name'])
        self.assertEqual(len(self.f.calls('PATCH')), 1)
        self.assertEqual(self.f.calls('POST'), [])

    def test_lost_create_or_patch_response_remains_uncertain_even_when_get_matches(self):
        for kind in ('create', 'update'):
            self.f = AutomationWriteFixture()
            self.f.write_hook = lambda row: (_ for _ in ()).throw(TimeoutError('private secret'))
            result = getattr(self.f, kind)()
            self.assertEqual(result.write_status, 'unconfirmed')
            self.assertIsNone(result.registered)
            self.assertTrue(result.reconciled)
            self.assertIsNotNone(result.current)
            self.assertEqual(len(self.f.calls('POST')) + len(self.f.calls('PATCH')), 1)
            self.assertNotIn('private secret', repr(result))

    def test_current_definition_can_be_newer_or_different_than_registered_response(self):
        self.f.read_hook = lambda row: {**row, 'version': row['version'] + 1, 'name': 'Otro administrador'}
        result = self.f.update()
        self.assertEqual(result.write_status, 'confirmed')
        self.assertTrue(result.reconciled)
        self.assertEqual((result.registered.version, result.current.version), (8, 9))
        self.assertEqual((result.registered.name, result.current.name), ('Editada', 'Otro administrador'))
        self.assertEqual(len(self.f.calls('PATCH')), 1)

    def test_later_get_failure_does_not_deny_a_confirmed_definition_write(self):
        self.f.read_hook = lambda row: (_ for _ in ()).throw(APIError('forbidden'))
        result = self.f.update()
        self.assertEqual(result.write_status, 'confirmed')
        self.assertIsNotNone(result.registered)
        self.assertFalse(result.reconciled)
        self.assertIsNone(result.current)
        self.assertEqual(result.reconcile_error_code, 'forbidden')
        self.assertEqual(len(self.f.calls('PATCH')), 1)

    def test_creation_response_must_be_paused_version_one_and_match_definition(self):
        for changes in ({'is_enabled': True}, {'version': 2}, {'name': 'Different'}, {'rule_uuid': KEY_UUID},
                        {'action': {**RULE['action'], 'target_state': 1}}):
            self.f = AutomationWriteFixture()
            self.f.write_hook = lambda row: {**row, **changes}
            result = self.f.create()
            self.assertEqual(result.write_status, 'unconfirmed')
            self.assertEqual(result.error_code, 'invalid_response')
            self.assertIsNone(result.registered)
            self.assertTrue(result.reconciled)
            self.assertEqual(len(self.f.calls('POST')), 1)

    def test_patch_response_must_match_uuid_changed_fields_and_exact_next_version(self):
        for changes in ({'version': 7}, {'version': 9}, {'name': 'Different'}, {'rule_uuid': 'bad'}):
            self.f = AutomationWriteFixture()
            self.f.write_hook = lambda row: {**row, **changes}
            result = self.f.update()
            self.assertEqual(result.write_status, 'unconfirmed')
            self.assertIsNone(result.registered)
            self.assertEqual(len(self.f.calls('PATCH')), 1)

    def test_weekdays_are_detached_and_canonicalized_without_changing_occurrence_time(self):
        schedule = {**RULE['schedule'], 'schedule_type': 'weekdays', 'iso_weekdays': [5, 1, 3]}
        original = deepcopy(schedule)
        result = self.f.port.create('Días', RULE['action'], schedule, expected_generation=self.f.session.generation)
        self.assertEqual(schedule, original)
        self.assertEqual(result.registered.schedule.iso_weekdays, (1, 3, 5))
        self.assertEqual(self.f.calls('POST')[0].kwargs['payload']['schedule']['iso_weekdays'], [1, 3, 5])
        self.assertEqual(result.registered.schedule.time_of_day, '08:30:00')

    def test_once_timestamp_can_return_equivalent_microsecond_format_without_false_uncertainty(self):
        schedule = {'schedule_type': 'once', 'once_at': '2026-10-21T08:30:00Z', 'misfire_grace_seconds': 300}
        self.f.write_hook = lambda row: {**row, 'schedule': {**row['schedule'], 'once_at': '2026-10-21T08:30:00.000000Z'}}
        result = self.f.port.create('Una vez', RULE['action'], schedule, expected_generation=self.f.session.generation)
        self.assertEqual(result.write_status, 'confirmed')

    def test_dose_definition_uses_ml_without_calibrating_or_creating_manual_commands(self):
        action = {'action_key': 'nutrient_dose', 'actuator_key': 'flora_grow_pump',
                  'nutrient_key': 'flora_grow', 'amount_ml': 1.25}
        result = self.f.port.create('Dosis', action, RULE['schedule'], expected_generation=self.f.session.generation)
        self.assertEqual(result.registered.action.amount_ml, 1.25)
        self.assertIsNone(result.registered.action.duration_seconds)
        self.assertTrue(all('/automations' in call.args[1] for call in self.f.calls('POST')))

    def test_invalid_definition_patch_version_or_ids_are_rejected_before_auth_or_resource_io(self):
        for patch in ({}, {'name': None}, {'name': ''}, {'name': 'x' * 101}, {'is_enabled': True},
                      {'rule_uuid': KEY_UUID}, {'actuator_id': 1}, {'schedule': {}},
                      {'action': {**RULE['action'], 'duration_seconds': 1}}):
            with self.subTest(patch=patch), self.assertRaises(APIError):
                self.f.update(patch)
        for version in (0, -1, True, '7', 7.0):
            with self.assertRaises(APIError):
                self.f.update(version=version)
        for key in (None, 7, '../commands'):
            with self.assertRaises(APIError):
                self.f.port.update(key, 7, {'name': 'x'}, expected_generation=self.f.session.generation)
        self.f.transport.request.assert_not_called()

    def test_create_rejects_bad_or_overprecise_dose_without_rounding_or_calling_server(self):
        for amount in (0, -1, True, float('nan'), 1.0001, '1.25'):
            action = {'action_key': 'nutrient_dose', 'actuator_key': 'flora_grow_pump',
                      'nutrient_key': 'flora_grow', 'amount_ml': amount}
            with self.assertRaises(APIError):
                self.f.port.create('Dosis', action, RULE['schedule'], expected_generation=self.f.session.generation)
        self.f.transport.request.assert_not_called()

    def test_revalidated_operator_or_missing_scope_cannot_mutate_even_with_cached_admin(self):
        for changes in ({'role_key': 'operator'}, {'scopes': ['profile:read', 'automation:read']}):
            self.f = AutomationWriteFixture()
            self.f.identity.update(changes)
            result = self.f.update()
            self.assertEqual((result.write_status, result.error_code), ('not_sent', 'forbidden'))
            self.assertEqual(self.f.calls('PATCH') + self.f.calls('GET'), [])

    def test_stale_generation_before_worker_cannot_adopt_new_login_or_write(self):
        generation = self.f.session.generation
        self.f.session.invalidate()
        result = self.f.port.update(KEY_UUID, 7, {'name': 'x'}, expected_generation=generation)
        self.assertEqual((result.write_status, result.error_code), ('not_sent', 'cancelled'))
        self.f.transport.request.assert_not_called()

    def test_config_changed_during_auth_does_not_send_to_new_site(self):
        self.f.auth_hook = lambda: setattr(self.f.client, 'config', replace(CONFIG, site_key='another-site'))
        result = self.f.update()
        self.assertEqual(result.write_status, 'not_sent')
        self.assertEqual(self.f.calls('PATCH') + self.f.calls('GET'), [])

    def test_valid_response_then_logout_keeps_classification_but_clears_account_payloads(self):
        def logout(row):
            self.f.session.invalidate()
            return row
        self.f.write_hook = logout
        result = self.f.update()
        self.assertEqual(result.write_status, 'confirmed')
        self.assertIsNone(result.registered)
        self.assertIsNone(result.current)
        self.assertFalse(result.reconciled)
        self.assertEqual(self.f.calls('GET'), [])

    def test_source_inputs_are_detached_before_revalidation_and_preserve_intended_patch(self):
        patch = {'name': 'Original', 'action': deepcopy(RULE['action']), 'schedule': deepcopy(RULE['schedule'])}
        def mutate_input():
            patch['name'] = 'Alterada'
            patch['action']['target_state'] = 1
            patch['schedule']['time_of_day'] = '20:00:00'
        self.f.auth_hook = mutate_input
        result = self.f.update(patch)
        self.assertEqual(result.registered.name, 'Original')
        self.assertEqual(result.registered.action.target_state, 0)
        self.assertEqual(result.registered.schedule.time_of_day, '08:30:00')

    def test_resource_rejections_422_and_timeouts_are_not_automatically_replayed(self):
        for code in ('forbidden', 'conflict', 'version_conflict', 'invalid_response', 'unavailable'):
            self.f = AutomationWriteFixture()
            self.f.write_hook = lambda row: (_ for _ in ()).throw(APIError(code))
            result = self.f.update()
            self.assertEqual(result.write_status, 'rejected' if code in ('forbidden', 'conflict', 'version_conflict') else 'unconfirmed')
            self.assertEqual(len(self.f.calls('PATCH')), 1)
            self.assertEqual(len(self.f.calls('GET')), 1)

    def test_each_new_explicit_create_has_new_keys_not_a_retry_of_an_uncertain_action(self):
        first, second = self.f.create(), self.f.create()
        self.assertNotEqual(first.rule_uuid, second.rule_uuid)
        self.assertNotEqual(first.idempotency_key, second.idempotency_key)
        self.assertEqual(len(self.f.calls('POST')), 2)

    def test_write_result_and_nested_definitions_are_frozen(self):
        result = self.f.update()
        for obj, field in ((result, 'write_status'), (result.registered, 'version'), (result.current.action, 'target_state')):
            with self.assertRaises(FrozenInstanceError):
                setattr(obj, field, 'changed')

    def test_real_transport_distinguishes_412_from_auth_409_422_and_masked_404(self):
        for status, code in ((412, 'version_conflict'), (401, 'unauthorized'), (409, 'conflict'),
                             (422, 'invalid_response'), (404, 'forbidden')):
            opener = Mock()
            opener.open.side_effect = HTTPError(CONFIG.base_url, status, 'private diagnostic', {}, None)
            transport = HTTPSJSONTransport(CONFIG.base_url, opener)
            with self.assertRaises(APIError) as caught:
                transport.request('PATCH', CONFIG.base_url + '/sites/university-lab/automations/' + KEY_UUID)
            self.assertEqual(caught.exception.code, code)
            self.assertNotIn('private diagnostic', str(caught.exception))

    def test_openapi_preserves_existing_write_scopes_creation_idempotency_and_patch_412(self):
        specification = Path(__file__).resolve().parents[2] / 'Web/docs/api/openapi.json'
        if not specification.exists():
            self.skipTest('Sibling Web OpenAPI is not included in standalone Desktop checkout.')
        contract = json.loads(specification.read_text(encoding='utf-8'))
        create = contract['paths']['/api/v1/sites/{site_key}/automations']['post']
        patch = contract['paths']['/api/v1/sites/{site_key}/automations/{rule_uuid}']['patch']
        delete = contract['paths']['/api/v1/sites/{site_key}/automations/{rule_uuid}']['delete']
        self.assertEqual(create['x-required-scopes'], ['automation:write'])
        self.assertEqual(patch['x-required-scopes'], ['automation:write'])
        self.assertIn('201', create['responses'])
        self.assertIn('412', patch['responses'])
        self.assertTrue(any('Idempotency' in str(item) for item in create['parameters']))
        self.assertTrue(any('IfMatch' in str(item) for item in patch['parameters']))
        self.assertEqual(delete['x-required-scopes'], ['automation:write'])
        self.assertIn('204', delete['responses'])
        self.assertIn('412', delete['responses'])
        self.assertTrue(any('IfMatch' in str(item) for item in delete['parameters']))
