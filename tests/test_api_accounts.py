"""Shared accounts/profile consumer: synthetic transport, no real users/DB."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import json
from pathlib import Path
from threading import Event, Thread
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError
from uuid import UUID

from services.api_accounts import APIAccounts, _FIELDS, _account
from services.api_client import APIClient, APIError, HTTPSJSONTransport
from services.api_session import APIHumanSession
from tests.test_api_catalogs import CONFIG, CatalogResponse
from tests.test_api_control import ControlFixture
from tests.test_api_monitoring import OTHER_UUID, page
from tests.test_camera_api import KEY_UUID, PRINCIPAL_UUID, TOKEN_DATA, Response


ACCOUNT = dict(user_uuid=KEY_UUID, name='Ana Del Río López', first_name='Ana',
               paternal_last_name='Del Río', maternal_last_name='López', phone=None,
               email='ana@example.test', email_verified_at=None, role_key='operator',
               status_key='active', version=1)
PASSWORD = dict(password='new-synthetic-password', password_confirmation='new-synthetic-password')
CREATE = dict(first_name='Ana', email='ana@example.test', role_key='operator', **PASSWORD)


class AccountFixture(ControlFixture):
    def __init__(self):
        super().__init__()
        self.identity['scopes'] += ['profile:write', 'user:read', 'user:write']
        self.item = deepcopy(ACCOUNT)
        self.own = {**ACCOUNT, 'user_uuid': PRINCIPAL_UUID, 'role_key': 'administrator'}
        self.listing = page([deepcopy(ACCOUNT)])
        self.read_hook = self.write_hook = None
        self.port = APIAccounts(self.session)

    def request(self, method, url, **kwargs):
        prefix = CONFIG.base_url + '/sites/university-lab/'
        path = url.removeprefix(prefix)
        if not path.startswith(('users', 'profile')):
            return super().request(method, url, **kwargs)
        if method == 'GET':
            row = self.listing if path == 'users' else self.own if path == 'profile' else self.item
            return self.read_hook(deepcopy(row)) if self.read_hook else deepcopy(row)
        if method == 'DELETE' or path.endswith('/password'):
            row = None
        elif method == 'POST':
            row = deepcopy(self.item)
        else:
            row = {**deepcopy(self.own if path == 'profile' else self.item), **kwargs['payload'], 'version': 2}
        return self.write_hook(row) if self.write_hook else row

    def read(self, **options):
        return self.port.accounts(expected_generation=self.session.generation, **options)

    def write(self, action='update', **options):
        generation = options.pop('expected_generation', self.session.generation)
        if action == 'create':
            return self.port.create(options.pop('values', CREATE), expected_generation=generation)
        if action == 'profile':
            return self.port.update_profile(PRINCIPAL_UUID, 1, options.pop('patch', {'phone': '1234'}), expected_generation=generation)
        if action == 'password':
            return self.port.change_password(PRINCIPAL_UUID, 1, {**PASSWORD, 'current_password': 'old-synthetic-password'}, expected_generation=generation)
        args = (KEY_UUID, 1)
        if action == 'update':
            args += (options.pop('patch', {'phone': '1234'}),)
        elif action == 'reset':
            args += (PASSWORD,)
        return getattr(self.port, {'reset': 'reset_password', 'delete': 'deactivate'}.get(action, action))(*args, expected_generation=generation)


class APIAccountTests(unittest.TestCase):
    def setUp(self):
        self.f = AccountFixture()

    def test_list_uses_same_session_bearer_site_and_bounded_explicit_page(self):
        self.f.listing = page([ACCOUNT], True, 'opaque+/=&?')
        result = self.f.read(limit=1, q='Ana', role_key='operator', status_key='active')
        call, = self.f.calls('GET')
        self.assertEqual(call.args[1], CONFIG.base_url + '/sites/university-lab/users')
        self.assertEqual(call.kwargs, dict(bearer=TOKEN_DATA['access_token'], page=True,
                         query=dict(limit=1, q='Ana', role_key='operator', status_key='active')))
        self.assertEqual((result.has_more, result.next_cursor), (True, 'opaque+/=&?'))
        self.assertFalse(hasattr(result, 'total'))
        self.f.listing = page([])
        self.assertEqual(self.f.read(cursor=result.next_cursor).items, ())

    def test_dto_is_frozen_resource_bound_and_has_no_credentials_or_core_id(self):
        item = self.f.read().items[0]
        self.assertEqual(item.etag, '"' + KEY_UUID + ':1"')
        self.assertEqual(item.paternal_last_name, 'Del Río')
        self.assertIsNone(item.phone)
        self.assertNotIn('Ana', repr(item))
        for secret in ('password', 'token', 'user_id', 'id'):
            self.assertFalse(hasattr(item, secret))
        with self.assertRaises(FrozenInstanceError):
            item.version = 2

    def test_legacy_full_names_and_pending_or_inactive_accounts_are_preserved(self):
        for status in ('active', 'inactive', 'requested'):
            row = {**ACCOUNT, 'first_name': None, 'paternal_last_name': None, 'maternal_last_name': None, 'status_key': status}
            self.assertEqual(_account(row).name, ACCOUNT['name'])
            self.assertIsNone(_account(row).first_name)
        self.assertEqual(_account({**ACCOUNT, 'name': ' Ana Del Río ', 'email': 'Ana@Example.test'}).name, ' Ana Del Río ')

    def test_missing_extra_or_malformed_dto_fields_fail_closed(self):
        for field in _FIELDS:
            with self.subTest(missing=field), self.assertRaises(APIError):
                _account({key: value for key, value in ACCOUNT.items() if key != field})
        for patch in ({'password': 'secret'}, {'id': 5}, {'role_key': 'admin'}, {'status_key': 'paused'},
                      {'version': True}, {'version': 0}, {'version': 4294967296}, {'first_name': ''},
                      {'phone': 'abc'}, {'email_verified_at': 'yesterday'}, {'user_uuid': '2'}):
            with self.subTest(patch=patch), self.assertRaises(APIError):
                _account({**ACCOUNT, **patch})

    def test_invalid_queries_and_versions_do_not_authenticate_or_dispatch(self):
        for query in ({'limit': True}, {'limit': 0}, {'limit': 101}, {'cursor': ''},
                      {'q': ''}, {'q': 'x' * 101}, {'role_key': []}, {'status_key': 'paused'}):
            with self.subTest(query=query), self.assertRaises(APIError):
                self.f.read(**query)
        for version in (True, 0, '1', 4294967296):
            with self.assertRaises(APIError):
                self.f.port.deactivate(KEY_UUID, version, expected_generation=0)
        self.f.transport.request.assert_not_called()

    def test_bad_pages_duplicates_overflow_repeated_cursor_or_self_are_not_empty_success(self):
        for value in (None, {}, page([], True, 'next'), page([ACCOUNT, ACCOUNT]),
                      page([ACCOUNT, {**ACCOUNT, 'user_uuid': OTHER_UUID}]), page([ACCOUNT], True, 'same'),
                      page([{**ACCOUNT, 'user_uuid': PRINCIPAL_UUID}])):
            self.f.listing = value
            with self.subTest(page=value), self.assertRaises(APIError):
                self.f.read(limit=1, cursor='same')

    def test_show_checks_target_uuid_and_profile_is_bearer_owned_for_both_roles(self):
        self.assertEqual(self.f.port.account(KEY_UUID, expected_generation=0).user_uuid, KEY_UUID)
        self.f.item['user_uuid'] = OTHER_UUID
        with self.assertRaises(APIError):
            self.f.port.account(KEY_UUID, expected_generation=0)
        for role in ('operator', 'administrator'):
            self.f.identity['role_key'] = self.f.own['role_key'] = role
            self.assertEqual(self.f.port.profile(expected_generation=0).user_uuid, PRINCIPAL_UUID)
        self.f.own['user_uuid'] = OTHER_UUID
        with self.assertRaises(APIError):
            self.f.port.profile(expected_generation=0)

    def test_operator_cannot_manage_accounts_even_with_broad_write_scope(self):
        self.f.identity['role_key'] = 'operator'
        with self.assertRaises(APIError):
            self.f.read()
        for action in ('create', 'update', 'reset', 'delete'):
            result = self.f.write(action)
            self.assertEqual((result.write_status, result.error_code), ('not_sent', 'forbidden'))
        self.assertFalse(self.f.calls('POST') or self.f.calls('PATCH') or self.f.calls('PUT') or self.f.calls('DELETE'))

    def test_scope_loss_prevents_read_or_write_before_resource_dispatch(self):
        self.f.identity['scopes'].remove('user:read')
        with self.assertRaises(APIError):
            self.f.read()
        self.f.identity['scopes'].remove('user:write')
        self.assertEqual(self.f.write().write_status, 'not_sent')
        self.assertFalse(self.f.calls('GET') or self.f.calls('PATCH'))

    def test_create_sends_one_uuid_receipt_key_not_a_client_user_identity(self):
        result = self.f.write('create')
        self.assertEqual((result.write_status, result.user_uuid), ('confirmed', KEY_UUID))
        self.assertEqual(UUID(result.idempotency_key).version, 4)
        call, = self.f.calls('POST')
        self.assertEqual(call.kwargs['headers'], {'Idempotency-Key': result.idempotency_key})
        self.assertNotIn('user_uuid', call.kwargs['payload'])
        self.assertEqual(call.kwargs['expected'], 201)
        self.assertNotIn(PASSWORD['password'], repr(result))
        self.assertNotIn(PASSWORD['password'], repr(vars(self.f.port)))

    def test_completed_create_conflict_is_not_replayed_or_reinterpreted_as_success(self):
        self.f.write_hook = Mock(side_effect=APIError('conflict'))
        result = self.f.write('create')
        self.assertEqual((result.write_status, result.error_code), ('rejected', 'conflict'))
        self.assertIsNone(result.user_uuid)
        self.assertIsNone(result.registered)
        self.assertEqual(len(self.f.calls('POST')), 1)
        self.assertFalse(self.f.calls('GET'))

    def test_admin_edits_use_resource_etag_and_support_noop_without_role_edit(self):
        result = self.f.write(patch={'status_key': 'inactive', 'phone': None})
        self.assertEqual((result.write_status, result.registered.status_key), ('confirmed', 'inactive'))
        call, = self.f.calls('PATCH')
        self.assertEqual(call.kwargs['headers'], {'If-Match': '"' + KEY_UUID + ':1"'})
        self.f.write_hook = lambda row: {**row, 'version': 1}
        self.assertEqual(self.f.write().write_status, 'confirmed')

    def test_delete_and_reset_expect_empty_204_and_do_not_end_admin_session(self):
        for action in ('delete', 'reset'):
            self.f = AccountFixture()
            result = self.f.write(action)
            self.assertEqual(result.write_status, 'confirmed')
            self.assertIsNone(result.registered)
            self.assertFalse(result.reauthentication_required)
            self.assertIsNotNone(self.f.session.principal)
            self.assertFalse(self.f.calls('GET'))
            method = 'DELETE' if action == 'delete' else 'PUT'
            call, = self.f.calls(method)
            self.assertEqual(call.kwargs['expected'], 204)
            self.assertEqual(call.kwargs['headers'], {'If-Match': '"' + KEY_UUID + ':1"'})

    def test_self_admin_reset_and_other_uuid_own_edit_cannot_bypass_current_password(self):
        result = self.f.port.reset_password(PRINCIPAL_UUID, 1, PASSWORD, expected_generation=0)
        self.assertEqual((result.write_status, result.error_code), ('not_sent', 'forbidden'))
        result = self.f.port.update_profile(KEY_UUID, 1, {'phone': '1234'}, expected_generation=0)
        self.assertEqual(result.write_status, 'not_sent')
        self.assertFalse(self.f.calls('PUT') or self.f.calls('PATCH'))

    def test_own_profile_fixed_scope_does_not_open_other_admin_writes_to_operator(self):
        self.f.identity['role_key'] = self.f.own['role_key'] = 'operator'
        result = self.f.write('profile')
        self.assertEqual(result.write_status, 'confirmed')
        call, = self.f.calls('PATCH')
        self.assertTrue(call.args[1].endswith('/profile'))
        self.assertEqual(call.kwargs['headers'], {'If-Match': '"' + PRINCIPAL_UUID + ':1"'})
        callback = Mock()
        for scope in ('user:write', 'command:write', 'automation:write', 'profile:write'):
            with self.assertRaises(APIError):
                self.f.session.write(callback, scope=scope)
        callback.assert_not_called()

    def test_missing_own_scope_does_not_dispatch(self):
        self.f.identity['scopes'].remove('profile:write')
        self.assertEqual(self.f.write('profile').write_status, 'not_sent')
        self.assertEqual(self.f.write('password').write_status, 'not_sent')
        self.assertFalse(self.f.calls('PATCH') or self.f.calls('PUT'))

    def test_own_password_requires_current_and_new_confirmation_then_local_relogin(self):
        result = self.f.write('password')
        self.assertEqual(result.write_status, 'confirmed')
        self.assertTrue(result.reauthentication_required)
        self.assertIsNone(self.f.session.principal)
        call, = self.f.calls('PUT')
        self.assertEqual(call.kwargs['payload']['current_password'], 'old-synthetic-password')
        self.assertTrue(call.args[1].endswith('/profile/password'))
        self.assertEqual(self.f.session.generation, 1)
        self.assertEqual(sum(call.args[1].endswith('/auth/logout') for call in self.f.transport.request.call_args_list), 1)

    def test_password_secret_validation_does_not_store_hash_or_echo_inputs(self):
        for values in ({}, {**PASSWORD, 'current_password': 'wrong-extra-field'},
                       {**PASSWORD, 'password_confirmation': 'mismatch'},
                       dict(password='á' * 37, password_confirmation='á' * 37),
                       dict(password='synthetic\0password', password_confirmation='synthetic\0password')):
            with self.subTest(values=values), self.assertRaises(APIError) as caught:
                self.f.port.reset_password(KEY_UUID, 1, values, expected_generation=0)
            self.assertNotIn(PASSWORD['password'], str(caught.exception))
        with self.assertRaises(APIError):
            self.f.port.change_password(PRINCIPAL_UUID, 1, PASSWORD, expected_generation=0)
        self.f.transport.request.assert_not_called()

    def test_privilege_fields_empty_and_mixed_names_rejected_without_io(self):
        for patch in ({}, {'role_key': 'administrator'}, {'password': 'secret'}, {'user_uuid': KEY_UUID},
                      {'first_name': None}, {'name': 'Mixed', 'first_name': 'Ana'}, {'phone': 'letters'}, {'status_key': 'requested'}):
            with self.subTest(patch=patch), self.assertRaises(APIError):
                self.f.write(patch=patch)
        self.f.transport.request.assert_not_called()

    def test_412_auth_and_lifecycle_rejection_are_not_retried(self):
        for code in ('version_conflict', 'unauthorized', 'forbidden', 'conflict'):
            self.f = AccountFixture()
            self.f.write_hook = Mock(side_effect=APIError(code))
            result = self.f.write()
            self.assertEqual((result.write_status, result.error_code), ('rejected', code))
            self.assertEqual(len(self.f.calls('PATCH')), 1)
            self.assertFalse(self.f.calls('GET'))

    def test_explicit_422_rejection_keeps_own_session_and_does_not_claim_uncertainty(self):
        self.f.write_hook = Mock(side_effect=APIError('invalid_response', http_status=422))
        result = self.f.write('password')
        self.assertEqual((result.write_status, result.error_code), ('rejected', 'invalid_response'))
        self.assertFalse(result.reauthentication_required)
        self.assertIsNotNone(self.f.session.principal)
        self.assertEqual(len(self.f.calls('PUT')), 1)

    def test_http_validation_status_is_preserved_without_leaking_response_text(self):
        opener = Mock()
        opener.open.side_effect = HTTPError(CONFIG.base_url, 422, 'synthetic secret', {}, None)
        with self.assertRaises(APIError) as caught:
            HTTPSJSONTransport(CONFIG.base_url, opener).request('PUT', CONFIG.base_url, expected=204)
        self.assertEqual((caught.exception.code, caught.exception.http_status), ('invalid_response', 422))
        self.assertNotIn('secret', str(caught.exception))
        self.assertNotIn('example.invalid', str(caught.exception))

    def test_lost_or_malformed_write_response_never_confirms_or_replays(self):
        for action in ('create', 'update', 'reset', 'delete', 'profile', 'password'):
            self.f = AccountFixture()
            self.f.write_hook = Mock(side_effect=APIError('unavailable'))
            result = self.f.write(action)
            self.assertEqual(result.write_status, 'unconfirmed')
            self.assertIsNone(result.registered)
            self.assertFalse(self.f.calls('GET'))
            self.assertEqual(sum(len(self.f.calls(method)) for method in ('POST', 'PATCH', 'PUT', 'DELETE')), 1)
            if action == 'password':
                self.assertIsNone(self.f.session.principal)
                self.assertTrue(result.reauthentication_required)

    def test_wrong_identity_invalid_create_version_and_nonempty_204_are_uncertain(self):
        for action, row in (('update', {**ACCOUNT, 'user_uuid': OTHER_UUID}),
                            ('create', {**ACCOUNT, 'version': 2}),
                            ('create', {**ACCOUNT, 'role_key': 'administrator'}),
                            ('reset', {}), ('delete', {}), ('profile', ACCOUNT)):
            self.f = AccountFixture()
            self.f.write_hook = lambda original: row
            self.assertEqual(self.f.write(action).write_status, 'unconfirmed')

    def test_logout_after_confirmed_response_discards_old_data_without_false_rollback(self):
        for action in ('update', 'create', 'profile', 'reset', 'delete'):
            self.f = AccountFixture()
            self.f.write_hook = lambda row: (self.f.session.invalidate(), row)[1]
            result = self.f.write(action)
            self.assertEqual((result.write_status, result.error_code), ('confirmed', 'cancelled'))
            self.assertIsNone(result.registered)
            if action == 'create':
                self.assertIsNone(result.user_uuid)

    def test_stale_generation_changed_client_or_changed_site_never_dispatch(self):
        for change in ('generation', 'client', 'site'):
            self.f = AccountFixture()
            if change == 'generation':
                self.f.session.invalidate()
            elif change == 'client':
                self.f.session.api = APIClient(CONFIG, Mock())
            else:
                self.f.client.config = replace(CONFIG, site_key='other-site')
            result = self.f.write(expected_generation=0)
            self.assertEqual((result.write_status, result.error_code), ('not_sent', 'cancelled'))
            with self.assertRaises(APIError):
                self.f.port.profile(expected_generation=0)
            self.f.transport.request.assert_not_called()

    def test_logout_during_auth_prevents_resource_dispatch(self):
        self.f.auth_hook = self.f.session.invalidate
        self.assertEqual(self.f.write().write_status, 'not_sent')
        self.assertFalse(self.f.calls('PATCH'))

    def test_read_after_logout_does_not_deliver_old_data(self):
        self.f.read_hook = lambda row: (self.f.session.invalidate(), row)[1]
        with self.assertRaises(APIError) as caught:
            self.f.read()
        self.assertEqual(caught.exception.code, 'cancelled')

    def test_password_completion_cannot_invalidate_a_new_generation(self):
        def after(row):
            self.f.session.invalidate()
            return row
        self.f.write_hook = after
        original = self.f.session.invalidate
        def conditional(expected_generation=None):
            # A new local generation is already detached; old completion must
            # not advance it again or clean up another pair.
            before = self.f.session.generation
            ticket = original(expected_generation=expected_generation)
            self.assertEqual(self.f.session.generation, before)
            return ticket
        # Swap only after the simulated logout inside transport.
        self.f.write_hook = lambda row: (after(row), setattr(self.f.session, 'invalidate', conditional), row)[2]
        self.assertEqual(self.f.write('password').write_status, 'confirmed')
        self.assertEqual(self.f.session.generation, 1)

    def test_conditional_logout_does_not_detach_a_newly_authenticated_account(self):
        self.assertIsNone(self.f.session.invalidate(expected_generation=False))
        self.assertEqual(self.f.session.generation, 0)
        self.f.session.invalidate()
        self.f.identity['principal_uuid'] = OTHER_UUID
        self.f.session.sign_in('new-synthetic@example.test', 'synthetic-password')
        self.assertIsNone(self.f.session.invalidate(expected_generation=0))
        self.assertEqual(self.f.session.principal.principal_uuid, OTHER_UUID)
        self.assertEqual(self.f.session.generation, 1)

    def test_two_workers_do_not_overlap_authorization_or_resource_reads(self):
        entered, release, second = Event(), Event(), Event()
        def slow(row):
            entered.set()
            if not release.wait(3):
                raise AssertionError('Release missing')
            return row
        self.f.read_hook = slow
        results = []
        def first_read():
            results.append(self.f.read())
        def next_read():
            second.set()
            results.append(self.f.read())
        first, following = Thread(target=first_read), Thread(target=next_read)
        first.start()
        try:
            self.assertTrue(entered.wait(2))
            following.start()
            self.assertTrue(second.wait(2))
            self.assertEqual(len(self.f.calls('GET')), 1)
        finally:
            release.set()
            first.join(3)
            if following.ident is not None:
                following.join(3)
        self.assertFalse(first.is_alive() or following.is_alive())
        self.assertEqual(len(results), 2)

    def test_actual_https_client_preserves_query_encoding_etag_and_same_bearer(self):
        opener = Mock()
        identity = {**self.f.identity}
        responses = [Response(), CatalogResponse(identity), CatalogResponse(identity),
                     CatalogResponse([ACCOUNT], meta=page([ACCOUNT])['meta']), CatalogResponse(identity),
                     CatalogResponse({**ACCOUNT, 'version': 2, 'phone': '1234'})]
        opener.open.side_effect = responses
        client = APIClient(CONFIG, HTTPSJSONTransport(CONFIG.base_url, opener))
        session = APIHumanSession(client, lambda: 1000)
        session.sign_in('synthetic@example.test', 'synthetic-password')
        port = APIAccounts(session)
        self.assertEqual(port.accounts(q='Ana + Río', expected_generation=0).items[0].user_uuid, KEY_UUID)
        self.assertEqual(port.update(KEY_UUID, 1, {'phone': '1234'}, expected_generation=0).write_status, 'confirmed')
        request = opener.open.call_args.args[0]
        self.assertEqual(request.get_header('If-match'), '"' + KEY_UUID + ':1"')
        self.assertEqual(request.get_header('Authorization'), 'Bearer ' + TOKEN_DATA['access_token'])
        self.assertEqual(json.loads(request.data), {'phone': '1234'})
        self.assertIn('q=Ana+%2B+R%C3%ADo', opener.open.call_args_list[3].args[0].full_url)

    def test_operations_match_existing_web_openapi_without_changing_mobile_manifest(self):
        path = Path(__file__).resolve().parents[2] / 'Web/docs/api/openapi.json'
        if not path.exists():
            self.skipTest('Standalone Desktop checkout has no Web contract')
        document = json.loads(path.read_text(encoding='utf-8'))
        prefix = '/api/v1/sites/{site_key}/'
        for route, methods, scope in (('users', ('get', 'post'), 'user'),
                                      ('users/{user_uuid}', ('get', 'patch', 'delete'), 'user'),
                                      ('users/{user_uuid}/password', ('put',), 'user'),
                                      ('profile', ('get', 'patch'), 'profile'), ('profile/password', ('put',), 'profile')):
            for method in methods:
                operation = document['paths'][prefix + route][method]
                self.assertEqual(operation['x-required-scopes'], [scope + (':read' if method == 'get' else ':write')])
        self.assertEqual(set(document['components']['schemas']['ManagedAccount']['properties']), set(_FIELDS))


if __name__ == '__main__':
    unittest.main()
