import io
import json
import logging
import tempfile
import unittest
from pathlib import Path

from config.logging_config import (
    LOGGER_NAME,
    LoggingConfigurationError,
    configure_logging,
    get_logger,
    log_event,
)


class LoggingConfigTests(unittest.TestCase):
    @staticmethod
    def _reset_logging():
        logger = logging.getLogger(LOGGER_NAME)
        for handler in list(logger.handlers):
            logger.removeHandler(handler)
            handler.close()
        logger.addHandler(logging.NullHandler())
        logger.propagate = False
        setattr(logger, "_hydrobox_configured", False)

    def tearDown(self):
        self._reset_logging()

    def test_sensitive_environment_values_are_redacted(self):
        stream = io.StringIO()
        secret = "local-test-secret"
        configure_logging(
            {
                "HYDROBOX_LOG_LEVEL": "INFO",
                "HYDROBOX_DB_PASSWORD": secret,
            },
            stream=stream,
            enable_file=False,
            force=True,
        )

        get_logger("test").error("falló con %s", secret)

        output = stream.getvalue()
        self.assertNotIn(secret, output)
        self.assertIn("<secret>", output)

    def test_rotating_file_handler_writes_to_requested_directory(self):
        with tempfile.TemporaryDirectory() as directory:
            configure_logging(
                {"HYDROBOX_LOG_LEVEL": "INFO"},
                log_directory=directory,
                stream=io.StringIO(),
                force=True,
            )
            get_logger("test").info("operational event")
            for handler in logging.getLogger(LOGGER_NAME).handlers:
                handler.flush()

            log_path = Path(directory) / "hydrobox-desktop.log"
            try:
                self.assertTrue(log_path.is_file())
                self.assertIn(
                    "operational event",
                    log_path.read_text("utf-8"),
                )
            finally:
                self._reset_logging()

    def test_invalid_log_level_is_rejected(self):
        with self.assertRaises(LoggingConfigurationError):
            configure_logging(
                {"HYDROBOX_LOG_LEVEL": "verbose"},
                enable_file=False,
                force=True,
            )

    def test_json_events_are_flat_correlated_and_recursively_redacted(self):
        stream = io.StringIO()
        secret = "configured-secret"
        configure_logging(
            {
                "HYDROBOX_LOG_LEVEL": "INFO",
                "HYDROBOX_LOG_FORMAT": "json",
                "HYDROBOX_API_TOKEN": secret,
            },
            stream=stream,
            enable_file=False,
            force=True,
        )

        log_event(
            get_logger("test"),
            logging.INFO,
            "command.dispatch.accepted",
            component="actuator_command",
            command_uuid="command-41",
            outcome="accepted",
        )

        rendered = json.loads(stream.getvalue())
        self.assertEqual(rendered["event"], "command.dispatch.accepted")
        self.assertEqual(rendered["command_uuid"], "command-41")
        self.assertNotIn("message", rendered)
        self.assertNotIn(secret, stream.getvalue())

    def test_json_exception_omits_exception_text_and_rejects_payload_fields(self):
        stream = io.StringIO()
        configure_logging(
            {
                "HYDROBOX_LOG_LEVEL": "INFO",
                "HYDROBOX_LOG_FORMAT": "json",
            },
            stream=stream,
            enable_file=False,
            force=True,
        )
        unsafe = "password=must-not-appear"
        try:
            raise RuntimeError(unsafe)
        except RuntimeError:
            log_event(
                get_logger("test"),
                logging.ERROR,
                "command.dispatch.failed",
                component="actuator_command",
                outcome="failed",
                error_code="ADAPTER_ERROR",
                exc_info=True,
            )

        rendered = json.loads(stream.getvalue())
        self.assertEqual(rendered["exception_type"], "RuntimeError")
        self.assertNotIn("must-not-appear", stream.getvalue())
        with self.assertRaisesRegex(ValueError, "payload"):
            log_event(
                get_logger("test"),
                logging.INFO,
                "unsafe.event",
                payload="not-allowed",
            )

    def test_json_formatter_redacts_nested_named_secrets(self):
        stream = io.StringIO()
        configure_logging(
            {
                "HYDROBOX_LOG_LEVEL": "INFO",
                "HYDROBOX_LOG_FORMAT": "json",
            },
            stream=stream,
            enable_file=False,
            force=True,
        )
        get_logger("test").info(
            {
                "event": "redaction.checked",
                "authorization": "unsafe",
                "nested": {"client_certificate": "unsafe"},
                "site_key": "university-lab",
            }
        )

        rendered = json.loads(stream.getvalue())
        self.assertEqual(rendered["authorization"], "<secret>")
        self.assertEqual(rendered["nested"]["client_certificate"], "<secret>")
        self.assertEqual(rendered["site_key"], "university-lab")
        self.assertNotIn("unsafe", stream.getvalue())

    def test_invalid_log_format_is_rejected(self):
        with self.assertRaises(LoggingConfigurationError):
            configure_logging(
                {
                    "HYDROBOX_LOG_LEVEL": "INFO",
                    "HYDROBOX_LOG_FORMAT": "xml",
                },
                enable_file=False,
                force=True,
            )


if __name__ == "__main__":
    unittest.main()
