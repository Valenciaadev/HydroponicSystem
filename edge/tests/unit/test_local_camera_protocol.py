import json
import unittest

from hydrobox_edge.domain.local_camera_protocol import (
    MAX_BYTES, SCOPE, InvalidCameraDocument, decode_auth_request, decode_auth_response,
    encode_auth_request, encode_auth_response,
)
from hydrobox_edge.domain.local_read_protocol import InvalidLocalRequest, decode_request


TICKET = 'lcam-ticket-1.' + 'a' * 64
LEASE = 'lcam-lease-1.' + 'b' * 64
SITE, DEVICE = 'university-lab', 'edge_main'


def wire(value):
    return (json.dumps(value) + '\n').encode()


class CameraAuthProtocolTests(unittest.TestCase):
    def consume(self, **changes):
        return {'v': 1, 'id': 'request-1', 'op': 'consume', 'ticket': TICKET,
                'viewer_uid': 1000, 'site_key': SITE, 'device_key': DEVICE, **changes}

    def response(self, **data):
        return {'v': 1, 'id': 'request-1', 'ok': True,
                'data': {'lease': LEASE, 'scope': SCOPE, 'site_key': SITE,
                         'device_key': DEVICE, 'valid_for_ms': 1000, **data}}

    def decode_response(self, document, **options):
        return decode_auth_response(wire(document), correlation='request-1', operation='consume',
                                    site_key=options.get('site_key', SITE), device_key=DEVICE)

    def test_consume_renew_and_release_are_exact_closed_shapes(self):
        for request in (self.consume(), {'v': 1, 'id': 'request-1', 'op': 'renew', 'lease': LEASE},
                        {'v': 1, 'id': 'request-1', 'op': 'release', 'lease': LEASE}):
            self.assertEqual(decode_auth_request(encode_auth_request(request)), request)
            with self.assertRaises(InvalidCameraDocument):
                decode_auth_request(wire({**request, 'password': 'must-not-leak'}))

    def test_human_tokens_passwords_commands_media_and_admin_are_rejected(self):
        for request in (self.consume(ticket='a' * 64), self.consume(ticket=LEASE),
                        self.consume(op='login'), self.consume(op='snapshot'),
                        self.consume(op='provision'), self.consume(op='set_state'),
                        self.consume(op='frame'), self.consume(lease=LEASE)):
            with self.subTest(request=request), self.assertRaises(InvalidCameraDocument) as error:
                decode_auth_request(wire(request))
            self.assertNotIn(TICKET, str(error.exception))
        for token in (TICKET, 'a' * 64, None, True):
            with self.assertRaises(InvalidCameraDocument):
                decode_auth_request(wire({'v': 1, 'id': 'x', 'op': 'renew', 'lease': token}))

    def test_uid_type_range_and_scope_are_explicit(self):
        for changes in ({'viewer_uid': True}, {'viewer_uid': -1}, {'viewer_uid': 2**32},
                        {'viewer_uid': '1000'}, {'site_key': '../other'}, {'device_key': 'bad\n'},
                        {'site_key': []}, {'device_key': 'X'}, {'v': True}, {'v': 3}):
            with self.subTest(changes=changes), self.assertRaises(InvalidCameraDocument):
                decode_auth_request(wire(self.consume(**changes)))
        for uid in (0, 2**32-1):
            self.assertEqual(decode_auth_request(wire(self.consume(viewer_uid=uid)))['viewer_uid'], uid)

    def test_duplicate_keys_nonfinite_deep_invalid_and_oversize_documents_are_bounded(self):
        bad = [b'', b'{}', b'[]\n', b'{}\n{}\n', b'\xff\n', b' ' * MAX_BYTES + b'\n',
               b'[' * 2000 + b'0' + b']' * 2000 + b'\n',
               wire(self.consume()).replace(b'"v": 1', b'"v": 1,"v": 1'),
               wire(self.consume()).replace(b'1000', b'NaN'), wire(self.consume(id='bad\n'))]
        for raw in bad:
            with self.subTest(raw=raw[:15]), self.assertRaises(InvalidCameraDocument):
                decode_auth_request(raw)
            with self.assertRaises(InvalidCameraDocument):
                decode_auth_response(raw, correlation='x', operation='consume', site_key=SITE, device_key=DEVICE)

    def test_success_response_correlates_scope_kind_and_at_most_one_second(self):
        response = self.response()
        self.assertEqual(self.decode_response(response), response)
        self.assertEqual(encode_auth_response(response, operation='consume'),
                         encode_auth_response(self.decode_response(response), operation='renew'))
        for changes in ({'valid_for_ms': True}, {'valid_for_ms': 0}, {'valid_for_ms': 1001},
                        {'valid_for_ms': 1.0}, {'lease': TICKET}, {'scope': 'actuators.local.control'},
                        {'site_key': 'other-site'}, {'device_key': 'other-device'}, {'frame': 'bytes'}):
            with self.subTest(changes=changes), self.assertRaises(InvalidCameraDocument):
                self.decode_response(self.response(**changes))
        response['id'] = 'old-request'
        with self.assertRaises(InvalidCameraDocument):
            self.decode_response(response)
        self.assertEqual(self.decode_response(self.response(valid_for_ms=1))['data']['valid_for_ms'], 1)

    def test_release_success_never_returns_a_new_lease(self):
        response = {'v': 1, 'id': 'r', 'ok': True, 'data': {}}
        raw = encode_auth_response(response, operation='release')
        self.assertEqual(decode_auth_response(raw, correlation='r', operation='release',
                                             site_key=SITE, device_key=DEVICE), response)
        with self.assertRaises(InvalidCameraDocument):
            encode_auth_response(self.response(), operation='release')
        with self.assertRaises(InvalidCameraDocument):
            encode_auth_response(response, operation='renew')

    def test_errors_are_small_static_closed_codes_without_diagnostics(self):
        for code in ('denied', 'busy', 'unavailable', 'invalid_request', 'timeout'):
            response = {'v': 1, 'id': 'request-1', 'ok': False, 'error': {'code': code}}
            self.assertEqual(self.decode_response(response), response)
            encode_auth_response(response, operation='consume')
        for response in ({'v': 1, 'id': 'request-1', 'ok': 1, 'data': {}},
                         {'v': 1, 'id': 'request-1', 'ok': False, 'error': {'code': 'token-secret'}},
                         {'v': 1, 'id': 'request-1', 'ok': False, 'error': {'code': 'denied', 'detail': TICKET}}):
            with self.assertRaises(InvalidCameraDocument):
                self.decode_response(response)
            with self.assertRaises(InvalidCameraDocument):
                encode_auth_response(response, operation='consume')

    def test_encoders_do_not_emit_oversized_nonfinite_or_unknown_values(self):
        for value in (self.consume(ticket=object()), self.consume(viewer_uid=float('nan')),
                      self.consume(id='x' * 5000), self.consume(op=[])):
            with self.assertRaises(InvalidCameraDocument):
                encode_auth_request(value)
        with self.assertRaises(InvalidCameraDocument):
            encode_auth_response(self.response(), operation=[])


