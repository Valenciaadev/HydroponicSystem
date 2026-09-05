import json
from pathlib import Path
import unittest

from protocol.reference.hydrobox_protocol_v1 import (
    MAX_FRAME_BYTES,
    ProtocolError,
    crc16_ccitt_false,
    decode_and_validate,
    parse_frame,
    serialize_frame,
)


FIXTURES = (
    Path(__file__).parents[1] / "v1" / "fixtures" / "golden_frames.json"
)


class ProtocolV1GoldenTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads(FIXTURES.read_text(encoding="utf-8"))

    def test_valid_golden_frames_round_trip(self):
        for case in self.cases["valid"]:
            with self.subTest(case=case["name"]):
                wire = serialize_frame(case["type"], case["seq"], case["fields"])
                self.assertEqual(case["wire"].encode("ascii"), wire)
                decoded = decode_and_validate(wire)
                self.assertEqual(case["type"], decoded.message_type)
                self.assertEqual(case["seq"], decoded.seq)
                self.assertEqual(case["fields"], decoded.fields)

    def test_invalid_golden_frames_fail_with_stable_code(self):
        for case in self.cases["invalid"]:
            with self.subTest(case=case["name"]):
                with self.assertRaises(ProtocolError) as caught:
                    decode_and_validate(case["wire"].encode("ascii"))
                self.assertEqual(case["error"], caught.exception.code)

    def test_crlf_is_accepted_but_serializer_is_lf_canonical(self):
        case = self.cases["valid"][0]
        wire = case["wire"].encode("ascii")
        decoded = decode_and_validate(wire[:-1] + b"\r\n")
        self.assertEqual(case["type"], decoded.message_type)
        self.assertTrue(serialize_frame(case["type"], case["seq"], case["fields"]).endswith(b"\n"))

    def test_overflow_and_non_ascii_are_rejected(self):
        with self.assertRaisesRegex(ProtocolError, "FRAME_TOO_LONG"):
            parse_frame(b"X" * MAX_FRAME_BYTES + b"\n")
        with self.assertRaisesRegex(ProtocolError, "NON_ASCII"):
            parse_frame("HBX|1|HELLO|seq=1|x=ñ|crc=0000\n")

    def test_crc_known_vector(self):
        self.assertEqual(0x29B1, crc16_ccitt_false(b"123456789"))

    def test_same_command_uuid_serializes_identically(self):
        case = next(item for item in self.cases["valid"] if item["name"] == "command_run_for")
        first = serialize_frame(case["type"], case["seq"], case["fields"])
        second = serialize_frame(case["type"], case["seq"], dict(reversed(list(case["fields"].items()))))
        self.assertEqual(first, second)

    def test_every_truncated_prefix_is_rejected(self):
        wire = self.cases["valid"][0]["wire"].encode("ascii")
        for length in range(len(wire)):
            with self.subTest(length=length):
                with self.assertRaises(ProtocolError):
                    parse_frame(wire[:length])

    def test_noise_line_does_not_poison_following_frame(self):
        wire = self.cases["valid"][0]["wire"].encode("ascii")
        with self.assertRaisesRegex(ProtocolError, "BAD_SYNTAX"):
            parse_frame(b"legacy-noise\n")
        self.assertEqual("HELLO", decode_and_validate(wire).message_type)


if __name__ == "__main__":
    unittest.main()
