"""PERF-01: delayed isolated reads, UI ownership and stale-result suppression."""
import unittest
from threading import Event, get_ident
from time import monotonic
from unittest.mock import Mock, patch

from PyQt5.QtCore import QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLabel, QLineEdit, QWidget

from views.background import BackgroundCall
from views import user_management_view as users
from views.user_interactions import UserInteractionDialog


ROWS = [
    {"id": 7, "name": "Mi cuenta", "role_key": "administrator"},
    {"id": 8, "name": "Ana", "role_key": "operator"},
    {"id": 9, "name": "Luis", "role_key": "administrator"},
]
DIAGNOSTIC = "SELECT private_field; private@example.invalid; password=synthetic-private"


class UserReadResponsivenessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.parent = QWidget()
        self.parent.current_id = 7
        self.parent.get_authenticated_user_id = lambda: self.parent.current_id
        self.views = []
        self.releases = []
        self.parent.resize(800, 600)
        self.parent.show()
        self.app.processEvents()

    def tearDown(self):
        for release in self.releases:
            release.set()
        for view in self.views:
            view.close()
            self.wait(lambda: not view._reader.running)
            view.deleteLater()
        self.parent.deleteLater()
        self.app.processEvents()

    def wait(self, predicate):
        deadline = monotonic() + 3
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def view(self):
        with patch.object(users.USER_REPOSITORY, "list_users", return_value=ROWS):
            view = users.UserManagementView(self.parent)
        self.views.append(view)
        view.show()
        self.app.processEvents()
        return view

    def test_deferred_constructor_and_delayed_read_keep_event_loop_alive_and_apply_on_ui_thread(self):
        self.assert_live_read(timer_interval=5)

    def test_live_read_probe_accepts_slower_timer_without_an_80ms_latency_claim(self):
        self.assert_live_read(timer_interval=100)

    def assert_live_read(self, *, timer_interval):
        entered, release = Event(), Event()
        self.releases.append(release)
        caller = get_ident()
        threads = []
        def read(**kwargs):
            self.assertEqual(kwargs, {"active_only": True})
            threads.append(get_ident())
            entered.set()
            if not release.wait(5):
                raise AssertionError("Synthetic read was not released")
            return ROWS
        with patch.object(users.USER_REPOSITORY, "list_users", side_effect=read):
            before = monotonic()
            view = users.UserManagementView(self.parent, defer_load=True)
            elapsed = monotonic() - before
        self.views.append(view)
        self.assertLess(elapsed, 0.5)
        self.assertTrue(entered.wait(1))
        self.assertNotEqual(threads[0], caller)
        self.assertEqual(view._load_status, "loading")
        self.assertIn("Cargando", view.load_notice.text())
        self.assertFalse(view.refresh_button.isEnabled())
        ticks = []
        timer = QTimer()
        timer.timeout.connect(lambda: ticks.append(get_ident()))
        timer.start(timer_interval)
        try:
            # Prove progress while READ is still held, not three ticks in 80ms.
            self.wait(lambda: len(ticks) >= 3)
        finally:
            timer.stop()
        self.assertGreaterEqual(len(ticks), 3)
        self.assertTrue(all(thread == caller for thread in ticks))
        self.assertFalse(release.is_set())
        self.assertTrue(view._reader.running)
        self.assertEqual(len(threads), 1)
        self.assertEqual(view._load_status, "loading")
        self.assertFalse(view.refresh_button.isEnabled())
        applied = []
        original = view._apply_user_snapshot
        # The stored queued callback resolves this method only on delivery.
        view._apply_user_snapshot = lambda *args, **kwargs: (applied.append(get_ident()), original(*args, **kwargs))
        release.set()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(applied, [caller])
        self.assertEqual([row["id"] for row in view.all_users], [8, 9])
        self.assertEqual(view._load_status, "ready")
        self.assertTrue(view.refresh_button.isEnabled())

    def test_cancel_delivery_keeps_worker_slot_until_finished_and_discards_both_outcomes(self):
        for fails in (False, True):
            entered, release = Event(), Event()
            reader = BackgroundCall(self.parent)
            success, failure, finished = Mock(), Mock(), Mock()
            reader.finished.connect(finished)
            def work():
                entered.set()
                release.wait(2)
                if fails:
                    raise RuntimeError(DIAGNOSTIC)
                return ROWS
            reader.start(work, success, failure)
            self.assertTrue(entered.wait(1))
            reader.cancel_delivery()
            self.assertTrue(reader.running)
            self.assertFalse(reader.start(Mock(), success, failure))
            release.set()
            self.wait(lambda: not reader.running)
            success.assert_not_called()
            failure.assert_not_called()
            finished.assert_called_once()
            reader.deleteLater()

    def test_refresh_during_inflight_read_coalesces_requests_without_rendering_old_snapshot(self):
        view = self.view()
        entered, release = Event(), Event()
        self.addCleanup(release.set)
        observed = []
        original = view._apply_user_snapshot
        view._apply_user_snapshot = lambda rows, identity, **kwargs: (observed.append(rows), original(rows, identity, **kwargs))
        def read(**kwargs):
            entered.set()
            release.wait(2)
            return [{"id": 10, "name": "Antiguo", "role_key": "operator"}]
        with patch.object(users.USER_REPOSITORY, "list_users") as query:
            query.side_effect = lambda **kwargs: read(**kwargs) if query.call_count == 1 else ROWS
            view.load_data_async()
            self.assertTrue(entered.wait(1))
            for _ in range(3):
                view.refresh_data()
            self.assertEqual(query.call_count, 1)
            self.assertEqual(view.all_users, [])
            release.set()
            self.wait(lambda: not view._reader.running and not view._load_again)
        self.assertEqual(query.call_count, 2)
        self.assertEqual(observed, [ROWS])
        self.assertEqual([row["id"] for row in view.all_users], [8, 9])

    def test_identity_change_discards_delayed_snapshot_without_reusing_private_rows(self):
        view = self.view()
        entered, release = Event(), Event()
        self.addCleanup(release.set)
        def read(**kwargs):
            entered.set()
            release.wait(2)
            return ROWS
        with patch.object(users.USER_REPOSITORY, "list_users", side_effect=read):
            view.load_data_async()
        self.assertTrue(entered.wait(1))
        self.parent.current_id = 9
        release.set()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(view.all_users, [])
        self.assertEqual(view._load_status, "idle")
        self.assertIn("sesión cambió", view.load_notice.text())

    def test_hide_discards_inflight_delivery_and_show_requests_fresh_rows(self):
        view = self.view()
        entered, release = Event(), Event()
        self.addCleanup(release.set)
        def read(**kwargs):
            entered.set()
            release.wait(2)
            return ROWS
        with patch.object(users.USER_REPOSITORY, "list_users", side_effect=read):
            view.load_data_async()
        self.assertTrue(entered.wait(1))
        view.hide()
        release.set()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(view.all_users, [])
        with patch.object(users.USER_REPOSITORY, "list_users", return_value=ROWS) as query:
            view.show()
            self.wait(lambda: not view._reader.running)
        query.assert_called_once_with(active_only=True)
        self.assertEqual([row["id"] for row in view.all_users], [8, 9])

    def test_read_error_is_inline_not_empty_and_retry_uses_current_filters(self):
        view = self.view()
        with patch.object(users.USER_REPOSITORY, "list_users", side_effect=RuntimeError(DIAGNOSTIC)), \
             patch.object(users, "show_message") as modal, self.assertLogs(users.LOGGER, level="ERROR") as logs:
            view.load_data_async()
            self.wait(lambda: not view._reader.running)
        modal.assert_not_called()
        self.assertEqual(view._load_status, "error")
        for text in (view.load_notice.text(), repr(logs.output)):
            for private in ("SELECT", "private@example.invalid", "synthetic-private"):
                self.assertNotIn(private, text)
        view.input_field.input_field.setText("luis")
        view.role_filter_combo.setCurrentIndex(1)
        with patch.object(users.USER_REPOSITORY, "list_users", return_value=ROWS):
            view.refresh_button.click()
            self.wait(lambda: not view._reader.running)
        self.assertTrue(view.load_notice.isHidden())
        names = [label.text() for label in view.findChildren(QLabel)]
        self.assertIn("Luis", " ".join(names))
        self.assertFalse(any("Ana" == name for name in names))

    def test_partial_presentation_failure_clears_rows_and_releases_retry(self):
        view = self.view()
        with patch.object(users.USER_REPOSITORY, "list_users", return_value=ROWS), \
             patch.object(view, "add_user_to_list", side_effect=ValueError(DIAGNOSTIC)), \
             self.assertLogs(users.LOGGER, level="ERROR") as logs:
            view.load_data_async()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(view.all_users, [])
        self.assertEqual(view.scroll_layout.count(), 0)
        self.assertTrue(view.refresh_button.isEnabled())
        self.assertNotIn("SELECT", repr(logs.output))

    def test_timer_updates_remote_users_without_rebuilding_unchanged_cards_or_filters(self):
        view = self.view()
        view.input_field.input_field.setText("luis")
        view.role_filter_combo.setCurrentIndex(1)
        card = view.scroll_layout.itemAt(0).widget()
        with patch.object(users.USER_REPOSITORY, "list_users", return_value=ROWS):
            view._auto_refresh_timer.timeout.emit()
            self.wait(lambda: not view._reader.running)
        self.assertIs(view.scroll_layout.itemAt(0).widget(), card)
        changed = [{**row, "name": "Luis actualizado" if row["id"] == 9 else row["name"]} for row in ROWS]
        with patch.object(users.USER_REPOSITORY, "list_users", return_value=changed):
            view._auto_refresh_timer.start(20)
            self.wait(lambda: any(row["nombre"] == "Luis actualizado" for row in view.all_users))
            view._auto_refresh_timer.stop()
        self.assertEqual(view.input_field.input_field.text(), "luis")
        self.assertEqual(view.role_filter_combo.currentIndex(), 1)
        self.assertEqual(view._load_status, "ready")

    def test_slow_poll_keeps_cards_and_does_not_queue_repeated_ticks(self):
        view = self.view()
        entered, release = Event(), Event()
        self.releases.append(release)
        def read(**kwargs):
            entered.set()
            release.wait(2)
            return ROWS
        card = view.scroll_layout.itemAt(0).widget()
        with patch.object(users.USER_REPOSITORY, "list_users", side_effect=read) as query:
            view._auto_refresh_timer.timeout.emit()
            self.assertTrue(entered.wait(1))
            for _ in range(10):
                view._auto_refresh_timer.timeout.emit()
            self.assertIs(view.scroll_layout.itemAt(0).widget(), card)
            self.assertTrue(view.refresh_button.isEnabled())
            self.assertFalse(view._load_again)
            release.set()
            self.wait(lambda: not view._reader.running)
        query.assert_called_once_with(active_only=True)

    def test_form_opened_during_poll_keeps_draft_and_discards_both_outcomes(self):
        view = self.view()
        for fails in (False, True):
            entered, release = Event(), Event()
            self.releases.append(release)
            def read(**kwargs):
                entered.set()
                release.wait(2)
                if fails:
                    raise RuntimeError(DIAGNOSTIC)
                return []
            with patch.object(users.USER_REPOSITORY, "list_users", side_effect=read) as query:
                view._auto_refresh_timer.timeout.emit()
                self.assertTrue(entered.wait(1))
                dialog = view._open_user_dialog(lambda interaction: UserInteractionDialog(view, interaction=interaction))
                self.assertIsNotNone(dialog)
                draft = QLineEdit("Edición pendiente", dialog)
                dialog.show()
                view._auto_refresh_timer.timeout.emit()
                release.set()
                self.wait(lambda: not view._reader.running)
                self.assertEqual(draft.text(), "Edición pendiente")
                self.assertTrue(dialog.isVisible())
                self.assertEqual(len(view.all_users), 2)
                dialog.reject()
            query.assert_called_once_with(active_only=True)
        view._user_write_pending = True
        with patch.object(users.USER_REPOSITORY, "list_users") as query:
            view._auto_refresh_timer.timeout.emit()
        query.assert_not_called()
        view._user_write_pending = False

    def test_failed_poll_recovers_and_hidden_page_stops_timer(self):
        view = self.view()
        with patch.object(users.USER_REPOSITORY, "list_users", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs(users.LOGGER, level="ERROR"):
            view._auto_refresh_timer.timeout.emit()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(view._load_status, "error")
        self.assertEqual(view.all_users, [])
        with patch.object(users.USER_REPOSITORY, "list_users", return_value=ROWS) as query:
            view._auto_refresh_timer.timeout.emit()
            self.wait(lambda: not view._reader.running)
            self.assertEqual(view._load_status, "ready")
            query.reset_mock()
            view.hide()
            view._auto_refresh_timer.timeout.emit()
        query.assert_not_called()
        self.assertFalse(view._auto_refresh_timer.isActive())

    def test_session_change_during_background_read_discards_old_users(self):
        view = self.view()
        entered, release = Event(), Event()
        self.releases.append(release)
        def read(**kwargs):
            entered.set()
            release.wait(2)
            return ROWS
        with patch.object(users.USER_REPOSITORY, "list_users", side_effect=read):
            view._auto_refresh_timer.timeout.emit()
            self.assertTrue(entered.wait(1))
            self.parent.current_id = 9
            release.set()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(view.all_users, [])
        self.assertEqual(view._load_status, "idle")

    def test_changed_users_preserve_scroll_position(self):
        view = self.view()
        rows = [{"id": index + 20, "name": f"Usuario {index}", "role_key": "operator"} for index in range(30)]
        view.resize(700, 500)
        with patch.object(users.USER_REPOSITORY, "list_users", return_value=rows):
            view.load_data_async()
            self.wait(lambda: not view._reader.running)
        self.app.processEvents()
        bar = view.list_scroll.verticalScrollBar()
        self.wait(lambda: bar.maximum() > 100)
        bar.setValue(100)
        updated = [{**row, "name": row["name"] + " nuevo"} for row in rows]
        with patch.object(users.USER_REPOSITORY, "list_users", return_value=updated):
            view._auto_refresh_timer.timeout.emit()
            self.wait(lambda: not view._reader.running)
        self.app.processEvents()
        self.assertEqual(bar.value(), 100)

    def test_successful_empty_stays_distinct_from_failure(self):
        view = self.view()
        with patch.object(users.USER_REPOSITORY, "list_users", return_value=[]):
            view.load_data_async()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(view._load_status, "ready")
        self.assertTrue(view.load_notice.isHidden())
        self.assertEqual(view.scroll_layout.count(), 1)


if __name__ == "__main__":
    unittest.main()
