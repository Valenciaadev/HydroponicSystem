"""Execution history: truthful async states, session/modal ownership and no writes."""
import unittest
from datetime import datetime, timedelta
from threading import Event, get_ident
from time import monotonic
from unittest.mock import Mock, patch

from PyQt5.QtCore import QCoreApplication, QEvent, QSize, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog, QTableWidget, QWidget

from tests.test_visual_review import RULES, build_home, wait_for_home_reads
from views.automation_view import AutomationView
from views.rule_history import RuleExecutionHistoryDialog


DIAGNOSTIC = "SELECT private_field; private@example.invalid; password=synthetic-private"
ROWS = [{"scheduled_for": datetime(2026, 10, 12, 12), "rule_name": "Ventilar",
         "action_key": "set_state", "actuator_key": "fan", "target_state": 1,
         "status_key": "dispatched", "error_message": DIAGNOSTIC}]


class RuleExecutionHistoryResponsivenessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.parent = QWidget()
        self.parent.current_id = 7
        self.parent.get_authenticated_user_id = lambda: self.parent.current_id
        self.views, self.timers, self.releases, self.errors = [], [], [], []
        self.service = Mock()
        self.service.list_automations.return_value = [
            {**RULES[0], "time_of_day": timedelta(hours=8), "timezone_name": "UTC"},
        ]
        self.service.list_history.return_value = ROWS

    def tearDown(self):
        for timer in self.timers:
            timer.stop()
        for release in self.releases:
            release.set()
        for view in self.views:
            view.close()
            self.wait(lambda: not view._reader.running and not view._execution_history_reader.running)
            view.deleteLater()
        self.parent.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.app.processEvents()
        self.assertEqual(self.errors, [])

    def wait(self, predicate):
        deadline = monotonic() + 3
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def stage(self, predicate, action):
        timer = QTimer(self.parent)
        self.timers.append(timer)
        deadline = monotonic() + 3
        def tick():
            try:
                if predicate():
                    timer.stop()
                    action()
                elif monotonic() >= deadline:
                    raise AssertionError("History stage timeout")
            except BaseException as error:
                timer.stop()
                self.errors.append(error)
                for release in self.releases:
                    release.set()
                dialog = self.app.activeModalWidget()
                if dialog is not None:
                    dialog.reject()
        timer.timeout.connect(tick)
        timer.start(5)

    def view(self, *, defer=True):
        view = AutomationView(self.parent, embed=True, service=self.service, defer_load=defer)
        self.views.append(view)
        view.show()
        self.wait(lambda: not view._reader.running)
        return view

    def dialog(self, view):
        return view._active_rule_dialog

    def status(self, view, state):
        dialog = self.dialog(view)
        return isinstance(dialog, RuleExecutionHistoryDialog) and dialog.read_status == state

    def blocked(self, rows, *, fail=False):
        entered, release = Event(), Event()
        self.releases.append(release)
        def query(**kwargs):
            entered.set()
            if not release.wait(3):
                raise TimeoutError("fixture release missing")
            if fail:
                raise RuntimeError(DIAGNOSTIC)
            return rows
        return query, entered, release

    def assert_no_write(self):
        for name in ("create_automation", "update_automation", "set_enabled", "delete", "duplicate"):
            getattr(self.service, name).assert_not_called()

    def test_constructor_is_lazy_and_delayed_query_keeps_qt_alive_and_renders_on_ui(self):
        view = self.view()
        self.service.list_history.assert_not_called()
        read, entered, release = self.blocked(ROWS)
        caller, workers, renderers = get_ident(), [], []
        original = RuleExecutionHistoryDialog.set_rows
        def query(**kwargs):
            workers.append(get_ident())
            return read(**kwargs)
        def render(dialog, rows):
            renderers.append(get_ident())
            return original(dialog, rows)
        self.service.list_history.side_effect = query
        def loading():
            self.assertEqual(get_ident(), caller)
            self.assertFalse(release.is_set())
            self.assertIsNone(self.dialog(view).rows)
            self.assertFalse(self.dialog(view).refresh.isEnabled())
            release.set()
            self.stage(lambda: self.status(view, "ready"), lambda: self.dialog(view).reject())
        self.stage(lambda: self.status(view, "loading") and entered.is_set(), loading)
        with patch.object(RuleExecutionHistoryDialog, "set_rows", render):
            view.show_history()
        self.assertTrue(all(worker != caller for worker in workers))
        self.assertEqual(renderers, [caller])
        self.service.list_history.assert_called_once_with(rule_uuid=None, limit=200)
        self.assert_no_write()

    def test_specific_rule_filter_is_captured_before_worker(self):
        view = self.view()
        rule = dict(self.service.list_automations.return_value[0])
        expected = rule["rule_uuid"]
        read, entered, release = self.blocked(ROWS)
        self.service.list_history.side_effect = read
        def change_external_dict():
            rule["rule_uuid"] = "changed-after-request"
            release.set()
            self.stage(lambda: self.status(view, "ready"), lambda: self.dialog(view).reject())
        self.stage(lambda: self.status(view, "loading") and entered.is_set(), change_external_dict)
        view.show_history(rule)
        self.service.list_history.assert_called_once_with(rule_uuid=expected, limit=200)

    def test_table_preserves_order_readonly_and_dispatched_is_not_ack_or_private_error(self):
        view = self.view()
        self.service.list_history.return_value = [ROWS[0], {**ROWS[0], "rule_name": "Segunda"}]
        def inspect():
            table = self.dialog(view).findChild(QTableWidget)
            self.assertEqual(table.editTriggers(), QTableWidget.NoEditTriggers)
            self.assertEqual(table.item(0, 1).text(), "Ventilar")
            self.assertEqual(table.item(1, 1).text(), "Segunda")
            self.assertEqual(table.item(0, 3).text(), "Orden enviada al equipo")
            self.assertIn("no significa ejecución confirmada", table.item(0, 3).toolTip())
            for row in range(2):
                for column in range(4):
                    self.assertNotIn("SELECT", table.item(row, column).text() + table.item(row, column).toolTip())
            self.dialog(view).reject()
        self.stage(lambda: self.status(view, "ready"), inspect)
        view.show_history()
        self.assert_no_write()

    def test_failure_is_unknown_not_empty_and_retry_recovers_with_same_filter(self):
        view = self.view()
        self.service.list_history.side_effect = RuntimeError(DIAGNOSTIC)
        rule = self.service.list_automations.return_value[0]
        def retry():
            dialog = self.dialog(view)
            self.assertIsNone(dialog.rows)
            self.assertIn("no disponible", dialog.content.itemAt(0).widget().title_label.text())
            self.assertNotIn("SELECT", dialog.notice.text())
            self.service.list_history.side_effect = None
            dialog.refresh.click()
            self.stage(lambda: self.status(view, "ready"), lambda: self.dialog(view).reject())
        self.stage(lambda: self.status(view, "error"), retry)
        with self.assertLogs("hydrobox", level="ERROR") as logs:
            view.show_history(rule)
        self.assertNotIn("SELECT", repr(logs.output))
        self.assertEqual(self.service.list_history.call_count, 2)
        self.assertTrue(all(call.kwargs == {"rule_uuid": rule["rule_uuid"], "limit": 200}
                            for call in self.service.list_history.call_args_list))

    def test_empty_is_normal_and_none_is_error_without_auto_retry(self):
        view = self.view()
        self.service.list_history.return_value = []
        def empty():
            self.assertEqual(self.dialog(view).rows, [])
            self.assertIn("Aún no", self.dialog(view).content.itemAt(0).widget().title_label.text())
            self.dialog(view).reject()
        self.stage(lambda: self.status(view, "ready"), empty)
        view.show_history()
        self.service.list_history.return_value = None
        self.service.list_history.reset_mock()
        def failed():
            QTest.qWait(25)
            self.assertEqual(self.service.list_history.call_count, 1)
            self.assertIsNone(self.dialog(view).rows)
            self.dialog(view).reject()
        self.stage(lambda: self.status(view, "error"), failed)
        with self.assertLogs("hydrobox", level="ERROR"):
            view.show_history()

    def test_partial_render_error_removes_table_and_can_retry(self):
        view = self.view()
        self.service.list_history.return_value = [ROWS[0], {}]
        def retry():
            dialog = self.dialog(view)
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.assertEqual(dialog.findChildren(QTableWidget), [])
            self.assertIsNone(dialog.rows)
            self.service.list_history.return_value = ROWS
            dialog.refresh.click()
            self.stage(lambda: self.status(view, "ready"), lambda: self.dialog(view).reject())
        self.stage(lambda: self.status(view, "error"), retry)
        with self.assertLogs("hydrobox", level="ERROR"):
            view.show_history()

    def test_refresh_removes_old_rows_while_new_query_is_pending(self):
        view = self.view()
        read, entered, release = self.blocked([{**ROWS[0], "rule_name": "Nueva"}])
        def refresh():
            self.service.list_history.side_effect = read
            self.dialog(view).refresh.click()
            self.assertIsNone(self.dialog(view).rows)
            self.assertEqual(self.dialog(view).content.count(), 0)
            def release_query():
                release.set()
                def check():
                    self.assertEqual(self.dialog(view).rows[0]["rule_name"], "Nueva")
                    self.dialog(view).reject()
                self.stage(lambda: self.status(view, "ready"), check)
            self.stage(lambda: entered.is_set(), release_query)
        self.stage(lambda: self.status(view, "ready"), refresh)
        view.show_history()
        self.assertEqual(self.service.list_history.call_count, 2)

    def test_repeated_requests_coalesce_latest_without_sql_overlap(self):
        view = self.view()
        read, entered, release = self.blocked(ROWS)
        self.service.list_history.side_effect = read
        def repeat():
            dialog = self.dialog(view)
            for _ in range(5):
                dialog.request()
            self.assertEqual(self.service.list_history.call_count, 1)
            self.service.list_history.side_effect = None
            self.service.list_history.return_value = [{**ROWS[0], "rule_name": "Última"}]
            release.set()
            def check():
                self.assertEqual(self.dialog(view).rows[0]["rule_name"], "Última")
                self.dialog(view).reject()
            self.stage(lambda: self.status(view, "ready"), check)
        self.stage(lambda: self.status(view, "loading") and entered.is_set(), repeat)
        view.show_history()
        self.assertEqual(self.service.list_history.call_count, 2)

    def test_close_detaches_late_success_and_retains_slot_until_sql_finishes(self):
        view = self.view()
        read, entered, release = self.blocked(ROWS)
        self.service.list_history.side_effect = read
        dialogs = []
        def close():
            dialogs.append(self.dialog(view))
            self.dialog(view).reject()
        self.stage(lambda: self.status(view, "loading") and entered.is_set(), close)
        view.show_history()
        self.assertTrue(view._execution_history_reader.running)
        release.set()
        self.wait(lambda: not view._execution_history_reader.running)
        self.assertIsNone(view._active_rule_dialog)
        self.assertIsNone(view._execution_history_request)
        self.assertIsNone(dialogs[0].rows)
        self.assert_no_write()

    def test_close_detaches_late_error_without_error_popup(self):
        view = self.view()
        read, entered, release = self.blocked([], fail=True)
        self.service.list_history.side_effect = read
        self.stage(lambda: self.status(view, "loading") and entered.is_set(), lambda: self.dialog(view).reject())
        with patch.object(view, "_error") as error:
            view.show_history()
            release.set()
            self.wait(lambda: not view._execution_history_reader.running)
        error.assert_not_called()

    def test_reopen_while_old_query_runs_waits_and_never_uses_old_rows(self):
        view = self.view()
        read, entered, release = self.blocked(ROWS)
        self.service.list_history.side_effect = read
        self.stage(lambda: self.status(view, "loading") and entered.is_set(), lambda: self.dialog(view).reject())
        view.show_history()
        self.service.list_history.side_effect = None
        self.service.list_history.return_value = [{**ROWS[0], "rule_name": "Sesión actual"}]
        def release_old():
            self.assertEqual(self.service.list_history.call_count, 1)
            self.assertIsNone(self.dialog(view).rows)
            release.set()
            def check():
                self.assertEqual(self.dialog(view).rows[0]["rule_name"], "Sesión actual")
                self.dialog(view).reject()
            self.stage(lambda: self.status(view, "ready"), check)
        self.stage(lambda: self.status(view, "loading"), release_old)
        view.show_history()
        self.assertEqual(self.service.list_history.call_count, 2)

    def test_session_change_discards_late_rows_and_uses_read_specific_notice(self):
        view = self.view()
        read, entered, release = self.blocked(ROWS)
        self.service.list_history.side_effect = read
        def change():
            self.parent.current_id = 8
            release.set()
        self.stage(lambda: self.status(view, "loading") and entered.is_set(), change)
        with self.assertLogs("hydrobox", level="ERROR"):
            view.show_history()
        self.assertIn("Vuelve a abrir el historial", view.notice.text())
        self.assertNotIn("No se envió", view.notice.text())
        self.assert_no_write()

    def test_identity_provider_failure_after_query_is_safe_and_cannot_render(self):
        view = self.view()
        read, entered, release = self.blocked(ROWS)
        self.service.list_history.side_effect = read
        def fail_provider():
            self.parent.get_authenticated_user_id = Mock(side_effect=RuntimeError(DIAGNOSTIC))
            release.set()
        self.stage(lambda: self.status(view, "loading") and entered.is_set(), fail_provider)
        with self.assertLogs("hydrobox", level="ERROR") as logs:
            view.show_history()
        self.assertNotIn("SELECT", repr(logs.output))
        self.assertIsNone(view._active_rule_dialog)

    def test_page_hide_clears_history_and_late_query_cannot_reopen_dialog(self):
        view = self.view()
        read, entered, release = self.blocked(ROWS)
        self.service.list_history.side_effect = read
        self.stage(lambda: self.status(view, "loading") and entered.is_set(), view.hide)
        view.show_history()
        release.set()
        self.wait(lambda: not view._execution_history_reader.running)
        self.assertFalse(view._accept_reads)
        self.assertIsNone(view._history_dialog)

    def test_history_blocks_reentry_and_mutations_without_writing(self):
        view = self.view()
        def inspect():
            view.show_history()
            view.create_rule()
            view.toggle_rule(self.service.list_automations.return_value[0])
            self.dialog(view).reject()
        self.stage(lambda: self.status(view, "ready"), inspect)
        view.show_history()
        self.service.list_history.assert_called_once()
        self.assert_no_write()

    def test_compat_sync_query_and_table_remain_available(self):
        view = self.view(defer=False)
        observed = []
        def inspect(dialog):
            self.assertNotIsInstance(dialog, RuleExecutionHistoryDialog)
            observed.append(dialog.findChild(QTableWidget).item(0, 3).text())
            return QDialog.Rejected
        with patch.object(QDialog, "exec_", inspect):
            view.show_history()
        self.assertEqual(observed, ["Orden enviada al equipo"])
        self.assertFalse(view._execution_history_reader.running)

    def test_render_hook_failure_is_bounded_and_does_not_auto_retry(self):
        view = self.view()
        def close():
            QTest.qWait(25)
            self.assertEqual(self.service.list_history.call_count, 1)
            self.dialog(view).reject()
        self.stage(lambda: self.status(view, "error"), close)
        with patch.object(RuleExecutionHistoryDialog, "set_rows", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs("hydrobox", level="ERROR") as logs:
            view.show_history()
        self.assertNotIn("SELECT", repr(logs.output))

    def test_actual_home_close_detaches_hidden_reader_and_worker_has_no_history_action(self):
        with build_home(QSize(1536, 864)) as home:
            home.change_view(6)
            wait_for_home_reads(home)
            view = home.automation_widget
            read, entered, release = self.blocked(ROWS)
            self.stage(lambda: self.status(view, "loading") and entered.is_set(), home.close)
            with patch.object(view.service, "list_history", side_effect=read):
                view.show_history()
                self.assertTrue(view._execution_history_reader.running)
                release.set()
                self.wait(lambda: not view._execution_history_reader.running)
            self.assertIsNone(view._history_dialog)
            self.assertFalse(view._accept_reads)
        with build_home(QSize(1536, 864), is_admin=False) as home:
            self.assertFalse(hasattr(home, "automation_widget"))


if __name__ == "__main__":
    unittest.main()