class CameraTicketProtocolV3Tests(unittest.TestCase):
    def test_camera_operation_is_never_accepted_by_old_versions_or_without_opt_in(self):
        for version in (1, 2, 3):
            request = wire({'v': version, 'id': 'r', 'op': 'camera_ticket', 'token': 'a'*64})
            with self.assertRaises(InvalidLocalRequest):
                decode_request(request, allow_control=True)
            if version != 3:
                with self.assertRaises(InvalidLocalRequest):
                    decode_request(request, allow_control=True, allow_camera=True)
            else:
                self.assertEqual(decode_request(request, allow_camera=True)['op'], 'camera_ticket')

    def test_v3_uses_original_human_token_no_viewer_uid_password_or_media(self):
        request = {'v': 3, 'id': 'r', 'op': 'camera_ticket', 'token': 'a'*64}
        for changes in ({'viewer_uid': 0}, {'site_key': SITE}, {'password': 'secret'},
                        {'token': TICKET}, {'frame': 'bytes'}):
            with self.subTest(changes=changes), self.assertRaises(InvalidLocalRequest):
                decode_request(wire({**request, **changes}), allow_camera=True)

    def test_control_in_v3_requires_its_independent_capability(self):
        request = {'v': 3, 'id': 'r', 'op': 'set_state', 'token': 'a'*64,
                   'command_uuid': '11111111-1111-4111-8111-111111111111', 'actuator_key': 'fan', 'state': 1}
        with self.assertRaises(InvalidLocalRequest):
            decode_request(wire(request), allow_camera=True)
        self.assertEqual(decode_request(wire(request), allow_control=True, allow_camera=True), request)

    def test_original_read_login_and_logout_shapes_are_unchanged_in_every_version(self):
        for version in (1, 2, 3):
            for op, fields in (('login', {'password': 'synthetic phrase'}),
                               ('snapshot', {'token': 'a'*64}), ('logout', {'token': 'a'*64})):
                request = {'v': version, 'id': 'r', 'op': op, **fields}
                self.assertEqual(decode_request(wire(request), allow_control=True, allow_camera=True), request)
