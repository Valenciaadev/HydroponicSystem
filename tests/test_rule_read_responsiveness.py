"""PERF-01: single-flight, session-owned reads for both rule lists."""
import unittest
from threading import Event, get_ident
from time import monotonic
from unittest.mock import Mock, patch

from PyQt5.QtCore import QSize, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog, QLineEdit, QMessageBox, QWidget

from tests.test_smart_rule_view import _rule
from tests.test_visual_review import RULES, build_home, wait_for_home_reads
from views.automation_view import AutomationView
from views.smart_rule_view import SmartRuleView


DIAGNOSTIC = "SELECT private_field; password=synthetic-private"


class RuleReadResponsivenessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.parent = QWidget()
        self.parent.current_id = 7
        self.parent.get_authenticated_user_id = lambda: self.parent.current_id
        self.views, self.releases = [], []

    def tearDown(self):
        for release in self.releases:
            release.set()
        for view in self.views:
            view.close()
            self.wait(lambda: not view._reader.running and not view._rule_writer.running)
            view.deleteLater()
        self.parent.deleteLater()
        self.app.processEvents()

    def wait(self, predicate):
        deadline = monotonic() + 3
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def variants(self, *, show=True, defer=True):
        for cls, method, rule in ((AutomationView, "list_automations", dict(RULES[0])),
                                  (SmartRuleView, "list_rules", _rule())):
            self.parent.current_id = 7
            service = Mock()
            query = getattr(service, method)
            query.return_value = [rule]
            view = cls(self.parent, embed=True, service=service, defer_load=defer)
            self.views.append(view)
            if show:
                view.show()
                self.wait(lambda: not view._reader.running)
            with self.subTest(view=cls.__name__):
                yield view, query, rule

    def delayed(self, value, *, fail=False):
        entered, release = Event(), Event()
        self.releases.append(release)
        def read():
            entered.set()
            if not release.wait(2):
                raise TimeoutError("fixture release missing")
            if fail:
                raise RuntimeError(DIAGNOSTIC)
            return value
        return read, entered, release

    def test_lazy_constructor_and_hidden_refresh_do_not_query_or_fabricate_zero(self):
        for view, query, rule in self.variants(show=False):
            query.assert_not_called()
            view.refresh_async()
            query.assert_not_called()
            self.assertEqual(view.rules, [])
            if isinstance(view, AutomationView):
                self.assertEqual(view.total_stat.value_label.text(), "—")
                self.assertIsNone(view._last_refresh)

    def test_blocked_read_keeps_ui_alive_and_applies_only_on_ui_thread(self):
        for view, query, rule in self.variants(show=False):
            read, entered, release = self.delayed([rule])
            workers, applied, caller = [], [], get_ident()
            def operation():
                workers.append(get_ident())
                return read()
            query.side_effect = operation
            original = view._render_rules
            view._render_rules = lambda rows: (applied.append(get_ident()), original(rows))
            view.show()
            self.assertTrue(entered.wait(1))
            ticks = []
            QTimer.singleShot(0, lambda: ticks.append((get_ident(), not release.is_set())))
            self.wait(lambda: bool(ticks))
            self.assertEqual(ticks, [(caller, True)])
            self.assertEqual(view.rules, [])
            self.assertFalse(view.refresh_button.isEnabled())
            release.set()
            self.wait(lambda: not view._reader.running)
            self.assertNotEqual(workers[0], caller)
            self.assertEqual(applied, [caller])
            self.assertEqual(view.rules, [rule])

    def test_repeated_refresh_coalesces_one_latest_read_without_sql_overlap(self):
        for view, query, rule in self.variants():
            read, entered, release = self.delayed([{**rule, "name": "Obsoleta"}])
            query.reset_mock()
            query.side_effect = read
            view.refresh_async()
            self.assertTrue(entered.wait(1))
            for _ in range(6):
                view.refresh_async()
            self.assertEqual(query.call_count, 1)
            self.assertEqual(view.rules, [])
            query.side_effect = None
            query.return_value = [{**rule, "name": "Vigente"}]
            release.set()
            self.wait(lambda: not view._reader.running)
            self.assertEqual(query.call_count, 2)
            self.assertEqual(view.rules[0]["name"], "Vigente")

    def test_hide_drops_late_success_and_discards_cached_cards(self):
        for view, query, rule in self.variants():
            read, entered, release = self.delayed([rule])
            query.side_effect = read
            view.refresh_async()
            self.assertTrue(entered.wait(1))
            view.hide()
            self.assertEqual(view.rules, [])
            release.set()
            self.wait(lambda: not view._reader.running)
            self.assertEqual(view.rules, [])
            self.assertEqual(view._read_status, "idle")
            if isinstance(view, AutomationView):
                self.assertIsNone(view._last_refresh)

    def test_hide_drops_late_error_without_replacing_idle_with_failure(self):
        for view, query, rule in self.variants():
            read, entered, release = self.delayed([], fail=True)
            query.side_effect = read
            view.refresh_async()
            self.assertTrue(entered.wait(1))
            view.hide()
            release.set()
            self.wait(lambda: not view._reader.running)
            self.assertEqual(view._read_status, "idle")
            self.assertTrue(view.notice.isHidden())

    def test_reopen_during_old_read_waits_then_loads_new_session_once(self):
        for view, query, rule in self.variants():
            read, entered, release = self.delayed([{**rule, "name": "Sesión vieja"}])
            query.reset_mock()
            query.side_effect = read
            view.refresh_async()
            self.assertTrue(entered.wait(1))
            view.hide()
            self.parent.current_id = 8
            query.side_effect = None
            query.return_value = [{**rule, "name": "Sesión nueva"}]
            view.show()
            self.assertEqual(query.call_count, 1)
            release.set()
            self.wait(lambda: not view._reader.running)
            self.assertEqual(query.call_count, 2)
            self.assertEqual(view.rules[0]["name"], "Sesión nueva")

    def test_session_change_drops_late_success_and_can_retry_explicitly(self):
        for view, query, rule in self.variants():
            read, entered, release = self.delayed([rule])
            query.side_effect = read
            view.refresh_async()
            self.assertTrue(entered.wait(1))
            self.parent.current_id = None
            release.set()
            self.wait(lambda: not view._reader.running)
            self.assertEqual(view.rules, [])
            self.assertEqual(view._read_status, "idle")
            self.parent.current_id = 8
            query.side_effect = None
            view.refresh_button.click()
            self.wait(lambda: not view._reader.running)
            self.assertEqual(view.rules, [rule])

    def test_sync_compatibility_invalidates_inflight_delivery_without_aborting_sql(self):
        for view, query, rule in self.variants(defer=False):
            read, entered, release = self.delayed([{**rule, "name": "Vieja"}])
            query.side_effect = read
            view.refresh_async()
            self.assertTrue(entered.wait(1))
            query.side_effect = None
            query.return_value = [{**rule, "name": "Sync"}]
            view.refresh()
            self.assertTrue(view._reader.running)
            release.set()
            self.wait(lambda: not view._reader.running)
            self.assertEqual(view.rules[0]["name"], "Sync")

    def test_read_failure_is_not_empty_and_retry_recovers(self):
        for view, query, rule in self.variants():
            query.side_effect = RuntimeError(DIAGNOSTIC)
            with self.assertLogs("hydrobox", level="ERROR") as logs:
                view.refresh_async()
                self.wait(lambda: not view._reader.running)
            self.assertEqual(view._read_status, "error")
            self.assertEqual(view.rules, [])
            self.assertIn("no disponibles", view.rules_layout.itemAt(0).widget().title_label.text())
            self.assertNotIn("SELECT", repr(logs.output))
            query.side_effect = None
            query.return_value = []
            view.refresh_button.click()
            self.wait(lambda: not view._reader.running)
            self.assertEqual(view._read_status, "ready")
            self.assertIn("Aún no", view.rules_layout.itemAt(0).widget().title_label.text())

    def test_bad_render_clears_partial_cards_and_unknown_counts_then_recovers(self):
        for view, query, rule in self.variants():
            query.return_value = [rule, {}]
            with self.assertLogs("hydrobox", level="ERROR"):
                view.refresh_async()
                self.wait(lambda: not view._reader.running)
            self.assertEqual(view.rules, [])
            self.assertEqual(view.rules_layout.count(), 1)
            self.assertEqual(view._read_status, "error")
            query.return_value = [rule]
            view.refresh_async()
            self.wait(lambda: not view._reader.running)
            self.assertEqual(view.rules, [rule])

    def test_missing_list_is_error_not_normal_empty(self):
        for view, query, rule in self.variants():
            query.return_value = None
            with self.assertLogs("hydrobox", level="ERROR"):
                view.refresh_async()
                self.wait(lambda: not view._reader.running)
            self.assertEqual(view._read_status, "error")
            self.assertEqual(view.rules, [])
            self.assertIn("no disponibles", view.rules_layout.itemAt(0).widget().title_label.text())

    def test_cancelled_delete_rereads_list_but_never_deletes(self):
        for view, query, rule in self.variants():
            query.reset_mock()
            module = "views.automation_view" if isinstance(view, AutomationView) else "views.smart_rule_view"
            with patch(module + ".exec_message_box", return_value=0):
                view.delete_rule(rule)
            self.wait(lambda: not view._reader.running)
            view.service.delete.assert_not_called()
            query.assert_called_once()
            self.assertEqual(view.rules, [rule])

    def test_post_mutation_refresh_invalidates_pre_mutation_read_and_stays_async(self):
        for view, query, rule in self.variants():
            read, entered, release = self.delayed([rule])
            query.reset_mock()
            query.side_effect = read
            view.refresh_async()
            self.assertTrue(entered.wait(1))
            query.side_effect = None
            query.return_value = [{**rule, "is_enabled": True}]
            view.toggle_rule(rule)
            self.wait(lambda: view.service.set_enabled.call_count == 1 and not view._rule_writer.running)
            view.service.set_enabled.assert_called_once()
            self.assertEqual(query.call_count, 1)
            self.assertEqual(view.rules, [])
            release.set()
            self.wait(lambda: not view._reader.running and not view._rule_write_pending)
            self.assertEqual(query.call_count, 2)
            self.assertTrue(view.rules[0]["is_enabled"])

    def test_failed_post_mutation_read_does_not_retry_the_write(self):
        for view, query, rule in self.variants():
            query.side_effect = RuntimeError(DIAGNOSTIC)
            with self.assertLogs("hydrobox", level="ERROR"):
                view.toggle_rule(rule)
                self.wait(lambda: not view._rule_writer.running and not view._reader.running
                          and not view._rule_write_pending)
            view.service.set_enabled.assert_called_once()
            self.assertEqual(view._read_status, "error")
            query.side_effect = None
            view.refresh_button.click()
            self.wait(lambda: not view._reader.running)
            view.service.set_enabled.assert_called_once()

    def test_failed_mutation_discards_old_read_even_in_nested_error_loop(self):
        # The standalone path retains synchronous mutation/modal semantics.
        for view, query, rule in self.variants(defer=False):
            read, entered, release = self.delayed([rule])
            query.side_effect = read
            view.refresh_async()
            self.assertTrue(entered.wait(1))
            view.service.delete.side_effect = RuntimeError(DIAGNOSTIC)
            def show_error(*args):
                release.set()
                self.wait(lambda: not view._reader.running)
                self.assertEqual(view.rules, [])
                self.assertTrue(view._mutation_active)
            with patch.object(view, "_error", side_effect=show_error), \
                 patch.object(view, "_run_rule_confirmation", return_value=QMessageBox.Yes):
                view.delete_rule(rule)
            view.service.delete.assert_called_once()
            self.assertEqual(view.rules, [])
            self.assertFalse(view._mutation_active)

    def test_mutation_reentry_is_blocked_and_nested_refresh_waits_for_write_exit(self):
        for view, query, rule in self.variants(defer=False):
            query.reset_mock()
            def write(*args, **kwargs):
                view.delete_rule(rule)
                view.refresh_async()
                QTest.qWait(20)
                query.assert_not_called()
            view.service.delete.side_effect = write
            with patch.object(view, "_run_rule_confirmation", return_value=QMessageBox.Yes):
                view.delete_rule(rule)
            self.wait(lambda: not view._reader.running)
            query.assert_called_once()
            view.service.delete.assert_called_once()
            self.assertFalse(view._mutation_active)

    def test_session_provider_failure_never_starts_query_or_escapes_qt(self):
        for view, query, rule in self.variants(show=False):
            with patch.object(self.parent, "get_authenticated_user_id", side_effect=RuntimeError(DIAGNOSTIC)), \
                 self.assertLogs("hydrobox", level="ERROR"):
                view.show()
            query.assert_not_called()
            self.assertEqual(view._read_status, "error")

    def test_home_admin_is_lazy_and_navigation_starts_only_one_query(self):
        with build_home(QSize(1536, 864)) as home:
            for index, view, method in ((6, home.automation_widget, "list_automations"),
                                         (7, home.smart_rule_widget, "list_rules")):
                self.assertEqual(view._read_status, "idle")
                with patch.object(view.service, method, return_value=[]) as query:
                    home.change_view(index)
                    wait_for_home_reads(home)
                    query.assert_called_once()
                    home.change_view(0)
                    self.assertEqual(view.rules, [])
            home.close()
            self.assertFalse(home.automation_widget._accept_reads)
            self.assertFalse(home.smart_rule_widget._accept_reads)
        with build_home(QSize(1536, 864), is_admin=False) as home:
            self.assertFalse(hasattr(home, "automation_widget"))
            self.assertFalse(hasattr(home, "smart_rule_widget"))

    def test_failed_home_cleanup_is_bounded_and_other_reader_and_camera_stop(self):
        with build_home(QSize(1536, 864)) as home:
            with patch.object(home.automation_widget, "stop_reads", side_effect=RuntimeError(DIAGNOSTIC)), \
                 patch.object(home.smart_rule_widget, "stop_reads") as stop, \
                 patch.object(home.summary_widget, "release_camera") as camera, \
                 self.assertLogs("hydrobox", level="WARNING") as logs:
                home.close()
            stop.assert_called()
            camera.assert_called_once()
            self.assertNotIn("SELECT", repr(logs.output))


    def test_timer_updates_remote_rules_without_rebuilding_identical_cards(self):
        for view, query, rule in self.variants():
            card = view.rules_layout.itemAt(0).widget()
            view._auto_refresh_timer.timeout.emit()
            self.wait(lambda: not view._reader.running)
            self.assertIs(view.rules_layout.itemAt(0).widget(), card)
            view._show_notice("Resultado anterior no confirmado", error=True)
            query.return_value = [{**rule, "name": "Cambio desde otro cliente"}]
            view._auto_refresh_timer.start(20)
            self.wait(lambda: view.rules[0]["name"] == "Cambio desde otro cliente")
            view._auto_refresh_timer.stop()
            self.assertEqual(view.notice.text(), "Resultado anterior no confirmado")
            self.assertFalse(view.notice.isHidden())

    def test_slow_poll_does_not_queue_or_clear_current_rules(self):
        for view, query, rule in self.variants():
            read, entered, release = self.delayed([rule])
            query.reset_mock()
            query.side_effect = read
            view._auto_refresh_timer.timeout.emit()
            self.assertTrue(entered.wait(1))
            generation = view._read_generation
            for _ in range(10):
                view._auto_refresh_timer.timeout.emit()
            self.assertEqual(view._read_generation, generation)
            self.assertFalse(view._read_again)
            self.assertEqual(view.rules, [rule])
            self.assertTrue(view.refresh_button.isEnabled())
            release.set()
            self.wait(lambda: not view._reader.running)
            query.assert_called_once()

    def test_late_rule_editor_discards_poll_success_and_failure_and_keeps_draft(self):
        for view, query, rule in self.variants():
            for fails in (False, True):
                read, entered, release = self.delayed([], fail=fails)
                query.side_effect = read
                view._auto_refresh_timer.timeout.emit()
                self.assertTrue(entered.wait(1))
                dialog = QDialog(view)
                view._active_rule_dialog = dialog
                draft = QLineEdit("Borrador sin guardar", dialog)
                dialog.show()
                release.set()
                self.wait(lambda: not view._reader.running)
                self.assertEqual(view.rules, [rule])
                self.assertTrue(dialog.isVisible())
                self.assertEqual(draft.text(), "Borrador sin guardar")
                dialog.reject()
                view._active_rule_dialog = None
            query.reset_mock()
            view._rule_write_pending = True
            view._auto_refresh_timer.timeout.emit()
            query.assert_not_called()
            view._rule_write_pending = False

    def test_failed_rule_poll_recovers_and_hide_stops_polling(self):
        for view, query, rule in self.variants():
            query.side_effect = RuntimeError(DIAGNOSTIC)
            with self.assertLogs("hydrobox", level="ERROR"):
                view._auto_refresh_timer.timeout.emit()
                self.wait(lambda: not view._reader.running)
            self.assertEqual(view._read_status, "error")
            self.assertEqual(view.rules, [])
            query.side_effect = None
            view._auto_refresh_timer.timeout.emit()
            self.wait(lambda: not view._reader.running)
            self.assertEqual(view.rules, [rule])
            query.reset_mock()
            view.hide()
            view._auto_refresh_timer.timeout.emit()
            query.assert_not_called()
            self.assertFalse(view._auto_refresh_timer.isActive())


    def test_session_change_during_rule_poll_discards_old_snapshot(self):
        for view, query, rule in self.variants():
            read, entered, release = self.delayed([rule])
            query.side_effect = read
            view._auto_refresh_timer.timeout.emit()
            self.assertTrue(entered.wait(1))
            self.parent.current_id = 9
            release.set()
            self.wait(lambda: not view._reader.running)
            self.assertEqual(view.rules, [])
            self.assertEqual(view._read_status, "idle")
            self.assertTrue(view._auto_refresh_timer.isActive())
            query.side_effect = None
            query.return_value = [{**rule, "name": "Sesión actual"}]
            view._auto_refresh_timer.timeout.emit()
            self.wait(lambda: not view._reader.running)
            self.assertEqual(view.rules[0]["name"], "Sesión actual")


if __name__ == "__main__":
    unittest.main()
