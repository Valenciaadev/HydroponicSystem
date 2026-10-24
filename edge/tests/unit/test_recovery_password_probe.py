import asyncio
from concurrent.futures import ThreadPoolExecutor
from contextlib import redirect_stdout
import importlib.util
from io import StringIO
import json
from pathlib import Path
import sys
import threading
import unittest
from unittest.mock import patch


_PATH = Path(__file__).resolve().parents[2] / "scripts" / "profile_recovery_password.py"
_SPEC = importlib.util.spec_from_file_location("edge_recovery_probe", _PATH)
assert _SPEC is not None and _SPEC.loader is not None
probe = importlib.util.module_from_spec(_SPEC)
sys.modules[_SPEC.name] = probe
_SPEC.loader.exec_module(probe)


class RecoveryPasswordProbeTests(unittest.TestCase):
    def test_candidates_are_fixed_and_not_automatic_product_configuration(self) -> None:
        self.assertEqual([(c.n, c.r, c.p) for c in probe.CANDIDATES],
                         [(2**17, 8, 1), (2**16, 8, 2)])
        for candidate in probe.CANDIDATES:
            self.assertGreater(candidate.maxmem, 128 * candidate.n * candidate.r)

    def test_derivation_forwards_cost_and_explicit_memory_limit(self) -> None:
        candidate = probe.CANDIDATES[0]
        with patch.object(probe.hashlib, "scrypt", return_value=b"derived") as derive:
            self.assertEqual(probe._derive(candidate, b"synthetic", b"salt"), b"derived")
        derive.assert_called_once_with(
            b"synthetic", salt=b"salt", n=2**17, r=8, p=1,
            maxmem=192 * 1024**2, dklen=32,
        )

    def test_measure_reports_metadata_not_password_salt_or_derived_value(self) -> None:
        calls = []
        loop_thread = threading.get_ident()

        def fake(candidate, password, salt):
            calls.append((password, salt, threading.get_ident()))
            return b"wrong" if password.endswith(b"different") else b"not-a-hash"

        async def run():
            with ThreadPoolExecutor(max_workers=1) as executor:
                return await probe.measure(probe.CANDIDATES[1], executor, fake)

        with patch.object(probe.secrets, "token_bytes", return_value=b"synthetic-salt!!"):
            result = asyncio.run(run())
        self.assertEqual(result["samples"], 5)
        self.assertEqual(result["estimated_working_mib"], 64)
        self.assertEqual(result["negative_control"], "pass")
        self.assertEqual(len(calls), 7)  # warmup, five measurements, negative control
        self.assertEqual(len({call[2] for call in calls}), 1)
        self.assertNotEqual(calls[0][2], loop_thread)
        serialized = json.dumps(result)
        for private in ("synthetic-salt!!", "not-a-hash", probe._SYNTHETIC.decode()):
            self.assertNotIn(private, serialized)

    def test_broken_negative_control_fails_instead_of_reporting_success(self) -> None:
        async def run():
            with ThreadPoolExecutor(max_workers=1) as executor:
                return await probe.measure(probe.CANDIDATES[0], executor, lambda *_: b"same")

        with self.assertRaises(ValueError):
            asyncio.run(run())

    def test_inconsistent_derivation_fails_before_more_work_is_queued(self) -> None:
        calls = []

        def inconsistent(*_):
            calls.append(1)
            return bytes(calls)

        async def run():
            with ThreadPoolExecutor(max_workers=1) as executor:
                return await probe.measure(probe.CANDIDATES[0], executor, inconsistent)

        with self.assertRaises(ValueError):
            asyncio.run(run())
        self.assertEqual(len(calls), 2)

    def test_missing_algorithm_or_resource_error_has_no_fallback_or_exception_leak(self) -> None:
        for error in (AttributeError, ValueError, RuntimeError, MemoryError, OSError):
            async def broken():
                raise error("must-not-echo")

            output = StringIO()
            with patch.object(probe, "probe", broken), redirect_stdout(output):
                self.assertEqual(probe.main(), 2)
            self.assertEqual(json.loads(output.getvalue()),
                             {"status": "probe-failed", "no_fallback": True})
            self.assertNotIn("must-not-echo", output.getvalue())


if __name__ == "__main__":
    unittest.main()
