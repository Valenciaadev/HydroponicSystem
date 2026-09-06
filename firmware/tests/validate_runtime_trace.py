"""Validate representative C++ firmware output with the Python v1 oracle."""

from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
from protocol.reference.hydrobox_protocol_v1 import decode_and_validate


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("trace", type=Path)
    args = parser.parse_args()
    frames = [decode_and_validate(line) for line in args.trace.read_bytes().splitlines(keepends=True)]
    counts = Counter(frame.message_type for frame in frames)
    expected = {"READY": 1, "CAPABILITY": 12, "CAPS_END": 1, "TELEMETRY": 6}
    for message_type, count in expected.items():
        if counts[message_type] != count:
            raise AssertionError(f"{message_type}: expected {count}, received {counts[message_type]}")
    if not any(frame.message_type == "ACK" and frame.fields["stage"] == "accepted" for frame in frames):
        raise AssertionError("missing accepted ACK")
    if not any(frame.message_type == "ACK" and frame.fields["stage"] == "completed" for frame in frames):
        raise AssertionError("missing completed ACK")
    if not any(frame.message_type == "ERROR" and frame.fields["code"] == "COMMAND_EXPIRED" for frame in frames):
        raise AssertionError("missing command expiry evidence")
    print(f"firmware runtime trace validated by Python oracle: {len(frames)} frames")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
