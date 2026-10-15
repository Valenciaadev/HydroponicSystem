"""Rule dialogs cannot submit old UI intent under a different session/page epoch."""
import unittest
from datetime import timedelta
from time import monotonic
from unittest.mock import Mock, patch

from PyQt5.QtCore import QCoreApplication, QEvent, QSize, QTimer, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog, QMessageBox, QPushButton, QWidget

from tests.test_visual_review import RULES, build_home, wait_for_home_reads
from tests.test_smart_rule_view import _rule, SENSORS, ACTUATORS
from views import automation_view as automation, smart_rule_view as smart
from views.rule_errors import RuleInteractionExpired, public_rule_error
from views.ui_components import HydroBoxMessageDialog


DIAGNOSTIC = "SELECT private_field; private@example.invalid; password=synthetic-private"


class RuleModalLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.parent = QWidget()
        self.parent.current_id = 7
        self.parent.get_authenticated_user_id = lambda: self.parent.current_id
        self.views = []
        self.callback_errors = []

    def tearDown(self):
        for view in self.views:
            view.close()
            self.wait(lambda: not view._reader.running)
            view.deleteLater()
        self.parent.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.app.processEvents()
        self.assertEqual(self.callback_errors, [])

    def schedule(self, action):
        def guarded():
            try:
                action()
            except BaseException as error:
                self.callback_errors.append(error)
                dialog = self.app.activeModalWidget()
                if dialog is not None:
                    dialog.reject()
        QTimer.singleShot(0, guarded)

    def wait(self, predicate):
        deadline = monotonic() + 3
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def variants(self, *, defer=False):
        for module, cls, method, rule, editor in (
            (automation, automation.AutomationView, "list_automations",
             {**RULES[0], "time_of_day": timedelta(hours=8), "timezone_name": "UTC"}, "AutomationDialog"),
            (smart, smart.SmartRuleView, "list_rules", _rule(), "SmartRuleDialog"),
        ):
            self.parent.current_id = 7
            service, catalog = Mock(), Mock()
            getattr(service, method).return_value = [rule]
            catalog.list_actuators.return_value = ACTUATORS
            catalog.list_sensors.return_value = SENSORS
            catalog.list_nutrients.return_value = [{"nutrient_key": "flora_grow", "name": "Grow"}]
            options = {"nutrient_repository": catalog} if module is automation else {"sensor_repository": catalog}
            view = cls(self.parent, embed=True, service=service, actuator_repository=catalog,
                       defer_load=defer, **options)
            self.views.append(view)
            view.show()
            self.wait(lambda: not view._reader.running)
            with self.subTest(component=module.__name__):
                yield module, view, rule, editor

    def assert_no_writes(self, view):
        for name in ("create_automation", "create_rule", "update_automation", "update_rule", "set_enabled", "duplicate", "delete"):
            getattr(view.service, name).assert_not_called()

    def assert_clean(self, view):
        self.assertIsNone(view._active_rule_dialog)
        self.assertIsNone(view._interaction_context)
        self.assertFalse(view._mutation_active)
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.assertEqual(view.findChildren(QDialog), [])

    def test_real_create_button_click_opens_editor_without_unhandled_slot_error(self):
        for deferred in (False, True):
            for module, view, rule, editor in self.variants(defer=deferred):
                button = next(button for button in view.findChildren(QPushButton)
                              if button.text() in ("Nueva automatización", "Nueva regla"))
                with patch("sys.excepthook") as unhandled, patch.object(
                    view, "_dialog_data", return_value=None
                ) as dialog_data:
                    QTest.mouseClick(button, Qt.LeftButton)
                    self.app.processEvents()
                    self.assertEqual(unhandled.call_count, 0)
                    dialog_data.assert_called_once_with()
                self.assert_no_writes(view)
                self.assert_clean(view)

    def test_delete_confirmation_session_switch_cannot_send_old_write(self):
        for module, view, rule, editor in self.variants():
            def confirm(*args, **kwargs):
                self.parent.current_id = 8
                return QMessageBox.Yes
            with patch.object(module, "exec_message_box", side_effect=confirm), self.assertLogs("hydrobox", level="ERROR"):
                view.delete_rule(rule)
            self.assert_no_writes(view)
            self.assertIn("No se envió", view.notice.text())
            self.assert_clean(view)

    def test_create_and_edit_reject_accepted_dialog_from_other_session(self):
        for module, view, rule, editor in self.variants():
            for action in ("create_rule", "edit_rule"):
                self.parent.current_id = 7
                view.refresh()
                def accept(dialog):
                    self.parent.current_id = 8
                    return QDialog.Accepted
                with patch.object(module.QDialog, "exec_", accept), self.assertLogs("hydrobox", level="ERROR"):
                    getattr(view, action)(rule) if action == "edit_rule" else view.create_rule()
                self.assert_no_writes(view)
                self.assert_clean(view)

    def test_session_changes_inside_definition_are_checked_again_before_service(self):
        for module, view, rule, editor in self.variants():
            dialog = Mock()
            dialog.exec_.return_value = QDialog.Accepted
            def definition(owner):
                self.assertEqual(owner, 7)
                self.parent.current_id = 8
                return {"name": "Intento viejo", "created_by_user_id": owner}
            dialog.definition.side_effect = definition
            with patch.object(module, editor, return_value=dialog), self.assertLogs("hydrobox", level="ERROR"):
                view.create_rule()
            self.assert_no_writes(view)
            dialog.deleteLater.assert_called_once()
            self.assert_clean(view)

    def test_hide_reopen_same_user_still_invalidates_old_modal_epoch(self):
        for module, view, rule, editor in self.variants():
            def confirm(*args, **kwargs):
                view.hide()
                view.show()
                return QMessageBox.Yes
            with patch.object(module, "exec_message_box", side_effect=confirm), self.assertLogs("hydrobox", level="ERROR"):
                view.delete_rule(rule)
            self.assert_no_writes(view)
            self.assert_clean(view)

    def test_stale_card_cannot_toggle_or_duplicate_after_session_changed(self):
        for module, view, rule, editor in self.variants():
            self.parent.current_id = 8
            with self.assertLogs("hydrobox", level="ERROR"):
                view.toggle_rule(rule)
                if module is automation:
                    view.duplicate_rule(rule)
            self.assert_no_writes(view)
            self.assert_clean(view)

    def test_failed_identity_provider_before_write_is_fail_closed_and_public(self):
        for module, view, rule, editor in self.variants():
            with patch.object(self.parent, "get_authenticated_user_id", side_effect=RuntimeError(DIAGNOSTIC)), \
                 self.assertLogs("hydrobox", level="ERROR") as logs:
                view.toggle_rule(rule)
            self.assert_no_writes(view)
            self.assertNotIn("SELECT", repr(logs.output))
            self.assertNotIn("private", view.notice.text())

    def test_failed_identity_provider_after_confirmation_prevents_delete(self):
        for module, view, rule, editor in self.variants():
            def confirm(*args, **kwargs):
                self.parent.get_authenticated_user_id = Mock(side_effect=RuntimeError(DIAGNOSTIC))
                return QMessageBox.Yes
            with patch.object(module, "exec_message_box", side_effect=confirm), self.assertLogs("hydrobox", level="ERROR"):
                view.delete_rule(rule)
            self.assert_no_writes(view)
            self.parent.get_authenticated_user_id = lambda: self.parent.current_id

    def test_valid_edit_keeps_captured_creator_and_expected_version_single_write(self):
        for module, view, rule, editor in self.variants():
            def accept(dialog):
                self.assertIs(view._active_rule_dialog, dialog)
                return QDialog.Accepted
            with patch.object(module.QDialog, "exec_", accept):
                view.edit_rule(rule)
            target = view.service.update_automation if module is automation else view.service.update_rule
            target.assert_called_once()
            self.assertEqual(target.call_args.kwargs["created_by_user_id"], 7)
            self.assertEqual(target.call_args.args[0], rule["rule_uuid"])
            if module is smart:
                self.assertEqual(target.call_args.kwargs["expected_version"], rule["version"])
            self.assert_clean(view)

    def test_real_editor_exec_is_rejected_on_page_hide_and_does_not_write(self):
        for module, view, rule, editor in self.variants():
            observed = []
            def close_page():
                dialog = self.app.activeModalWidget()
                observed.append(dialog is view._active_rule_dialog)
                view.hide()
            self.schedule(close_page)
            view.create_rule()
            self.assertEqual(observed, [True])
            self.assert_no_writes(view)
            self.assert_clean(view)

    def test_real_confirmation_is_owned_and_rejected_on_page_hide(self):
        for module, view, rule, editor in self.variants():
            observed = []
            def close_page():
                dialog = self.app.activeModalWidget()
                observed.append(isinstance(dialog, HydroBoxMessageDialog) and dialog is view._active_rule_dialog)
                view.hide()
            self.schedule(close_page)
            view.delete_rule(rule)
            self.assertEqual(observed, [True])
            self.assert_no_writes(view)
            self.assert_clean(view)

    def test_deferred_expired_context_message_survives_automatic_post_interaction_read(self):
        for module, view, rule, editor in self.variants(defer=True):
            query = view.service.list_automations if module is automation else view.service.list_rules
            query.reset_mock()
            def confirm(*args, **kwargs):
                self.parent.current_id = 8
                return QMessageBox.Yes
            with patch.object(module, "exec_message_box", side_effect=confirm), self.assertLogs("hydrobox", level="ERROR"):
                view.delete_rule(rule)
            query.assert_not_called()
            self.assertEqual(view._read_status, "idle")
            self.assertIn("No se envió", view.notice.text())
            view.refresh_button.click()
            self.wait(lambda: not view._reader.running)
            query.assert_called_once()
            self.assert_no_writes(view)

    def test_partial_editor_construction_is_detached_without_destroying_existing_dialogs(self):
        for module, view, rule, editor in self.variants():
            kept = QDialog(view)
            class Broken(QDialog):
                def __init__(self, parent, *args):
                    super().__init__(parent)
                    raise RuntimeError(DIAGNOSTIC)
            with patch.object(module, editor, Broken), patch.object(module, "exec_message_box"), \
                 self.assertLogs("hydrobox", level="ERROR") as logs:
                view.create_rule()
            self.assert_no_writes(view)
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.assertEqual(view.findChildren(QDialog), [kept])
            self.assertNotIn("SELECT", repr(logs.output))
            kept.deleteLater()

    def test_exec_or_definition_error_still_cleans_and_reject_failure_cannot_skip_delete(self):
        for module, view, rule, editor in self.variants():
            for fail_at in ("exec_", "definition"):
                dialog = Mock()
                dialog.exec_.return_value = QDialog.Accepted
                getattr(dialog, fail_at).side_effect = RuntimeError(DIAGNOSTIC)
                dialog.reject.side_effect = RuntimeError(DIAGNOSTIC)
                with patch.object(module, editor, return_value=dialog), patch.object(module, "exec_message_box"), \
                     self.assertLogs("hydrobox", level="WARNING") as logs:
                    view.create_rule()
                dialog.deleteLater.assert_called_once()
                self.assertNotIn("SELECT", repr(logs.output))
                self.assert_no_writes(view)
                self.assert_clean(view)

    def test_history_discards_rows_when_session_changes_during_query(self):
        for module, view, rule, editor in self.variants():
            if module is not automation:
                continue
            def rows(**kwargs):
                self.parent.current_id = 8
                return []
            view.service.list_history.side_effect = rows
            with patch.object(module.QDialog, "exec_") as execute, self.assertLogs("hydrobox", level="ERROR"):
                view.show_history()
            execute.assert_not_called()
            self.assertIsNone(view._history_dialog)
            self.assert_clean(view)

    def test_history_modal_blocks_other_interactions_and_closes_with_page(self):
        for module, view, rule, editor in self.variants():
            if module is not automation:
                continue
            view.service.list_history.return_value = []
            def close_page():
                self.assertIs(view._history_dialog, view._active_rule_dialog)
                view.show_history()
                view.toggle_rule(rule)
                view.create_rule()
                view.hide()
            self.schedule(close_page)
            view.show_history()
            view.service.list_history.assert_called_once()
            self.assert_no_writes(view)
            self.assertIsNone(view._history_dialog)
            self.assert_clean(view)

    def test_editor_blocks_reentrant_editor_and_history(self):
        for module, view, rule, editor in self.variants():
            def inspect(dialog):
                view.create_rule()
                view.delete_rule(rule)
                if module is automation:
                    view.show_history()
                return QDialog.Rejected
            with patch.object(module.QDialog, "exec_", inspect), patch.object(module, editor, wraps=getattr(module, editor)) as factory:
                view.create_rule()
            factory.assert_called_once()
            view.service.list_history.assert_not_called()
            self.assert_no_writes(view)
            self.assert_clean(view)

    def test_confirmation_exec_failure_detaches_observer_and_uses_safe_error(self):
        for module, view, rule, editor in self.variants():
            def inspect(box):
                self.assertIs(view._active_rule_dialog, box)
                raise RuntimeError(DIAGNOSTIC)
            with patch.object(HydroBoxMessageDialog, "exec_", inspect), patch.object(view, "_error") as error:
                view.delete_rule(rule)
            error.assert_called_once()
            self.assert_no_writes(view)
            self.assert_clean(view)

    def test_actual_home_close_rejects_editor_even_if_other_cleanup_fails(self):
        with build_home(QSize(1536, 864)) as home:
            home.change_view(6)
            wait_for_home_reads(home)
            view = home.automation_widget
            def close_home():
                self.assertIsNotNone(view._active_rule_dialog)
                home.close()
            with patch.object(view.nutrient_repository, "list_nutrients", return_value=[]), \
                 patch.object(view.service, "create_automation") as create, \
                 patch.object(home.sensor_widget, "stop_reads", side_effect=RuntimeError(DIAGNOSTIC)), \
                 self.assertLogs("hydrobox", level="WARNING") as logs:
                self.schedule(close_home)
                view.create_rule()
            create.assert_not_called()
            self.assertIsNone(view._active_rule_dialog)
            self.assertFalse(view._accept_reads)
            self.assertNotIn("SELECT", repr(logs.output))

    def test_expired_error_is_fixed_even_if_exception_message_contains_diagnostics(self):
        text = public_rule_error(RuleInteractionExpired(DIAGNOSTIC), "automation", "history")
        self.assertIn("No se envió", text)
        self.assertNotIn("SELECT", text)
        self.assertNotIn("private", text)


if __name__ == "__main__":
    unittest.main()
