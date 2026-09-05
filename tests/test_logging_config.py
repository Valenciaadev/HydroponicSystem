import io
import logging
import tempfile
import unittest
from pathlib import Path

from config.logging_config import (
    LOGGER_NAME,
    LoggingConfigurationError,
    configure_logging,
    get_logger,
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


if __name__ == "__main__":
    unittest.main()
