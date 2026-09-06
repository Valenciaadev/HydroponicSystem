import json
from pathlib import Path
import random
import unittest

from hydrobox_edge.adapters.serial.frame_stream import FrameStream
from hydrobox_edge.adapters.serial.protocol_v1 import MAX_FRAME_BYTES, decode_frame, encode_frame


FIXTURES = Path(__file__).parents[3] / "protocol" / "v1" / "fixtures" / "golden_frames.json"


class FrameStreamTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.cases = json.loads(FIXTURES.read_text(encoding="utf-8"))

    def test_all_golden_frames_at_every_two_chunk_boundary(self):
        for case in self.cases["valid"]:
            wire = case["wire"].encode("ascii")
            expected = decode_frame(wire)
            for split in range(len(wire) + 1):
                with self.subTest(case=case["name"], split=split):
                    parser = FrameStream()
                    events = list(parser.feed(wire[:split], now_ms=0))
                    events.extend(parser.feed(wire[split:], now_ms=1))
                    self.assertEqual([event.frame for event in events], [expected])
                    self.assertEqual(parser.buffered_bytes, 0)

    def test_coalesced_and_bytewise_input_and_crlf(self):
        wire = b"".join(case["wire"].encode("ascii") for case in self.cases["valid"])
        coalesced = list(FrameStream().feed(wire, now_ms=0))
        parser = FrameStream(frame_timeout_ms=10000)
        bytewise = []
        for index, byte in enumerate(wire):
            bytewise.extend(parser.feed(bytes([byte]), now_ms=index))
        self.assertEqual(bytewise, coalesced)
        crlf = list(FrameStream().feed(wire.replace(b"\n", b"\r\n"), now_ms=0))
        self.assertEqual(crlf, coalesced)

    def test_canonical_errors_do_not_poison_following_frame(self):
        valid = self.cases["valid"][0]["wire"].encode("ascii")
        for case in self.cases["invalid"]:
            parser = FrameStream()
            wire = case["wire"].encode("ascii")
            events = list(parser.feed(wire, now_ms=0))
            if not wire.endswith(b"\n"):
                events.append(parser.expire(now_ms=1000))
                events.extend(parser.feed(b"\n", now_ms=1000))
            self.assertEqual(events[0].error_code, case["error"])
            self.assertEqual(list(parser.feed(valid, now_ms=1000))[0].frame, decode_frame(valid))

    def test_oversize_discard_is_bounded_and_does_not_accept_embedded_suffix(self):
        parser = FrameStream()
        valid = self.cases["valid"][0]["wire"].encode("ascii")
        self.assertEqual(list(parser.feed(b"X" * MAX_FRAME_BYTES, now_ms=0)), [])
        self.assertEqual(parser.buffered_bytes, MAX_FRAME_BYTES)
        events = list(parser.feed(b"X" * 100000 + valid + valid, now_ms=1))
        self.assertEqual([event.error_code for event in events], ["FRAME_TOO_LONG", None])
        self.assertEqual(events[-1].frame, decode_frame(valid))
        self.assertEqual(parser.buffered_bytes, 0)

    def test_exact_512_byte_frame_accepts_lf_but_rejects_extra_cr(self):
        fields = {"count": "1", "x_a": "a" * 160, "x_b": "b" * 160, "x_c": "c"}
        initial = encode_frame("CAPS_END", 1, fields)
        fields["x_c"] = "c" * (1 + MAX_FRAME_BYTES - len(initial))
        wire = encode_frame("CAPS_END", 1, fields)
        self.assertEqual(len(wire), MAX_FRAME_BYTES)
        parser = FrameStream()
        self.assertEqual(list(parser.feed(wire, now_ms=0))[0].frame, decode_frame(wire))
        self.assertEqual(list(parser.feed(wire[:-1] + b"\r\n", now_ms=1))[0].error_code, "FRAME_TOO_LONG")

    def test_partial_timeout_discards_through_lf_and_reset_forgets_session(self):
        parser = FrameStream(frame_timeout_ms=10)
        valid = self.cases["valid"][0]["wire"].encode("ascii")
        self.assertEqual(list(parser.feed(valid[:10], now_ms=0)), [])
        self.assertIsNone(parser.expire(now_ms=9))
        self.assertEqual(parser.expire(now_ms=10).error_code, "TRUNCATED_FRAME")
        self.assertIsNone(parser.expire(now_ms=11))
        events = list(parser.feed(valid[10:] + valid, now_ms=12))
        self.assertEqual([event.frame for event in events], [decode_frame(valid)])
        list(parser.feed(valid[:10], now_ms=13))
        self.assertEqual(parser.reset().error_code, "TRUNCATED_FRAME")
        self.assertEqual(list(parser.feed(valid, now_ms=0))[0].frame, decode_frame(valid))

    def test_seeded_noise_is_bounded_and_never_becomes_a_valid_frame(self):
        rng = random.Random(42)
        parser = FrameStream()
        for now_ms in range(1000):
            chunk = bytes(rng.randrange(256) for _ in range(rng.randrange(1, 128)))
            for event in parser.feed(chunk, now_ms=now_ms):
                self.assertIsNone(event.frame)
                self.assertIsNotNone(event.error_code)
            self.assertLessEqual(parser.buffered_bytes, MAX_FRAME_BYTES)


if __name__ == "__main__":
    unittest.main()
