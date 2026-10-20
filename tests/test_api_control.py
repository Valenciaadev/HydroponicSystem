"""Shared manual control API consumer; synthetic HTTPS only, never real equipment."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, asdict, replace
import json
from pathlib import Path
import unittest
from unittest.mock import Mock
from uuid import UUID

from services.api_client import APIClient, APIError, HTTPSJSONTransport, _expiry
from services.api_control import APIControl, _command, _dosing
from services.api_session import APIHumanSession
from tests.test_api_catalogs import CONFIG
from tests.test_camera_api import KEY_UUID, PRINCIPAL_DATA, TOKEN_DATA, Response


STAMP, EXPIRES = '2026-10-20T08:00:00Z', '2026-10-20T08:05:00Z'
COMMAND = {'command_uuid': KEY_UUID, 'actuator_key': 'fan', 'command_key': 'set_state',
           'target_state': 0, 'duration_ms': None, 'status_key': 'pending',
           'requested_at': STAMP, 'sent_at': None, 'acknowledged_at': None,
           'failed_at': None, 'expires_at': EXPIRES, 'error_code': None, 'error_message': None,
           'physical_evidence': {'accepted_at': None, 'completed_at': None,
                                 'completion_basis': None, 'reported_state': None}}
DOSING = {'request_uuid': KEY_UUID, 'nutrient_key': 'flora_grow', 'actuator_key': 'flora_grow_pump',
          'amount_ml': 1.25, 'status_key': 'pending', 'command_uuid': None, 'application_uuid': None,
          'requested_at': STAMP, 'expires_at': EXPIRES, 'correlated_at': None,
          'completed_at': None, 'failed_at': None, 'error_message': None, 'updated_at': STAMP}


def row_for(resource, payload):
    return {**deepcopy(COMMAND if resource == 'commands' else DOSING), **payload}


class ControlFixture:
    def __init__(self):
        self.transport = Mock()
        self.client = APIClient(CONFIG, self.transport)
        self.identity = {**PRINCIPAL_DATA, 'role_key': 'administrator',
                         'scopes': ['profile:read', 'command:write', 'command:read', 'dosing:write', 'dosing:read']}
        self.now = 1000
        self.session = APIHumanSession(self.client, lambda: self.now)
        self.rows = {}
        self.post_hook = self.get_hook = self.auth_hook = None
        self.transport.request.side_effect = self.request
        self.session.sign_in('api@example.invalid', 'synthetic-password')
        self.transport.request.reset_mock()
        self.service = APIControl(self.session)

    def request(self, method, url, **kwargs):
        if url.endswith('/auth/token'):
            return TOKEN_DATA
        if url.endswith('/auth/refresh'):
            return {**TOKEN_DATA, 'access_token': 'rotated-' + 'a' * 32,
                    'refresh_token': 'rotated-' + 'r' * 32,
                    'access_expires_at': '2030-01-01T00:30:00Z'}
        if url.endswith('/auth/logout'):
            return None
        if url.endswith('/me'):
            if self.auth_hook:
                self.auth_hook()
            return self.identity
        prefix = CONFIG.base_url + '/sites/university-lab/'
        if not url.startswith(prefix):
            raise AssertionError('Unexpected site/origin')
        resource, _, key = url[len(prefix):].partition('/')
        if method == 'POST':
            payload = kwargs['payload']
            item = row_for(resource, payload)
            self.rows[(resource, payload.get('command_uuid', payload.get('request_uuid')))] = item
            return self.post_hook(item) if self.post_hook else item
        if method == 'GET':
            item = self.rows.get((resource, key))
            if self.get_hook:
                return self.get_hook(item)
            if item is None:
                raise APIError('forbidden')  # Existing transport deliberately masks 404.
            return item
        raise AssertionError('Unexpected method')

    def submit(self, kind='command', **options):
        arguments = {'expires_at': EXPIRES, 'expected_generation': self.session.generation, **options}
        if kind == 'command':
            return self.service.set_state('fan', 0, **arguments)
        return self.service.dose('flora_grow', 1.25, **arguments)

    def calls(self, method):
        return [call for call in self.transport.request.call_args_list
                if call.args[0] == method and '/sites/' in call.args[1]]


class APIControlTests(unittest.TestCase):
    def setUp(self):
        self.f = ControlFixture()

    def test_each_intent_posts_once_as_202_then_gets_exact_uuid_on_same_identity(self):
        for kind, resource in (('command', 'commands'), ('dose', 'dosing-requests')):
            with self.subTest(kind=kind):
                self.f = ControlFixture()
                result = self.f.submit(kind)
                self.assertEqual(result.write_status, 'confirmed')
                self.assertTrue(result.reconciled)
                self.assertEqual(result.registered, result.current)
                self.assertEqual(result.registered.status_key, 'pending')
                post, get = self.f.calls('POST'), self.f.calls('GET')
                self.assertEqual((len(post), len(get)), (1, 1))
                self.assertEqual(post[0].kwargs['expected'], 202)
                self.assertTrue(get[0].args[1].endswith('/' + resource + '/' + result.intent_uuid))
                self.assertEqual(post[0].kwargs['bearer'], get[0].kwargs['bearer'])
                self.assertEqual(post[0].kwargs['headers'], {'Idempotency-Key': result.idempotency_key})
                self.assertEqual(UUID(result.intent_uuid).version, 4)
                self.assertEqual(UUID(result.idempotency_key).version, 4)
                self.assertNotEqual(result.intent_uuid, result.idempotency_key)

    def test_frozen_result_preserves_zero_null_and_dosing_has_no_duration_or_core_id(self):
        command = self.f.submit()
        dose = self.f.submit('dose')
        self.assertEqual(command.current.target_state, 0)
        self.assertIsNone(command.current.physical_evidence.reported_state)
        self.assertIsNone(command.current.physical_evidence.completed_at)
        self.assertIsNone(dose.current.command_uuid)
        self.assertIsNone(dose.current.application_uuid)
        self.assertEqual(set(self.f.calls('POST')[1].kwargs['payload']),
                         {'request_uuid', 'nutrient_key', 'amount_ml', 'expires_at'})
        for obj, field in ((command, 'write_status'), (command.current, 'status_key'),
                           (command.current.physical_evidence, 'reported_state'), (dose.current, 'amount_ml')):
            with self.subTest(field=field), self.assertRaises(FrozenInstanceError):
                setattr(obj, field, 'changed')
        self.assertNotIn(TOKEN_DATA['access_token'], repr((command, dose)))
        self.assertNotIn('actuator_id', repr(command))

    def test_next_explicit_intent_uses_new_identity_keys_not_a_silent_replay(self):
        first, second = self.f.submit(), self.f.submit()
        self.assertNotEqual(first.intent_uuid, second.intent_uuid)
        self.assertNotEqual(first.idempotency_key, second.idempotency_key)
        self.assertEqual(len(self.f.calls('POST')), 2)

    def test_timeout_with_matching_get_stays_uncertain_without_reposting(self):
        for kind in ('command', 'dose'):
            self.f = ControlFixture()
            self.f.post_hook = lambda row: (_ for _ in ()).throw(TimeoutError('private secret'))
            result = self.f.submit(kind)
            self.assertEqual(result.write_status, 'unconfirmed')
            self.assertEqual(result.error_code, 'unavailable')
            self.assertIsNone(result.registered)
            self.assertTrue(result.reconciled)
            self.assertIsNotNone(result.current)
            self.assertEqual(len(self.f.calls('POST')), 1)
            self.assertNotIn('private secret', repr(result))

    def test_get_failure_after_registration_does_not_deny_or_retry_post(self):
        for kind in ('command', 'dose'):
            self.f = ControlFixture()
            self.f.get_hook = lambda row: (_ for _ in ()).throw(APIError('unavailable'))
            result = self.f.submit(kind)
            self.assertEqual(result.write_status, 'confirmed')
            self.assertFalse(result.reconciled)
            self.assertEqual(result.reconcile_error_code, 'unavailable')
            self.assertEqual((len(self.f.calls('POST')), len(self.f.calls('GET'))), (1, 1))

    def test_auth_rejection_conflict_422_and_unavailability_are_not_retried(self):
        for kind in ('command', 'dose'):
            for code in ('unauthorized', 'forbidden', 'conflict', 'invalid_response', 'unavailable'):
                with self.subTest(kind=kind, code=code):
                    self.f = ControlFixture()
                    self.f.post_hook = lambda row: (_ for _ in ()).throw(APIError(code))
                    result = self.f.submit(kind)
                    self.assertEqual(result.write_status, 'rejected' if code in
                                     ('unauthorized', 'forbidden', 'conflict') else 'unconfirmed')
                    self.assertEqual(len(self.f.calls('POST')), 1)
                    if code == 'unauthorized':
                        self.assertIsNone(self.f.session.principal)
                        self.assertEqual(self.f.calls('GET'), [])

    def test_missing_reconciliation_resource_is_not_proof_that_post_failed(self):
        self.f.post_hook = lambda row: (_ for _ in ()).throw(APIError('unavailable'))
        self.f.get_hook = lambda row: (_ for _ in ()).throw(APIError('forbidden'))
        result = self.f.submit()
        self.assertEqual(result.write_status, 'unconfirmed')
        self.assertFalse(result.reconciled)
        self.assertEqual(result.reconcile_error_code, 'forbidden')
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_unexpected_or_different_post_intent_never_confirms(self):
        variants = [None, {'actuator_id': 7}, {'target_state': 1},
                    {'expires_at': '2026-10-20T08:06:00Z'}, {'command_key': 'run_for'}]
        for extra in variants:
            self.f.post_hook = lambda real, extra=extra: None if extra is None else {**real, **extra}
            with self.subTest(extra=extra):
                result = self.f.submit()
                self.assertEqual(result.write_status, 'unconfirmed')
                self.assertTrue(result.reconciled)

    def test_reconciliation_different_intent_never_becomes_current(self):
        for kind, field, wrong in (('command', 'target_state', 1), ('dose', 'amount_ml', 2.5),
                                    ('dose', 'nutrient_key', 'flora_micro')):
            self.f = ControlFixture()
            self.f.get_hook = lambda row: {**row, field: wrong}
            result = self.f.submit(kind)
            self.assertEqual(result.write_status, 'confirmed')
            self.assertFalse(result.reconciled)
            self.assertIsNone(result.current)
            self.assertEqual(result.reconcile_error_code, 'invalid_response')

    def test_roles_scopes_membership_and_uuid_revalidated_before_dispatch(self):
        for change in ({'role_key': 'operator'}, {'scopes': ['profile:read']},
                       {'site_keys': ['other-site']}, {'status_key': 'suspended'},
                       {'principal_uuid': '11111111-1111-4111-8111-111111111111'}):
            for kind in ('command', 'dose'):
                self.f = ControlFixture()
                self.f.identity.update(change)
                result = self.f.submit(kind)
                self.assertEqual(result.write_status, 'not_sent')
                self.assertEqual(self.f.calls('POST'), [])

    def test_missing_read_scope_does_not_reject_successful_registration(self):
        self.f.identity['scopes'].remove('command:read')
        result = self.f.submit()
        self.assertEqual(result.write_status, 'confirmed')
        self.assertFalse(result.reconciled)
        self.assertEqual(result.reconcile_error_code, 'forbidden')
        self.assertEqual(self.f.calls('GET'), [])

    def test_stale_generation_or_configuration_cannot_send_to_new_context(self):
        for changed in ('generation', 'site', 'client'):
            self.f = ControlFixture()
            generation = self.f.session.generation
            if changed == 'generation':
                self.f.session.invalidate()
            elif changed == 'site':
                self.f.client.config = replace(CONFIG, site_key='other-site')
            else:
                self.f.session.api = APIClient(CONFIG, Mock())
            result = self.f.submit(expected_generation=generation)
            self.assertEqual(result.write_status, 'not_sent')
            self.f.transport.request.assert_not_called()

    def test_logout_during_post_or_get_strips_payload_without_claiming_rollback(self):
        for kind in ('command', 'dose'):
            for stage in ('post', 'get'):
                self.f = ControlFixture()
                def logout(row):
                    self.f.session.invalidate()
                    return row
                setattr(self.f, stage + '_hook', logout)
                result = self.f.submit(kind)
                self.assertEqual(result.write_status, 'confirmed')
                self.assertFalse(result.reconciled)
                self.assertIsNone(result.registered)
                self.assertIsNone(result.current)
                self.assertEqual(len(self.f.calls('GET')), int(stage == 'get'))

    def test_site_change_during_post_never_queries_new_site(self):
        def change(row):
            self.f.client.config = replace(CONFIG, site_key='other-site')
            return row
        self.f.post_hook = change
        result = self.f.submit()
        self.assertEqual(result.write_status, 'confirmed')
        self.assertIsNone(result.registered)
        self.assertEqual(self.f.calls('GET'), [])

    def test_expired_or_malformed_input_fails_before_auth_and_bool_is_not_integer(self):
        for state in (True, '0', None, -1, 2):
            with self.subTest(state=state), self.assertRaises(APIError):
                self.f.service.set_state('fan', state, expires_at=EXPIRES, expected_generation=0)
        for key in ('../fan', 'fan?site=other', 'unknown', 1):
            with self.subTest(key=key), self.assertRaises(APIError):
                self.f.service.set_state(key, 0, expires_at=EXPIRES, expected_generation=0)
        for expiry in ('1970-01-01T00:00:01Z', '2026-10-20', '2026-10-20T00:00:00+00:00'):
            with self.assertRaises(APIError):
                self.f.submit(expires_at=expiry)
        self.f.transport.request.assert_not_called()

    def test_doses_reject_zero_nonfinite_excess_precision_and_overflow_without_rounding(self):
        for amount in (0, -1, True, '1.25', None, float('nan'), float('inf'), .0001, 1.2345, 10000000):
            with self.subTest(amount=amount), self.assertRaises(APIError):
                self.f.service.dose('flora_grow', amount, expires_at=EXPIRES, expected_generation=0)
        with self.assertRaises(APIError):
            self.f.service.dose('unknown', 1, expires_at=EXPIRES, expected_generation=0)
        self.f.transport.request.assert_not_called()
        for amount in (.001, 1, 9999999.999):
            self.assertEqual(self.f.service.dose('flora_grow', amount, expires_at=EXPIRES,
                             expected_generation=0).registered.amount_ml, amount)

    def test_expiration_is_rechecked_after_authentication_before_post(self):
        self.f.now = _expiry(EXPIRES) - 1
        self.f.auth_hook = lambda: setattr(self.f, 'now', _expiry(EXPIRES))
        result = self.f.submit()
        self.assertEqual(result.write_status, 'not_sent')
        self.assertEqual(self.f.calls('POST'), [])

    def test_refresh_uses_shared_family_once_and_uncertain_rotation_never_sends(self):
        self.f.now = _expiry(TOKEN_DATA['access_expires_at']) - 10
        result = self.f.submit(expires_at='2030-01-01T00:25:00Z')
        self.assertEqual(result.write_status, 'confirmed')
        calls = self.f.transport.request.call_args_list
        self.assertEqual(sum(call.args[1].endswith('/auth/refresh') for call in calls), 1)
        self.assertTrue(self.f.calls('POST')[0].kwargs['bearer'].startswith('rotated-'))
        self.f = ControlFixture()
        self.f.now = _expiry(TOKEN_DATA['access_expires_at']) - 10
        original = self.f.request
        def request(method, url, **kwargs):
            if url.endswith('/auth/refresh'):
                raise TimeoutError('private rotation')
            return original(method, url, **kwargs)
        self.f.transport.request.side_effect = request
        self.assertEqual(self.f.submit(expires_at='2030-01-01T00:25:00Z').write_status, 'not_sent')
        self.assertEqual(self.f.calls('POST'), [])
        self.assertIsNone(self.f.session.principal)

    def test_direct_get_requires_exact_uuid_and_rejects_path_injection_before_auth(self):
        for method, fixture in ((self.f.service.command, COMMAND), (self.f.service.dosing_request, DOSING)):
            resource = 'commands' if fixture is COMMAND else 'dosing-requests'
            self.f.rows[(resource, KEY_UUID)] = deepcopy(fixture)
            self.assertEqual(method(KEY_UUID, expected_generation=0).status_key, 'pending')
            self.f.get_hook = lambda row: {**row, ('command_uuid' if fixture is COMMAND else 'request_uuid'):
                                          '11111111-1111-4111-8111-111111111111'}
            with self.assertRaises(APIError):
                method(KEY_UUID, expected_generation=0)
            self.f.get_hook = None
            self.f.transport.request.reset_mock()
            with self.assertRaises(APIError):
                method('../other?token=private', expected_generation=0)
            self.f.transport.request.assert_not_called()

    def test_physical_evidence_and_raw_error_messages_are_not_conflated_or_exposed(self):
        row = deepcopy(COMMAND)
        row.update(status_key='sent', sent_at=STAMP, error_message='private SQL password')
        row['physical_evidence'].update(accepted_at=STAMP, reported_state=0)
        item = _command(row)
        self.assertEqual(item.status_key, 'sent')
        self.assertIsNone(item.acknowledged_at)
        self.assertIsNone(item.physical_evidence.completed_at)
        self.assertEqual(item.physical_evidence.reported_state, 0)
        self.assertNotIn('private SQL', repr(item))
        dose = _dosing({**DOSING, 'status_key': 'command_created', 'command_uuid': KEY_UUID,
                        'error_message': 'private SQL password'})
        self.assertIsNone(dose.application_uuid)
        self.assertIsNone(dose.completed_at)
        self.assertNotIn('private SQL', repr(dose))

    def test_invalid_dto_fields_are_rejected_not_coerced_or_displayed(self):
        for parser, fixture, variants in (
            (_command, COMMAND, ({'status_key': 'completed'}, {'target_state': True},
                                  {'requested_at': 'private'}, {'command_uuid': '1'}, {'user_id': 7})),
            (_dosing, DOSING, ({'amount_ml': 0}, {'status_key': 'acknowledged'},
                               {'command_uuid': 7}, {'updated_at': None}, {'duration_ms': 1000})),
        ):
            for extra in variants:
                with self.subTest(extra=extra), self.assertRaises(APIError):
                    parser({**deepcopy(fixture), **extra})

    def test_existing_run_for_reads_and_completed_evidence_are_preserved_without_new_write_path(self):
        row = {**deepcopy(COMMAND), 'command_key': 'run_for', 'target_state': None,
               'duration_ms': 1000, 'status_key': 'acknowledged', 'acknowledged_at': STAMP}
        row['physical_evidence'].update(completed_at=STAMP, completion_basis='output_applied')
        self.assertEqual(_command(row).duration_ms, 1000)
        self.assertEqual(_command(row).physical_evidence.completion_basis, 'output_applied')
        self.assertFalse(hasattr(self.f.service, 'run_for'))

    def test_transport_client_session_and_consumer_accept_202_not_200_without_real_network(self):
        opener, stored = Mock(), {}
        post_status = 202
        def response(request, **kwargs):
            status = 200
            if request.full_url.endswith('/auth/token'):
                data = TOKEN_DATA
            elif request.full_url.endswith('/me'):
                data = self.f.identity
            elif request.method == 'POST':
                payload = json.loads(request.data)
                resource = request.full_url.rsplit('/', 1)[-1]
                data = row_for(resource, payload)
                stored[resource] = data
                status = post_status
            else:
                data = stored[request.full_url.rsplit('/', 2)[-2]]
            return Response(json.dumps({'data': data, 'meta': {'api_version': '1',
                            'request_id': KEY_UUID}}).encode(), status=status)
        opener.open.side_effect = response
        session = APIHumanSession(APIClient(CONFIG, HTTPSJSONTransport(CONFIG.base_url, opener)), lambda: 1000)
        session.sign_in('api@example.invalid', 'synthetic-password')
        consumer = APIControl(session)
        for operation, args in ((consumer.set_state, ('fan', 0)), (consumer.dose, ('flora_grow', 1.25))):
            result = operation(*args, expires_at=EXPIRES, expected_generation=0)
            self.assertEqual(result.write_status, 'confirmed')
            self.assertTrue(result.reconciled)
        posts = [call.args[0] for call in opener.open.call_args_list
                 if call.args[0].method == 'POST' and '/sites/' in call.args[0].full_url]
        self.assertEqual(len(posts), 2)
        self.assertTrue(all(request.get_header('Authorization') == 'Bearer ' + TOKEN_DATA['access_token'] for request in posts))
        self.assertTrue(all(request.get_header('Idempotency-key') for request in posts))
        post_status = 200
        wrong_status = consumer.set_state('fan', 0, expires_at=EXPIRES, expected_generation=0)
        self.assertEqual(wrong_status.write_status, 'unconfirmed')
        self.assertTrue(wrong_status.reconciled)

    def test_fields_routes_scopes_and_202_match_web_openapi(self):
        path = Path(__file__).resolve().parents[2] / 'Web/docs/api/openapi.json'
        if not path.is_file():
            self.skipTest('Cross-repo OpenAPI requires the Web checkout.')
        spec = json.loads(path.read_text(encoding='utf-8'))
        for resource, scope in (('commands', 'command'), ('dosing-requests', 'dosing')):
            route = spec['paths']['/api/v1/sites/{site_key}/' + resource]['post']
            self.assertEqual(route['x-required-scopes'], [scope + ':write'])
            self.assertIn('202', route['responses'])
            key = 'command_uuid' if resource == 'commands' else 'request_uuid'
            show = spec['paths']['/api/v1/sites/{site_key}/' + resource + '/{' + key + '}']['get']
            self.assertEqual(show['x-required-scopes'], [scope + ':read'])
        for name, row in (('Command', COMMAND), ('DosingRequest', DOSING)):
            self.assertEqual(set(row), set(spec['components']['schemas'][name]['properties']))
            self.assertNotIn('actuator_id', asdict(_command(COMMAND) if name == 'Command' else _dosing(DOSING)))


if __name__ == '__main__':
    unittest.main()
