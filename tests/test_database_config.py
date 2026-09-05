import unittest

from config.database import (
    CORE_DATABASE_NAME,
    DatabaseConfigurationError,
    read_database_settings,
)


class DatabaseConfigTests(unittest.TestCase):
    def _environment(self, **overrides):
        values = {
            "HYDROBOX_DB_HOST": "db.local",
            "HYDROBOX_DB_PORT": "3307",
            "HYDROBOX_DB_USER": "hydro_test",
            "HYDROBOX_DB_PASSWORD": "unit-test-only",
        }
        values.update(overrides)
        return values

    def test_settings_always_target_canonical_core(self):
        environment = self._environment(HYDROBOX_DB_NAME="other_database")

        settings = read_database_settings(environment)

        self.assertEqual(settings.database, CORE_DATABASE_NAME)
        self.assertEqual(settings.database, "hydrobox")

    def test_password_is_required_and_hidden_from_repr(self):
        environment = self._environment(HYDROBOX_DB_PASSWORD="")

        with self.assertRaisesRegex(
            DatabaseConfigurationError,
            "HYDROBOX_DB_PASSWORD",
        ):
            read_database_settings(environment)

        settings = read_database_settings(self._environment())
        self.assertNotIn(settings.password, repr(settings))

    def test_port_must_be_in_tcp_range(self):
        for value in ("not-a-port", "0", "65536"):
            with self.subTest(value=value):
                with self.assertRaises(DatabaseConfigurationError):
                    read_database_settings(
                        self._environment(HYDROBOX_DB_PORT=value)
                    )


if __name__ == "__main__":
    unittest.main()
