import unittest
from unittest.mock import Mock, patch

from config.database import DatabaseSettings
from models.db_connection import connect_v2_db


class DatabaseConnectionTests(unittest.TestCase):
    @patch("models.db_connection.mysql.connector.connect")
    @patch("models.db_connection.read_database_settings")
    def test_connection_targets_core_and_sets_utc(
        self,
        read_settings,
        connector,
    ):
        read_settings.return_value = DatabaseSettings(
            host="db.local",
            port=3307,
            user="hydro_test",
            password="unit-test-only",
        )
        cursor = Mock()
        connection = Mock()
        connection.cursor.return_value = cursor
        connector.return_value = connection

        result = connect_v2_db()

        self.assertIs(result, connection)
        connector.assert_called_once_with(
            host="db.local",
            port=3307,
            user="hydro_test",
            password="unit-test-only",
            database="hydrobox",
            use_pure=connector.call_args.kwargs["use_pure"],
            connection_timeout=5,
        )
        cursor.execute.assert_called_once_with("SET time_zone = '+00:00'")
        cursor.close.assert_called_once_with()

    @patch("models.db_connection.mysql.connector.connect")
    @patch("models.db_connection.read_database_settings")
    def test_invalid_configuration_does_not_open_connection(
        self,
        settings,
        connector,
    ):
        from config.database import DatabaseConfigurationError

        settings.side_effect = DatabaseConfigurationError("invalid")

        with self.assertLogs(
            "hydrobox.models.db_connection",
            level="ERROR",
        ) as logs:
            self.assertIsNone(connect_v2_db())

        connector.assert_not_called()
        self.assertIn("Configuración de Core DB inválida", logs.output[0])

    @patch("models.db_connection.mysql.connector.connect")
    @patch("models.db_connection.read_database_settings")
    def test_utc_setup_failure_closes_connection(
        self,
        read_settings,
        connector,
    ):
        import mysql.connector

        read_settings.return_value = DatabaseSettings(
            host="db.local",
            port=3307,
            user="hydro_test",
            password="unit-test-only",
        )
        cursor = Mock()
        cursor.execute.side_effect = mysql.connector.Error("no timezone")
        connection = Mock()
        connection.cursor.return_value = cursor
        connector.return_value = connection

        with self.assertLogs(
            "hydrobox.models.db_connection",
            level="ERROR",
        ) as logs:
            self.assertIsNone(connect_v2_db())

        connection.close.assert_called_once_with()
        cursor.close.assert_called_once_with()
        self.assertIn("sesión UTC", logs.output[0])


if __name__ == "__main__":
    unittest.main()
