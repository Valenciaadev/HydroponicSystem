"""Shared human alert API; synthetic transport only, no DB or equipment."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
import json
from pathlib import Path
from threading import Event, Thread
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit
from uuid import UUID

from services.api_alerts import APIAlerts, _FIELDS, _alert
from services.api_client import APIClient, APIError, HTTPSJSONTransport
from services.api_session import APIHumanSession
from tests.test_api_catalogs import CONFIG, CatalogResponse
from tests.test_api_control import ControlFixture
from tests.test_api_monitoring import OTHER_UUID, STAMP, page
from tests.test_camera_api import KEY_UUID, TOKEN_DATA, Response


ALERT = {'alert_uuid': KEY_UUID, 'alert_key': 'telemetry_stale', 'severity': 'warning',
         'subject_type': 'sensor', 'subject_key': 'ph', 'status_key': 'open',
         'summary': 'Lectura antigua', 'detail': 'Comprueba la conexión del sensor.',
         'occurrence_count': 2, 'occurred_at': STAMP, 'first_occurred_at': STAMP,
         'last_occurred_at': STAMP, 'acknowledged_at': None, 'resolved_at': None,
         'correlation_uuid': None}


class AlertFixture(ControlFixture):
    def __init__(self):
        super().__init__()
        self.identity.update(role_key='operator', scopes=['profile:read', 'alert:read', 'alert:acknowledge'])
        self.listing = page([deepcopy(ALERT)])
        self.review = {**deepcopy(ALERT), 'status_key': 'acknowledged', 'acknowledged_at': STAMP}
        self.read_hook = self.write_hook = None
        self.port = APIAlerts(self.session)

    def request(self, method, url, **kwargs):
        prefix = CONFIG.base_url + '/sites/university-lab/alerts'
        if not url.startswith(prefix):
            return super().request(method, url, **kwargs)
        if method == 'GET' and url == prefix:
            result = deepcopy(self.listing)
            return self.read_hook(result) if self.read_hook else result
        if method == 'POST' and url == prefix + '/' + KEY_UUID + '/acknowledgements':
            result = deepcopy(self.review)
            return self.write_hook(result) if self.write_hook else result
        raise AssertionError('Unexpected alert route or method')

    def read(self, **options):
        return self.port.alerts(expected_generation=self.session.generation, **options)

    def acknowledge(self):
        return self.port.acknowledge(KEY_UUID, expected_generation=self.session.generation)


class APIAlertTests(unittest.TestCase):
    def setUp(self):
        self.f = AlertFixture()

    def test_operator_reads_existing_api_and_same_bearer_without_second_login(self):
        item = self.f.read().items[0]
        self.assertEqual(item.alert_uuid, KEY_UUID)
        call, = self.f.calls('GET')
        self.assertEqual(call.args[1], CONFIG.base_url + '/sites/university-lab/alerts')
        self.assertEqual(call.kwargs, {'bearer': TOKEN_DATA['access_token'], 'query': {'limit': 25}, 'page': True})
        self.assertFalse(hasattr(item, 'alert_id'))
        self.assertFalse(any('/auth/token' in call.args[1] or '/sync/' in call.args[1]
                             for call in self.f.transport.request.call_args_list))

    def test_frozen_projection_preserves_all_statuses_nulls_and_logical_subjects(self):
        for status in ('open', 'acknowledged', 'resolved'):
            self.f.listing = page([{**ALERT, 'status_key': status}])
            item = self.f.read().items[0]
            self.assertEqual(item.status_key, status)
            self.assertIsNone(item.acknowledged_at)
            self.assertIsNone(item.resolved_at)
            self.assertEqual(item.subject_key, 'ph')
            self.assertEqual(item.occurrence_count, 2)
            with self.assertRaises(FrozenInstanceError):
                item.status_key = 'resolved'

    def test_one_explicit_page_and_implemented_server_filters_no_total_or_follow(self):
        self.f.listing = page([ALERT], True, 'opaque+/=&?')
        result = self.f.read(limit=1, status_key='open', severity='warning')
        self.assertEqual((result.has_more, result.next_cursor), (True, 'opaque+/=&?'))
        self.assertFalse(hasattr(result, 'total'))
        self.assertEqual(len(self.f.calls('GET')), 1)
        self.f.listing = page([])
        self.assertEqual(self.f.read(limit=1, cursor=result.next_cursor).items, ())
        self.assertEqual(self.f.calls('GET')[-1].kwargs['query'], {'limit': 1, 'cursor': 'opaque+/=&?'})

    def test_invalid_queries_fail_before_auth_or_network(self):
        for options in ({'limit': True}, {'limit': 0}, {'limit': 101}, {'cursor': ''},
                        {'cursor': 1}, {'status_key': 'active'}, {'severity': 'urgent'},
                        {'severity': []}, {'status_key': True}):
            with self.subTest(options=options), self.assertRaises(APIError):
                self.f.read(**options)
        self.f.transport.request.assert_not_called()

    def test_contract_content_preserves_unicode_and_line_breaks_without_html_interpretation(self):
        content = 'Sensor pH\nComprueba la conexión. <b>No es HTML interpretado</b>'
        self.f.listing = page([{**ALERT, 'detail': content, 'summary': 'Aviso: medición 🌱'}])
        item = self.f.read().items[0]
        self.assertEqual(item.detail, content)
        self.assertEqual(item.summary, 'Aviso: medición 🌱')

    def test_malformed_pages_duplicates_and_repeated_cursor_fail_not_empty_success(self):
        for invalid in (None, {}, [], page([], True, 'next'), page([ALERT, ALERT]),
                        page([ALERT, {**ALERT, 'alert_uuid': OTHER_UUID}]), page([ALERT], True, 'same')):
            self.f.listing = invalid
            with self.subTest(page=invalid), self.assertRaises(APIError):
                self.f.read(limit=1, cursor='same')

    def test_contract_fields_are_required_and_core_or_extra_fields_rejected(self):
        for field in _FIELDS:
            row = {key: value for key, value in ALERT.items() if key != field}
            with self.subTest(missing=field), self.assertRaises(APIError):
                _alert(row)
        for extra in ('alert_id', 'acknowledged_by_user_id', 'actor_key', 'bearer'):
            with self.subTest(extra=extra), self.assertRaises(APIError):
                _alert({**ALERT, extra: 1})

    def test_invalid_values_and_unbounded_text_never_reach_projection(self):
        patches = ({'alert_uuid': 'bad'}, {'alert_key': '../escape'}, {'severity': 'urgent'},
                   {'subject_type': 'user'}, {'subject_key': ''}, {'subject_key': 'x' * 101},
                   {'status_key': 'pending'}, {'summary': ''}, {'summary': 'x' * 161},
                   {'detail': 'x' * 501}, {'occurrence_count': True}, {'occurrence_count': 0},
                   {'occurrence_count': 1.5}, {'occurred_at': 'yesterday'},
                   {'last_occurred_at': None}, {'first_occurred_at': False},
                   {'acknowledged_at': '2026-10-21'}, {'resolved_at': 1}, {'correlation_uuid': 'bad'})
        for patch in patches:
            with self.subTest(patch=patch), self.assertRaises(APIError):
                _alert({**ALERT, **patch})

    def test_read_scope_is_revalidated_and_failure_is_not_a_successful_empty_list(self):
        self.f.identity['scopes'].remove('alert:read')
        with self.assertRaises(APIError) as caught:
            self.f.read()
        self.assertEqual(caught.exception.code, 'forbidden')
        self.assertFalse(self.f.calls('GET'))

    def test_operator_and_administrator_ack_once_with_portable_server_actor(self):
        for role in ('operator', 'administrator'):
            self.f = AlertFixture()
            self.f.identity['role_key'] = role
            result = self.f.acknowledge()
            self.assertEqual(result.write_status, 'confirmed')
            self.assertIsNone(result.error_code)
            self.assertEqual(result.registered.status_key, 'acknowledged')
            self.assertIsNone(result.registered.resolved_at)
            self.assertEqual(UUID(result.idempotency_key).version, 4)
            self.assertNotEqual(result.idempotency_key, KEY_UUID)
            call, = self.f.calls('POST')
            self.assertEqual(call.kwargs, {'payload': {}, 'bearer': TOKEN_DATA['access_token'],
                                          'expected': 201, 'headers': {'Idempotency-Key': result.idempotency_key}})
            self.assertFalse(self.f.calls('GET'))  # No invented GET-by-UUID.
            self.assertFalse(hasattr(result, 'current'))
            self.assertFalse(hasattr(result.registered, 'reported_state'))
            with self.assertRaises(FrozenInstanceError):
                result.write_status = 'resolved'

    def test_specific_review_permission_does_not_open_admin_write_or_read_backdoors(self):
        self.f.identity['scopes'] += ['command:write', 'automation:write']
        operation = Mock()
        for scope in ('alert:acknowledge', 'command:write', 'automation:write'):
            with self.subTest(scope=scope), self.assertRaises(APIError):
                self.f.session.write(operation, scope=scope)
        with self.assertRaises(APIError):
            self.f.session.read(operation, scope='alert:acknowledge')
        operation.assert_not_called()
        self.assertEqual(self.f.acknowledge().write_status, 'confirmed')

    def test_missing_ack_scope_denies_before_dispatch_even_if_can_read(self):
        self.f.identity['scopes'].remove('alert:acknowledge')
        result = self.f.acknowledge()
        self.assertEqual((result.write_status, result.error_code), ('not_sent', 'forbidden'))
        self.assertIsNone(result.registered)
        self.assertFalse(self.f.calls('POST'))

    def test_ack_does_not_require_read_scope_or_silently_list_after_post(self):
        self.f.identity['scopes'].remove('alert:read')
        self.assertEqual(self.f.acknowledge().write_status, 'confirmed')
        self.assertFalse(self.f.calls('GET'))

    def test_invalid_uuid_does_not_authenticate_or_dispatch(self):
        for key in (None, 1, '../escape', ''):
            with self.subTest(key=key), self.assertRaises(APIError):
                self.f.port.acknowledge(key, expected_generation=self.f.session.generation)
        self.f.transport.request.assert_not_called()

    def test_lifecycle_conflict_and_auth_rejections_do_not_retry_or_claim_confirmation(self):
        for code in ('conflict', 'forbidden', 'unauthorized'):
            self.f = AlertFixture()
            self.f.write_hook = Mock(side_effect=APIError(code))
            result = self.f.acknowledge()
            self.assertEqual((result.write_status, result.error_code), ('rejected', code))
            self.assertIsNone(result.registered)
            self.assertEqual(len(self.f.calls('POST')), 1)
            self.assertFalse(self.f.calls('GET'))

    def test_lost_response_stays_uncertain_even_if_later_list_is_acknowledged(self):
        self.f.write_hook = Mock(side_effect=APIError('unavailable'))
        result = self.f.acknowledge()
        self.f.listing = page([self.f.review])
        self.assertEqual(self.f.read().items[0].status_key, 'acknowledged')
        self.assertEqual((result.write_status, result.error_code), ('unconfirmed', 'unavailable'))
        self.assertIsNone(result.registered)
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_invalid_ack_response_or_wrong_uuid_is_uncertain_not_success(self):
        for row in (None, {}, {**ALERT}, {**ALERT, 'alert_uuid': OTHER_UUID},
                    {**ALERT, 'status_key': 'acknowledged'},
                    {**ALERT, 'status_key': 'open', 'acknowledged_at': STAMP}):
            self.f = AlertFixture()
            self.f.review = row
            result = self.f.acknowledge()
            self.assertEqual((result.write_status, result.error_code), ('unconfirmed', 'invalid_response'))
            self.assertIsNone(result.registered)
            self.assertEqual(len(self.f.calls('POST')), 1)

    def test_replay_projection_can_already_be_resolved_without_claiming_ack_resolves(self):
        self.f.review.update(status_key='resolved', resolved_at=STAMP)
        result = self.f.acknowledge()
        self.assertEqual(result.write_status, 'confirmed')
        self.assertEqual(result.registered.status_key, 'resolved')
        self.assertFalse(hasattr(result, 'resolved_by_review'))

    def test_late_logout_after_valid_write_discards_payload_but_does_not_claim_rollback(self):
        self.f.write_hook = lambda row: (self.f.session.invalidate(), row)[1]
        result = self.f.acknowledge()
        self.assertEqual((result.write_status, result.error_code), ('confirmed', 'cancelled'))
        self.assertIsNone(result.registered)
        self.assertIsNone(self.f.session.principal)
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_logout_in_auth_denies_dispatch(self):
        self.f.auth_hook = self.f.session.invalidate
        result = self.f.acknowledge()
        self.assertEqual((result.write_status, result.error_code), ('not_sent', 'cancelled'))
        self.assertFalse(self.f.calls('POST'))

    def test_stale_generation_and_config_fail_before_network(self):
        generation = self.f.session.generation
        self.f.session.invalidate()
        result = self.f.port.acknowledge(KEY_UUID, expected_generation=generation)
        self.assertEqual((result.write_status, result.error_code), ('not_sent', 'cancelled'))
        for generation in (generation, True):
            with self.assertRaises(APIError):
                self.f.port.alerts(expected_generation=generation)
        self.f.transport.request.assert_not_called()
        self.f = AlertFixture()
        self.f.client.config = replace(CONFIG, site_key='other-site')
        self.assertEqual(self.f.acknowledge().write_status, 'not_sent')
        self.f.transport.request.assert_not_called()

    def test_inflight_read_and_ambiguous_write_cannot_deliver_old_account_data(self):
        self.f.read_hook = lambda row: (self.f.session.invalidate(), row)[1]
        with self.assertRaises(APIError) as caught:
            self.f.read()
        self.assertEqual(caught.exception.code, 'cancelled')
        self.f = AlertFixture()
        def lost(row):
            self.f.session.invalidate()
            raise APIError('unavailable')
        self.f.write_hook = lost
        result = self.f.acknowledge()
        self.assertEqual(result.write_status, 'unconfirmed')
        self.assertIsNone(result.registered)

    def test_shared_session_serializes_review_and_drops_a_queued_cancelled_read(self):
        entered, release = Event(), Event()
        result, errors = [], []
        def held(row):
            entered.set()
            if not release.wait(3):
                raise AssertionError('test release missing')
            return row
        self.f.write_hook = held
        generation = self.f.session.generation
        def read():
            try:
                self.f.port.alerts(expected_generation=generation)
            except APIError as error:
                errors.append(error.code)
        writer = Thread(target=lambda: result.append(self.f.acknowledge()))
        reader = Thread(target=read)
        writer.start()
        try:
            self.assertTrue(entered.wait(2))
            reader.start()
            self.f.session.invalidate()
        finally:
            release.set()
            writer.join(4)
            if reader.ident is not None:
                reader.join(4)
        self.assertFalse(writer.is_alive())
        self.assertFalse(reader.is_alive())
        self.assertEqual(errors, ['cancelled'])
        self.assertEqual(result[0].write_status, 'confirmed')
        self.assertIsNone(result[0].registered)
        self.assertFalse(self.f.calls('GET'))

    def test_refresh_reuses_rotated_bearer_and_does_not_sign_in_again(self):
        self.f.now = self.f.session._pair.access_expires_at - 10
        self.assertEqual(self.f.acknowledge().write_status, 'confirmed')
        call, = self.f.calls('POST')
        self.assertTrue(call.kwargs['bearer'].startswith('rotated-'))
        self.assertEqual(sum(call.args[1].endswith('/auth/refresh')
                             for call in self.f.transport.request.call_args_list), 1)
        self.assertFalse(any(call.args[1].endswith('/auth/token')
                             for call in self.f.transport.request.call_args_list))

    def test_real_transport_encodes_cursor_and_sends_exact_one_json_ack_request(self):
        opener = Mock()
        def response(row, status=200):
            return Response(json.dumps({'data': row, 'meta': {
                'api_version': '1', 'request_id': KEY_UUID}}).encode(), status=status)
        listing = page([ALERT], True, 'opaque+/=&?')
        opener.open.side_effect = [response(TOKEN_DATA), response(self.f.identity),
                                  response(self.f.identity), CatalogResponse(listing['data'], meta=listing['meta']),
                                  response(self.f.identity), response(self.f.review, status=201)]
        client = APIClient(CONFIG, HTTPSJSONTransport(CONFIG.base_url, opener))
        session = APIHumanSession(client, lambda: 1000)
        session.sign_in('api@example.invalid', 'synthetic-password')
        port = APIAlerts(session)
        self.assertTrue(port.alerts(limit=1, cursor='first+/=&?', status_key='open',
                                    severity='warning', expected_generation=session.generation).has_more)
        result = port.acknowledge(KEY_UUID, expected_generation=session.generation)
        self.assertEqual(result.write_status, 'confirmed')
        requests = [call.args[0] for call in opener.open.call_args_list]
        query = parse_qs(urlsplit(requests[3].full_url).query)
        self.assertEqual(query, {'limit': ['1'], 'cursor': ['first+/=&?'],
                                  'status_key': ['open'], 'severity': ['warning']})
        self.assertEqual(requests[-1].method, 'POST')
        self.assertEqual(json.loads(requests[-1].data), {})
        self.assertEqual(requests[-1].get_header('Idempotency-key'), result.idempotency_key)

    def test_openapi_existing_human_contract_no_core_ids_or_new_route(self):
        source = Path(__file__).resolve().parents[2] / 'Web/docs/api/openapi.json'
        if not source.exists():
            self.skipTest('Web sibling OpenAPI not included in standalone Desktop checkout')
        spec = json.loads(source.read_text(encoding='utf-8'))
        prefix = '/api/v1/sites/{site_key}/alerts'
        self.assertEqual(set(spec['paths'][prefix]), {'get'})
        self.assertNotIn(prefix + '/{alert_uuid}', spec['paths'])
        self.assertEqual(spec['paths'][prefix]['get']['x-required-scopes'], ['alert:read'])
        review = spec['paths'][prefix + '/{alert_uuid}/acknowledgements']['post']
        self.assertEqual(review['x-required-scopes'], ['alert:acknowledge'])
        self.assertIn('201', review['responses'])
        self.assertEqual(set(spec['components']['schemas']['Alert']['required']), set(_FIELDS))
