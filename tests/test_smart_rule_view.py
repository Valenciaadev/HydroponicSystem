import os
import unittest

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtWidgets import QApplication

from views.smart_rule_view import SmartRuleDialog, SmartRuleView
from views.ui_components import EmptyStateCard


SENSORS = [
    {
        "sensor_key": "air_temperature",
        "name": "Temperatura del aire",
        "unit_symbol": "°C",
    }
]
ACTUATORS = [
    {"actuator_key": "fan", "name": "Ventilador", "actuator_type": "fan"},
    {
        "actuator_key": "flora_grow_pump",
        "name": "Bomba Grow",
        "actuator_type": "dosing_pump",
    },
]


class FakeCatalog:
    def __init__(self, rows):
        self.rows = rows

    def list_sensors(self, active_only=True):
        return self.rows

    def list_actuators(self, active_only=True):
        return self.rows


class FakeService:
    def __init__(self, rules=None, error=None):
        self.rules = rules or []
        self.error = error

    def list_rules(self, *, enabled_only=False):
        if self.error:
            raise self.error
        return self.rules


class SmartRuleDialogTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_dialog_hides_engine_controls_and_excludes_dosing(self):
        dialog = SmartRuleDialog(None, SENSORS, ACTUATORS)
        self.addCleanup(dialog.deleteLater)

        self.assertEqual(dialog.actuator.count(), 1)
        self.assertEqual(dialog.actuator.currentData(), "fan")
        self.assertTrue(dialog.advanced_card.isHidden())

        dialog.name.setText("Ventilar por calor")
        dialog.threshold.setValue(28.5)
        definition = dialog.definition(7)

        self.assertEqual(definition["sensor_key"], "air_temperature")
        self.assertEqual(definition["active_state"], 1)
        self.assertEqual(definition["inactive_state"], 0)
        self.assertFalse(definition["is_enabled"])
        self.assertEqual(definition["created_by_user_id"], 7)

    def test_edit_preserves_state_and_optimistic_fields_remain_outside_dialog(self):
        rule = _rule(is_enabled=True, active_state=0, inactive_state=1)
        dialog = SmartRuleDialog(None, SENSORS, ACTUATORS, rule)
        self.addCleanup(dialog.deleteLater)

        definition = dialog.definition(4)

        self.assertTrue(definition["is_enabled"])
        self.assertEqual(definition["active_state"], 0)
        self.assertEqual(definition["inactive_state"], 1)
        self.assertFalse(hasattr(dialog, "version"))


class SmartRuleViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def _view(self, service):
        return SmartRuleView(
            None,
            embed=True,
            service=service,
            sensor_repository=FakeCatalog(SENSORS),
            actuator_repository=FakeCatalog(ACTUATORS),
        )

    def test_empty_and_unavailable_states_are_inline(self):
        empty = self._view(FakeService())
        self.addCleanup(empty.deleteLater)
        self.assertEqual(len(empty.findChildren(EmptyStateCard)), 1)
        self.assertTrue(empty.notice.isHidden())

        unavailable = self._view(FakeService(error=RuntimeError("schema absent")))
        self.addCleanup(unavailable.deleteLater)
        self.assertEqual(len(unavailable.findChildren(EmptyStateCard)), 1)
        self.assertFalse(unavailable.notice.isHidden())
        self.assertIn("Core v7", unavailable.notice.text())

    def test_rule_card_explains_condition_action_and_policy(self):
        view = self._view(FakeService([_rule()]))
        self.addCleanup(view.deleteLater)

        labels = [label.text() for label in view.findChildren(type(view.notice))]
        self.assertTrue(any("Temperatura del aire ≥ 28.5 °C" in text for text in labels))
        self.assertTrue(any("persistencia 30 s" in text for text in labels))


def _rule(**overrides):
    rule = {
        "rule_uuid": "11111111-1111-4111-8111-111111111111",
        "version": 2,
        "name": "Ventilar por calor",
        "sensor_key": "air_temperature",
        "sensor_name": "Temperatura del aire",
        "unit_symbol": "°C",
        "direction_key": "above",
        "threshold_value": 28.5,
        "hysteresis": 1.0,
        "debounce_seconds": 30,
        "cooldown_seconds": 300,
        "freshness_seconds": 120,
        "priority": 50,
        "actuator_key": "fan",
        "actuator_name": "Ventilador",
        "actuator_type": "fan",
        "active_state": 1,
        "inactive_state": 0,
        "is_enabled": False,
    }
    rule.update(overrides)
    return rule


if __name__ == "__main__":
    unittest.main()
