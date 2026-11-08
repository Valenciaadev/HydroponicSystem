from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from hydrobox_edge.__main__ import main
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.adapters.sqlite.event_store import SCHEMA_VERSION


class EdgeCliTests(unittest.TestCase):
    def test_check_config_reports_only_safe_status(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            values = {
                "HYDROBOX_EDGE_SITE_ID": "site_test",
                "HYDROBOX_EDGE_DEVICE_ID": "edge_test",
                "HYDROBOX_EDGE_ENVIRONMENT": "test",
                "HYDROBOX_EDGE_STATE_DIR": str(Path(directory).resolve()),
            }
            output = StringIO()
            with patch.dict("os.environ", values, clear=True), redirect_stdout(output):
                self.assertEqual(main(["--check-config"]), 0)
            self.assertEqual(json.loads(output.getvalue()), {"status": "ok", "environment": "test"})

    def test_self_test_opens_only_local_store_and_closes_it(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            values = {
                "HYDROBOX_EDGE_SITE_ID": "site_test",
                "HYDROBOX_EDGE_DEVICE_ID": "edge_test",
                "HYDROBOX_EDGE_ENVIRONMENT": "test",
                "HYDROBOX_EDGE_STATE_DIR": str(Path(directory).resolve()),
            }
            output = StringIO()
            with patch.dict("os.environ", values, clear=True), redirect_stdout(output):
                self.assertEqual(main(["--self-test"]), 0)
            self.assertEqual(json.loads(output.getvalue())["store_schema"], SCHEMA_VERSION)
            self.assertTrue((Path(directory) / "edge.sqlite3").exists())

    def test_invalid_config_fails_without_echoing_the_value(self) -> None:
        unsafe = "unsafe-secret-value!"
        values = {
            "HYDROBOX_EDGE_SITE_ID": unsafe,
            "HYDROBOX_EDGE_DEVICE_ID": "edge_test",
            "HYDROBOX_EDGE_ENVIRONMENT": "test",
            "HYDROBOX_EDGE_STATE_DIR": str(Path.cwd()),
        }
        error = StringIO()
        with patch.dict("os.environ", values, clear=True), redirect_stderr(error):
            self.assertEqual(main(["--check-config"]), 2)
        self.assertNotIn(unsafe, error.getvalue())

    def test_diagnostics_reports_safe_health_and_durable_counters(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            values = {
                "HYDROBOX_EDGE_SITE_ID": "site_test",
                "HYDROBOX_EDGE_DEVICE_ID": "edge_test",
                "HYDROBOX_EDGE_ENVIRONMENT": "test",
                "HYDROBOX_EDGE_STATE_DIR": str(Path(directory).resolve()),
            }
            output = StringIO()
            with patch.dict("os.environ", values, clear=True), redirect_stdout(output):
                self.assertEqual(main(["--diagnostics"]), 0)
            document = json.loads(output.getvalue())
            self.assertEqual(document["site_id"], "site_test")
            self.assertEqual(document["runtime"]["components"]["store"]["state"], "online")
            self.assertEqual(document["metrics"]["journal_total"], 0)
            self.assertNotIn("database", output.getvalue().lower())

    def test_trace_reports_metadata_only_and_honors_limit(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            state_dir = Path(directory).resolve()
            store = SQLiteEventStore(state_dir / "edge.sqlite3")
            store.open()
            store.append_journal(
                "command.accepted",
                {"password": "must-not-appear", "raw": "payload"},
                aggregate_id="command-41",
            )
            store.append_journal(
                "command.completed",
                {"state": 1},
                aggregate_id="command-41",
            )
            store.close()
            values = {
                "HYDROBOX_EDGE_SITE_ID": "site_test",
                "HYDROBOX_EDGE_DEVICE_ID": "edge_test",
                "HYDROBOX_EDGE_ENVIRONMENT": "test",
                "HYDROBOX_EDGE_STATE_DIR": str(state_dir),
            }
            output = StringIO()
            with patch.dict("os.environ", values, clear=True), redirect_stdout(output):
                self.assertEqual(main(["--trace-id", "command-41", "--limit", "1"]), 0)
            document = json.loads(output.getvalue())
            self.assertEqual(document["event_count"], 1)
            self.assertEqual(document["events"][0]["event_type"], "command.completed")
            self.assertNotIn("must-not-appear", output.getvalue())
            self.assertNotIn("payload", output.getvalue())

    def test_run_rejects_unimplemented_real_adapter_without_leaking_lock(self) -> None:
        with tempfile.TemporaryDirectory() as directory:
            values = {
                "HYDROBOX_EDGE_SITE_ID": "site_test",
                "HYDROBOX_EDGE_DEVICE_ID": "edge_test",
                "HYDROBOX_EDGE_ENVIRONMENT": "development",
                "HYDROBOX_EDGE_STATE_DIR": str(Path(directory).resolve()),
                "HYDROBOX_EDGE_SERIAL_ADAPTER": "pyserial",
                "HYDROBOX_EDGE_SERIAL_PORT": "COM99",
                "HYDROBOX_EDGE_MESSAGE_BUS_ADAPTER": "disabled",
                "HYDROBOX_EDGE_CENTRAL_API_ADAPTER": "disabled",
            }
            error = StringIO()
            with patch.dict("os.environ", values, clear=True), redirect_stderr(error):
                self.assertEqual(main(["--run"]), 2)
                values["HYDROBOX_EDGE_SERIAL_ADAPTER"] = "disabled"
                values.pop("HYDROBOX_EDGE_SERIAL_PORT")
                with patch.dict("os.environ", values, clear=True), redirect_stdout(StringIO()):
                    self.assertEqual(main(["--self-test"]), 0)
            self.assertIn("ConfigurationError", error.getvalue())


if __name__ == "__main__":
    unittest.main()
