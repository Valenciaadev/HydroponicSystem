import json
import struct
import unittest

from hydrobox_edge.camera.local_media_protocol import (
    MAX_HEADER, MAX_PAYLOAD, InvalidLocalFrame, decode_header, encode_header, header_length, validate_payload,
    decode_watch, encode_watch,
)


BOOT = '11111111-1111-4111-8111-111111111111'
CONTEXT = {'boot_id': BOOT, 'site_key': 'university-lab', 'device_key': 'edge_main', 'now_ms': 10000}


class LocalMediaProtocolTests(unittest.TestCase):
    def header(self, **changes):
        return {'v': 1, 'codec': 'h264-annexb', 'sequence': 7,
                'captured_at': '2026-11-08T20:00:00.123456Z', 'bytes': 3, 'deadline_ms': 11000,
                'boot_id': BOOT, 'site_key': 'university-lab', 'device_key': 'edge_main', **changes}

    def test_roundtrip_preserves_absolute_deadline_and_prefix_length(self):
        packet = encode_header(self.header(), **CONTEXT)
        length = header_length(packet[:4])
        self.assertEqual(length, len(packet)-4)
        header = decode_header(packet[4:], **{**CONTEXT, 'now_ms': 10200})
        self.assertEqual(header, self.header())
        self.assertEqual(header['deadline_ms'], 11000)  # never arrival10200+1000
        validate_payload(header, b'xyz', now_ms=10999)
        with self.assertRaises(InvalidLocalFrame):
            validate_payload(header, b'xyz', now_ms=11000)

    def test_header_prefix_is_bounded_before_allocation_or_body_read(self):
        for prefix in (b'', b'123', b'12345', bytearray(4), struct.pack('!I', 0),
                       struct.pack('!I', MAX_HEADER+1), struct.pack('!I', 2**32-1)):
            with self.subTest(prefix=prefix), self.assertRaises(InvalidLocalFrame):
                header_length(prefix)
        for length in (1, MAX_HEADER):
            self.assertEqual(header_length(struct.pack('!I', length)), length)

    def test_unknown_boot_site_or_device_never_decodes_as_an_authorized_frame(self):
        raw = encode_header(self.header(), **CONTEXT)[4:]
        for context in ({'boot_id': None}, {'boot_id': '22222222-2222-4222-8222-222222222222'},
                        {'site_key': 'other-site'}, {'device_key': 'other-device'}):
            with self.subTest(context=context), self.assertRaises(InvalidLocalFrame):
                decode_header(raw, **{**CONTEXT, **context})

    def test_header_and_payload_recheck_expiry_without_extending_it(self):
        raw = encode_header(self.header(), **CONTEXT)[4:]
        for now in (11000, 11001, 9999, True, 10000.0, -1):
            with self.subTest(now=now), self.assertRaises(InvalidLocalFrame):
                decode_header(raw, **{**CONTEXT, 'now_ms': now})
        header = decode_header(raw, **CONTEXT)
        with self.assertRaises(InvalidLocalFrame):
            validate_payload(header, b'xyz', now_ms=11001)
        self.assertEqual(header['deadline_ms'], 11000)

    def test_payload_length_is_exact_bounded_and_not_a_video_validator(self):
        header = self.header()
        validate_payload(header, b'xyz', now_ms=10001)  # framing accepts opaque bytes; decoder must validate H264
        for payload in (b'', b'xx', b'xxxx', bytearray(b'xyz'), 'xyz'):
            with self.assertRaises(InvalidLocalFrame):
                validate_payload(header, payload, now_ms=10001)
        for size in (0, True, -1, MAX_PAYLOAD+1):
            with self.assertRaises(InvalidLocalFrame):
                encode_header(self.header(bytes=size), **CONTEXT)
        self.assertEqual(decode_header(encode_header(self.header(bytes=MAX_PAYLOAD), **CONTEXT)[4:],
                                      **CONTEXT)['bytes'], MAX_PAYLOAD)

    def test_closed_header_rejects_credentials_extra_fields_and_wrong_types(self):
        for changes in ({'ticket': 'must-not-echo'}, {'lease': 'secret'}, {'v': True}, {'codec': 'vp8'},
                        {'sequence': True}, {'sequence': -1}, {'sequence': 2**63},
                        {'deadline_ms': True}, {'deadline_ms': 11001}, {'boot_id': BOOT.replace('-', '')},
                        {'site_key': 'bad\n'}, {'captured_at': '2026-11-08T20:00:00Z'},
                        {'captured_at': '2026-02-31T20:00:00.000000Z'}):
            with self.subTest(changes=changes), self.assertRaises(InvalidLocalFrame) as error:
                encode_header(self.header(**changes), **CONTEXT)
            self.assertNotIn('must-not-echo', str(error.exception))

    def test_duplicate_keys_nonfinite_truncated_deep_and_oversize_json_are_rejected(self):
        raw = json.dumps(self.header()).encode()
        for bad in (b'', b'[]', raw[:-1], b'\xff', b' '*513,
                    raw.replace(b'"v": 1', b'"v":1,"v":1'),
                    raw.replace(b'11000', b'Infinity'), b'['*255+b'0'+b']'*255):
            with self.subTest(raw=bad[:12]), self.assertRaises(InvalidLocalFrame):
                decode_header(bad, **CONTEXT)

    def test_sequence_boundaries_and_utc_fraction_are_preserved(self):
        for sequence in (0, 2**63-1):
            expected = self.header(sequence=sequence, deadline_ms=10001)
            self.assertEqual(decode_header(encode_header(expected, **CONTEXT)[4:], **CONTEXT), expected)

    def test_watch_handshake_contains_only_the_separate_one_use_ticket(self):
        ticket = 'lcam-ticket-1.'+'a'*64
        self.assertEqual(decode_watch(encode_watch(ticket)), ticket)
        for token in ('a'*64, 'lcam-lease-1.'+'a'*64, None, True, {'token': ticket}):
            with self.assertRaises(InvalidLocalFrame):
                encode_watch(token)

    def test_watch_cannot_select_viewer_uid_site_password_or_control(self):
        request = {'v': 1, 'op': 'watch', 'ticket': 'lcam-ticket-1.'+'a'*64}
        for changes in ({'viewer_uid': 0}, {'password': 'secret'}, {'site_key': 'other-site'},
                        {'op': 'set_state'}, {'v': True}, {'v': 3}):
            with self.assertRaises(InvalidLocalFrame):
                decode_watch((json.dumps({**request, **changes})+'\n').encode())

    def test_watch_rejects_duplicates_truncation_nonfinite_and_oversize(self):
        raw = encode_watch('lcam-ticket-1.'+'a'*64)
        for bad in (b'', b'[]\n', raw[:-1], b'\xff\n', b' '*513,
                    raw.replace(b'"v":1', b'"v":1,"v":1'), raw.replace(b'"v":1', b'"v":NaN')):
            with self.assertRaises(InvalidLocalFrame):
                decode_watch(bad)
