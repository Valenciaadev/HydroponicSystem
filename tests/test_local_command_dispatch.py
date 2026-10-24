"""Transitional Core queue excludes historical local facts, not user history."""
import unittest
from unittest.mock import Mock

from models.repositories.actuator_repository import ActuatorRepository


class LocalCommandDispatchTests(unittest.TestCase):
    def test_pending_selector_filters_origin_before_limiting(self):
        connection = Mock()
        cursor = connection.cursor.return_value
        cursor.fetchall.return_value = []
        repository = ActuatorRepository(connection_factory=lambda: connection)
        self.assertEqual(repository.list_pending_commands(limit=1), [])
        sql, params = cursor.execute.call_args.args
        self.assertIn("ac.origin_key = 'central'", sql)
        self.assertLess(sql.index("ac.origin_key"), sql.index("LIMIT %s"))
        self.assertEqual(params, (1,))
        cursor.close.assert_called_once()
        connection.close.assert_called_once()

    def test_history_is_not_filtered_as_if_it_were_a_dispatch_queue(self):
        connection = Mock()
        cursor = connection.cursor.return_value
        cursor.fetchall.return_value = []
        repository = ActuatorRepository(connection_factory=lambda: connection)
        repository.list_latest_commands_by_actuator()
        sql = cursor.execute.call_args.args[0]
        self.assertNotIn("origin_key", sql)


if __name__ == '__main__':
    unittest.main()
