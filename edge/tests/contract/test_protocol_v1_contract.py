import json
from pathlib import Path
import unittest

from hydrobox_edge.adapters.serial.protocol_v1 import (
    EdgeProtocolError,
    MAX_FRAME_BYTES,
    crc16,
    decode_frame,
    encode_frame,
)


FIXTURES = Path(__file__).parents[3] / "protocol" / "v1" / "fixtures" / "golden_frames.json"


class EdgeProtocolV1ContractTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.cases = json.loads(FIXTURES.read_text(encoding="utf-8"))

    def test_independent_edge_codec_matches_every_golden_frame(self) -> None:
        for case in self.cases["valid"]:
            with self.subTest(case=case["name"]):
                wire = encode_frame(case["type"], case["seq"], case["fields"])
                self.assertEqual(wire, case["wire"].encode("ascii"))
                frame = decode_frame(wire)
                self.assertEqual(frame.message_type, case["type"])
                self.assertEqual(frame.seq, case["seq"])
                self.assertEqual(frame.fields, case["fields"])

    def test_invalid_fixtures_keep_the_accepted_error_codes(self) -> None:
        for case in self.cases["invalid"]:
            with self.subTest(case=case["name"]):
                with self.assertRaises(EdgeProtocolError) as caught:
                    decode_frame(case["wire"].encode("ascii"))
                self.assertEqual(caught.exception.code, case["error"])

    def test_parser_bounds_crc_crlf_and_truncation(self) -> None:
        self.assertEqual(crc16(b"123456789"), 0x29B1)
        first = self.cases["valid"][0]["wire"].encode("ascii")
        self.assertEqual(decode_frame(first[:-1] + b"\r\n").message_type, "HELLO")
        for length in range(len(first)):
            with self.subTest(length=length), self.assertRaises(EdgeProtocolError):
                decode_frame(first[:length])
        with self.assertRaisesRegex(EdgeProtocolError, "FRAME_TOO_LONG"):
            decode_frame(b"X" * MAX_FRAME_BYTES + b"\n")
        with self.assertRaisesRegex(EdgeProtocolError, "NON_ASCII"):
            decode_frame("HBX|1|HELLO|seq=1|x=ñ|crc=0000\n")


if __name__ == "__main__":
    unittest.main()
