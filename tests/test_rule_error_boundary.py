"""ERR-02: rule failures do not leak diagnostics, fabricate empty or retry writes."""
import unittest
from datetime import datetime
from time import monotonic
from unittest.mock import Mock, patch

from PyQt5.QtCore import QCoreApplication, QEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog, QTableWidget

from models.repositories.smart_rule_repository import SmartRuleConflictError, SmartRuleNotFoundError
from tests.test_smart_rule_view import _rule
from tests.test_visual_review import RULES
from views import automation_view as automation
from views import smart_rule_view as smart
from views import rule_errors
from views.ui_components import EmptyStateCard


DIAGNOSTIC = "SELECT private_field; private@example.invalid; password=synthetic-private"


class RuleErrorBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def variants(self):
        for module, view_type, component, reader, rule in (
            (automation, automation.AutomationView, "automation", "list_automations", dict(RULES[0])),
            (smart, smart.SmartRuleView, "smart_rules", "list_rules", _rule()),
        ):
            service = Mock()
            getattr(service, reader).return_value = [rule]
            catalog = Mock()
            catalog.list_actuators.return_value = []
            catalog.list_nutrients.return_value = []
            catalog.list_sensors.return_value = []
            options = {"nutrient_repository": catalog} if component == "automation" else {"sensor_repository": catalog}
            view = view_type(None, embed=True, service=service, actuator_repository=catalog, **options)
            self.addCleanup(view.deleteLater)
            yield module, view, component, getattr(service, reader), rule

    def assert_private_absent(self, *values):
        public = repr(values)
        for private in ("SELECT", "private@example.invalid", "synthetic-private"):
            self.assertNotIn(private, public)

    def wait_until(self, predicate):
        end = monotonic() + 3
        while not predicate() and monotonic() < end:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def assert_failed_list(self, view, component):
        self.assertEqual(view.rules, [])
        self.assertEqual(view.rules_layout.count(), 1)
        self.assertIsInstance(view.rules_layout.itemAt(0).widget(), EmptyStateCard)
        self.assertIn("no disponibles", view.rules_layout.itemAt(0).widget().title_label.text())
        self.assertFalse(view.notice.isHidden())
        self.assertTrue(view.refresh_button.isEnabled())
        self.assertEqual(view.refresh_button.text(), "Actualizar")
        if component == "automation":
            self.assertIsNone(view._last_refresh)
            self.assertEqual(view.total_stat.value_label.text(), "—")
            self.assertEqual(view.enabled_stat.value_label.text(), "—")
            self.assertEqual(view.next_stat.value_label.text(), "No disponible")

    def test_sync_failure_clears_stale_rules_and_recovers_as_normal_empty(self):
        for module, view, component, query, rule in self.variants():
            with self.subTest(component=component):
                query.side_effect = RuntimeError(DIAGNOSTIC)
                with self.assertLogs(rule_errors.LOGGER, level="ERROR") as logs:
                    view.refresh()
                self.assert_failed_list(view, component)
                self.assert_private_absent(logs.output, view.notice.text())
                self.assertTrue(all(not record.exc_info for record in logs.records))
                query.side_effect = None
                query.return_value = []
                view.refresh()
                self.assertTrue(view.notice.isHidden())
                self.assertIn("Aún no", view.rules_layout.itemAt(0).widget().title_label.text())
                if component == "automation":
                    self.assertEqual(view.total_stat.value_label.text(), "0")
                    self.assertIsNotNone(view._last_refresh)

    def test_async_failure_is_real_queued_and_not_successful_empty(self):
        for module, view, component, query, rule in self.variants():
            query.side_effect = ValueError(DIAGNOSTIC)
            with self.assertLogs(rule_errors.LOGGER, level="ERROR") as logs:
                view.refresh_async()
                self.assertFalse(view.refresh_button.isEnabled())
                self.wait_until(lambda: not view._reader.running)
            self.assert_failed_list(view, component)
            self.assert_private_absent(logs.output, view.notice.text())

    def test_partial_render_failure_discards_partial_cards_and_counters(self):
        for module, view, component, query, rule in self.variants():
            bad = dict(rule)
            if component == "automation":
                bad.update(schedule_type="weekdays", weekdays=[99])
            else:
                bad["threshold_value"] = DIAGNOSTIC
            with self.assertLogs(rule_errors.LOGGER, level="ERROR") as logs:
                view._loaded_rules([rule, bad])
            self.assert_failed_list(view, component)
            self.assert_private_absent(logs.output)

    def test_failed_automation_refresh_is_not_cached_for_navigation(self):
        for module, view, component, query, rule in self.variants():
            if component != "automation":
                continue
            with self.assertLogs(rule_errors.LOGGER, level="ERROR"):
                view._failed_rules(RuntimeError(DIAGNOSTIC))
            with patch.object(view, "refresh_async") as refresh:
                view.refresh_if_needed()
                refresh.assert_called_once()

    def test_public_allowlists_and_conflict_types_never_trust_arbitrary_message(self):
        for component, known in (("automation", rule_errors.AUTOMATION_ERRORS), ("smart_rules", rule_errors.SMART_ERRORS)):
            for text in known:
                self.assertEqual(rule_errors.public_rule_error(ValueError(text), component, "edit"), text)
            self.assert_private_absent(rule_errors.public_rule_error(ValueError(DIAGNOSTIC), component, "edit"))
            self.assertIn("confirmar", rule_errors.public_rule_error(RuntimeError(next(iter(known))), component, "edit"))
        conflict = rule_errors.public_rule_error(SmartRuleConflictError(DIAGNOSTIC), "smart_rules", "edit")
        self.assertIn("Actualiza", conflict)
        self.assert_private_absent(conflict, rule_errors.public_rule_error(SmartRuleNotFoundError(DIAGNOSTIC), "smart_rules", "delete"))

    def test_create_edit_toggle_duplicate_failures_never_retry_or_refresh_success(self):
        for module, view, component, query, rule in self.variants():
            actions = [
                ("create_rule", "create_automation" if component == "automation" else "create_rule", None),
                ("edit_rule", "update_automation" if component == "automation" else "update_rule", rule),
                ("toggle_rule", "set_enabled", rule),
            ]
            if component == "automation":
                actions.append(("duplicate_rule", "duplicate", rule))
            for action, service_method, argument in actions:
                with self.subTest(component=component, action=action):
                    target = getattr(view.service, service_method)
                    target.reset_mock()
                    target.side_effect = ValueError(DIAGNOSTIC)
                    with patch.object(view, "_dialog_data", return_value={"name": "Regla"}), \
                         patch.object(view, "refresh") as refresh, patch.object(module, "exec_message_box") as box, \
                         self.assertLogs(rule_errors.LOGGER, level="ERROR") as logs:
                        getattr(view, action)(argument) if argument else getattr(view, action)()
                    target.assert_called_once()
                    refresh.assert_not_called()
                    self.assert_private_absent(logs.output, box.call_args)
                    self.assertIn("confirmar", box.call_args.args[2])

    def test_delete_cancel_is_read_only_and_confirmed_failure_does_not_retry(self):
        for module, view, component, query, rule in self.variants():
            with patch.object(module, "exec_message_box", return_value=module.QMessageBox.No):
                view.delete_rule(rule)
            view.service.delete.assert_not_called()
            view.service.delete.side_effect = RuntimeError(DIAGNOSTIC)
            with patch.object(module, "exec_message_box", side_effect=[module.QMessageBox.Yes, None]) as box, \
                 patch.object(view, "refresh") as refresh, self.assertLogs(rule_errors.LOGGER, level="ERROR") as logs:
                view.delete_rule(rule)
            view.service.delete.assert_called_once()
            refresh.assert_not_called()
            self.assert_private_absent(box.call_args_list, logs.output)

    def test_success_keeps_expected_version_and_single_mutation_followed_by_refresh(self):
        for module, view, component, query, rule in self.variants():
            with patch.object(view, "_dialog_data", return_value={"name": "Nueva regla"}), \
                 patch.object(view, "refresh") as refresh:
                view.edit_rule(rule)
                view.toggle_rule(rule)
                view.create_rule()
            self.assertEqual(refresh.call_count, 3)
            if component == "smart_rules":
                view.service.update_rule.assert_called_once_with(rule["rule_uuid"], expected_version=rule["version"], name="Nueva regla")
                view.service.set_enabled.assert_called_once_with(rule["rule_uuid"], not rule["is_enabled"], expected_version=rule["version"])
            else:
                view.service.update_automation.assert_called_once_with(rule["rule_uuid"], name="Nueva regla")
                view.service.set_enabled.assert_called_once_with(rule["rule_uuid"], not rule["is_enabled"])

    def test_dialog_exec_or_definition_failure_always_releases_editor(self):
        for module, view, component, query, rule in self.variants():
            dialog_name = "AutomationDialog" if component == "automation" else "SmartRuleDialog"
            for fail_at in ("exec_", "definition"):
                dialog = Mock()
                dialog.exec_.return_value = QDialog.Accepted
                getattr(dialog, fail_at).side_effect = RuntimeError(DIAGNOSTIC)
                with patch.object(module, dialog_name, return_value=dialog), \
                     patch.object(module, "exec_message_box") as box, self.assertLogs(rule_errors.LOGGER, level="ERROR") as logs:
                    view.create_rule()
                dialog.deleteLater.assert_called_once()
                self.assert_private_absent(box.call_args, logs.output)
            target = view.service.create_automation if component == "automation" else view.service.create_rule
            target.assert_not_called()

    def test_catalog_failure_cannot_create_rule_or_show_private_error(self):
        for module, view, component, query, rule in self.variants():
            view.actuator_repository.list_actuators.side_effect = RuntimeError(DIAGNOSTIC)
            with patch.object(module, "exec_message_box") as box, self.assertLogs(rule_errors.LOGGER, level="ERROR") as logs:
                view.create_rule()
            target = view.service.create_automation if component == "automation" else view.service.create_rule
            target.assert_not_called()
            self.assert_private_absent(box.call_args, logs.output)

    def test_history_read_or_render_failure_is_bounded_and_closes_partial_dialog(self):
        for module, view, component, query, rule in self.variants():
            if component != "automation":
                continue
            view.service.list_history.side_effect = RuntimeError(DIAGNOSTIC)
            with patch.object(module, "exec_message_box") as box, self.assertLogs(rule_errors.LOGGER, level="ERROR") as logs:
                view.show_history(rule)
            self.assertIsNone(view._history_dialog)
            self.assert_private_absent(box.call_args, logs.output)
            view.service.list_history.side_effect = None
            view.service.list_history.return_value = [{}]
            with patch.object(module.QDialog, "exec_") as execute, patch.object(module, "exec_message_box") as box, \
                 self.assertLogs(rule_errors.LOGGER, level="ERROR") as logs:
                view.show_history(rule)
            execute.assert_not_called()
            self.assertIsNone(view._history_dialog)
            self.assert_private_absent(box.call_args, logs.output)
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.assertEqual(view.findChildren(QDialog), [])

    def test_history_keeps_dispatched_separate_from_execution_and_hides_error_message(self):
        for module, view, component, query, rule in self.variants():
            if component != "automation":
                continue
            view.service.list_history.return_value = [{
                "scheduled_for": datetime(2026, 10, 11), "rule_name": "Ventilar",
                "action_key": "set_state", "actuator_key": "fan", "target_state": 1,
                "status_key": "dispatched", "error_message": DIAGNOSTIC,
            }]
            observed = []
            def inspect(dialog):
                table = dialog.findChild(QTableWidget)
                observed.append((table.item(0, 3).text(), table.item(0, 3).toolTip()))
            with patch.object(module.QDialog, "exec_", inspect):
                view.show_history()
            self.assertEqual(observed[0][0], "Orden enviada al equipo")
            self.assertIn("no significa ejecución confirmada", observed[0][1])
            self.assert_private_absent(observed)
            view.service.list_history.assert_called_once_with(rule_uuid=None, limit=200)

    def test_automation_date_validation_contains_arbitrary_errors_and_preserves_dst_message(self):
        dialog = automation.AutomationDialog(None, [{"name": "Ventilador", "actuator_type": "fan", "actuator_key": "fan"}], [])
        self.addCleanup(dialog.deleteLater)
        dialog.name.setText("Ventilar")
        for error, expected in ((RuntimeError(DIAGNOSTIC), "No fue posible validar"), (ValueError(rule_errors.DST_ERROR), rule_errors.DST_ERROR)):
            with patch.object(dialog, "_once_at_utc", side_effect=error), patch.object(dialog, "accept") as accept, \
                 self.assertLogs(rule_errors.LOGGER, level="ERROR") as logs:
                dialog._validate_and_accept()
            accept.assert_not_called()
            self.assertIn(expected, dialog.validation_message.text())
            self.assert_private_absent(dialog.validation_message.text(), logs.output)


if __name__ == "__main__":
    unittest.main()
