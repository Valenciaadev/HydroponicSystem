"""PERF-01: lazy notifications, stale reads and human review confirmation."""
import unittest
from copy import deepcopy
from threading import Event, get_ident
from time import monotonic
from unittest.mock import patch

from PyQt5.QtCore import QSize, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLabel, QDialog, QWidget

from views import alert_view as alerts
from tests.test_alert_view import FakeRepository, FakeService, _alert
from tests.test_visual_review import build_home


DIAGNOSTIC = "SELECT private_field; private@example.invalid; password=synthetic-private"


class AlertReadResponsivenessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.parent = QWidget()
        self.parent.current_id = 7
        self.parent.get_authenticated_user_id = lambda: self.parent.current_id
        self.parent.show()
        self.views, self.releases = [], []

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

    def delayed(self, value, *, fails=False):
        entered, release = Event(), Event()
        self.releases.append(release)
        def read(**kwargs):
            self.assertEqual(kwargs, {"limit": 200})
            entered.set()
            release.wait(2)
            if fails:
                raise RuntimeError(DIAGNOSTIC)
            return deepcopy(value)
        return read, entered, release

    def view(self, *, show=True):
        repository = FakeRepository([_alert()])
        view = alerts.AlertView(self.parent, embed=True, service=FakeService(repository), defer_load=True)
        self.views.append(view)
        if show:
            view.show()
            self.wait(lambda: not view._reader.running)
        return view

    def test_constructor_is_lazy_and_open_read_keeps_ui_alive_and_delivery_on_ui(self):
        view = self.view(show=False)
        read, entered, release = self.delayed([_alert()])
        caller, workers = get_ident(), []
        def query(**kwargs):
            workers.append(get_ident())
            return read(**kwargs)
        with patch.object(view.repository, "list_alerts", side_effect=query) as query, \
             patch.object(view.repository, "is_schema_ready", return_value=True) as schema:
            self.assertEqual(view._load_status, "idle")
            query.assert_not_called()
            schema.assert_not_called()
            before = monotonic()
            view.show()
            self.assertLess(monotonic() - before, 0.5)
            self.assertTrue(entered.wait(1))
            self.assertNotIn("0 problemas", view.count_label.text())
            self.assertFalse(view.refresh_button.isEnabled())
            ticks = []
            timer = QTimer()
            timer.timeout.connect(lambda: ticks.append(get_ident()))
            timer.start(5)
            QTest.qWait(80)
            timer.stop()
            self.assertGreaterEqual(len(ticks), 3)
            self.assertEqual(set(ticks), {caller})
            applied, original = [], view._loaded
            view._loaded = lambda rows: (applied.append(get_ident()), original(rows))
            release.set()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(applied, [caller])
        self.assertTrue(all(thread != caller for thread in workers))
        schema.assert_called_once()
        query.assert_called_once_with(limit=200)
        self.assertEqual(view._load_status, "ready")

    def test_refresh_coalesces_without_old_delivery_and_keeps_current_filter(self):
        view = self.view()
        read, entered, release = self.delayed([_alert()])
        newer = [{**_alert(), "status_key": "acknowledged"}]
        applied, original = [], view._loaded
        view._loaded = lambda rows: (applied.append(rows), original(rows))
        with patch.object(view.repository, "list_alerts") as query:
            query.side_effect = lambda **kwargs: read(**kwargs) if query.call_count == 1 else deepcopy(newer)
            view.refresh_async()
            self.assertTrue(entered.wait(1))
            for _ in range(3):
                view.refresh_async()
            view.filter_combo.setCurrentIndex(1)  # Only open, not an old filter snapshot.
            self.assertEqual(query.call_count, 1)
            release.set()
            self.wait(lambda: not view._reader.running and not view._load_again)
        self.assertEqual(query.call_count, 2)
        self.assertEqual(applied, [newer])
        self.assertEqual(view.action_buttons, {})
        self.assertIn("1 problemas actuales", view.count_label.text())

    def test_identity_change_discards_success_and_failure(self):
        view = self.view()
        for fails in (False, True):
            self.parent.current_id = 7
            read, entered, release = self.delayed([_alert()], fails=fails)
            with patch.object(view.repository, "list_alerts", side_effect=read):
                view.refresh_async()
            self.assertTrue(entered.wait(1))
            self.parent.current_id = 9
            release.set()
            self.wait(lambda: not view._reader.running)
            self.assertEqual(view.alerts, [])
            self.assertEqual(view.action_buttons, {})
            self.assertEqual(view._load_status, "idle")
            self.assertNotIn("0 problemas", view.count_label.text())

    def test_close_discards_read_and_reopen_queries_current_status(self):
        view = self.view()
        read, entered, release = self.delayed([_alert()])
        with patch.object(view.repository, "list_alerts", side_effect=read):
            view.refresh_async()
        self.assertTrue(entered.wait(1))
        view.close()
        self.assertTrue(view._reader.running)
        release.set()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(view.alerts, [])
        newer = [{**_alert(), "status_key": "acknowledged"}]
        with patch.object(view.repository, "list_alerts", return_value=newer) as query:
            view.show()
            self.wait(lambda: not view._reader.running)
        query.assert_called_once_with(limit=200)
        self.assertFalse(view.action_buttons[_alert()["alert_uuid"]].isEnabled())

    def test_error_and_schema_unavailable_never_claim_zero_and_retry_recovers(self):
        view = self.view()
        for schema_error in (False, True):
            with patch.object(view.repository, "is_schema_ready", return_value=not schema_error), \
                 patch.object(view.repository, "list_alerts", side_effect=RuntimeError(DIAGNOSTIC)), \
                 self.assertLogs(alerts.LOGGER, level="ERROR") as logs:
                view.refresh_async()
                self.wait(lambda: not view._reader.running)
            self.assertEqual(view._load_status, "error")
            self.assertEqual(view.count_label.text(), "Conteo no disponible")
            public = " ".join(label.text() for label in view.findChildren(QLabel))
            self.assertIn("No se pudieron cargar", public)
            for private in ("SELECT", "private@example.invalid", "synthetic-private"):
                self.assertNotIn(private, repr(logs.output) + public)
        with patch.object(view.repository, "list_alerts", return_value=[]):
            view.refresh_button.click()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(view._load_status, "ready")
        self.assertIn("0 problemas actuales", view.count_label.text())

    def test_partial_render_failure_clears_rows_and_releases_retry(self):
        view = self.view()
        original = view.render_notifications
        def broken():
            if view._load_status == "ready":
                raise ValueError(DIAGNOSTIC)
            original()
        with patch.object(view, "render_notifications", side_effect=broken), \
             self.assertLogs(alerts.LOGGER, level="ERROR"):
            view.refresh_async()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(view.alerts, [])
        self.assertEqual(view.action_buttons, {})
        self.assertTrue(view.refresh_button.isEnabled())

    def test_normal_read_does_not_rebuild_all_cards_twice(self):
        view = self.view()
        with patch.object(view, "render_notifications", wraps=view.render_notifications) as render:
            view.refresh_async()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(render.call_count, 2)  # loading, then ready; finished changes controls only.

    def test_modal_exec_failure_still_detaches_notification_delivery(self):
        with build_home(QSize(1536, 864)) as home:
            with patch.object(QDialog, "exec_", side_effect=RuntimeError("synthetic modal failure")):
                with self.assertRaises(RuntimeError):
                    home.open_notifications()
            self.assertFalse(home.alert_widget._accept_reads)
            self.assertEqual(home.alert_widget.alerts, [])

    def test_sync_refresh_invalidates_async_snapshot_and_human_review_coalesces_followup(self):
        view = self.view()
        old = [_alert()]
        read, entered, release = self.delayed(old)
        applied, original = [], view._loaded
        view._loaded = lambda rows: (applied.append(deepcopy(rows)), original(rows))
        with patch.object(view.repository, "list_alerts") as query:
            query.side_effect = lambda **kwargs: read(**kwargs) if query.call_count == 1 else deepcopy(view.repository.alerts)
            view.refresh_async()
            self.assertTrue(entered.wait(1))
            view.refresh()  # Legacy caller can present fresh rows while the old SQL ends.
            view._acknowledge(old[0])
            view._acknowledge(old[0])
            self.assertTrue(view._ack_pending)
            release.set()
            self.wait(lambda: not view._reader.running and not view._load_again)
        self.assertEqual(query.call_count, 3)  # old read, sync compatibility, one postwrite read
        self.assertEqual(len(view.service.acknowledged), 1)
        self.assertEqual(view.alerts[0]["status_key"], "acknowledged")
        self.assertEqual(applied[-1][0]["status_key"], "acknowledged")
        self.assertEqual(len(applied), 2)
        self.assertFalse(view._ack_pending)

    def test_confirmed_review_waits_for_read_without_resolving_or_repeating_write(self):
        view = self.view()
        newer = [{**_alert(), "status_key": "acknowledged"}]
        read, entered, release = self.delayed(newer)
        with patch.object(view.repository, "list_alerts", side_effect=read):
            view.action_buttons[_alert()["alert_uuid"]].click()
            self.assertTrue(entered.wait(1))
            self.assertTrue(view._ack_pending)
            self.assertEqual(view._load_status, "loading")
            view._acknowledge(_alert())
            release.set()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(len(view.service.acknowledged), 1)
        self.assertEqual(view.alerts[0]["status_key"], "acknowledged")
        self.assertFalse(view.action_buttons[_alert()["alert_uuid"]].isEnabled())
        self.assertIn("1 problemas actuales", view.count_label.text())

    def test_confirmed_review_failed_read_does_not_claim_rollback(self):
        view = self.view()
        with patch.object(view.repository, "list_alerts", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs(alerts.LOGGER, level="ERROR"):
            view._acknowledge(_alert())
            self.wait(lambda: not view._reader.running)
        self.assertEqual(len(view.service.acknowledged), 1)
        self.assertIn("se guardó", view.notice.text())
        self.assertEqual(view.count_label.text(), "Conteo no disponible")
        self.assertNotIn("revert", view.notice.text())

    def test_unconfirmed_review_reloads_but_never_retries_mutation_or_exposes_error(self):
        view = self.view()
        with patch.object(view.service, "acknowledge", side_effect=RuntimeError(DIAGNOSTIC)) as write, \
             self.assertLogs(alerts.LOGGER, level="ERROR") as logs:
            view._acknowledge(_alert())
            self.wait(lambda: not view._reader.running)
        write.assert_called_once()
        self.assertEqual(view.alerts[0]["status_key"], "open")
        self.assertIn("No se pudo confirmar", view.notice.text())
        self.assertNotIn("SELECT", repr(logs.output) + view.notice.text())

    def test_old_action_cannot_acknowledge_for_new_session(self):
        view = self.view()
        self.parent.current_id = 9
        with patch.object(view.service, "acknowledge") as write:
            view._acknowledge(_alert())
            self.wait(lambda: not view._reader.running)
        write.assert_not_called()
        self.assertEqual(view._snapshot_user_id, 9)

    def test_confirmed_review_result_is_not_presented_after_session_changes(self):
        view = self.view()
        read, entered, release = self.delayed([{**_alert(), "status_key": "acknowledged"}])
        with patch.object(view.repository, "list_alerts", side_effect=read):
            view._acknowledge(_alert())
        self.assertTrue(entered.wait(1))
        self.parent.current_id = 9
        release.set()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(view.alerts, [])
        self.assertTrue(view.notice.isHidden())
        self.assertFalse(view._ack_pending)

    def test_home_is_lazy_and_reopened_modal_queries_once_for_both_roles(self):
        for admin in (False, True):
            with build_home(QSize(1536, 864), is_admin=admin) as home:
                view = home.alert_widget
                self.assertTrue(view._defer_load)
                self.assertEqual(view._load_status, "idle")
                def capture(dialog):
                    dialog.show()
                    self.app.processEvents()
                    self.wait(lambda: not view._reader.running)
                    self.assertEqual(view._load_status, "ready")
                    dialog.close()
                    return QDialog.Rejected
                with patch.object(view.repository, "list_alerts", return_value=[]) as query, \
                     patch.object(QDialog, "exec_", new=capture):
                    home.open_notifications()
                    home.open_notifications()
                self.assertEqual(query.call_count, 2)
                self.assertFalse(view._accept_reads)
                self.assertEqual(view.alerts, [])

    def test_cleanup_failure_does_not_escape_qt_events_or_skip_home_camera_cleanup(self):
        with build_home(QSize(1536, 864)) as home:
            with patch.object(home.alert_widget, "stop_reads", side_effect=RuntimeError(DIAGNOSTIC)), \
                 patch.object(home.summary_widget, "release_camera") as camera, \
                 self.assertLogs("hydrobox", level="WARNING") as logs:
                home.close()
            camera.assert_called_once()
            self.assertNotIn("SELECT", repr(logs.output))


    def test_timer_observes_remote_review_and_preserves_filter_and_identical_cards(self):
        view = self.view()
        view.filter_combo.setCurrentIndex(3)
        card = view.cards_layout.itemAt(0).widget()
        view._auto_refresh_timer.timeout.emit()
        self.wait(lambda: not view._reader.running)
        self.assertIs(view.cards_layout.itemAt(0).widget(), card)
        view.repository.alerts = [{**_alert(), "status_key": "resolved"}]
        view._auto_refresh_timer.start(20)
        self.wait(lambda: view.alerts and view.alerts[0]["status_key"] == "resolved")
        view._auto_refresh_timer.stop()
        self.assertEqual(view.filter_combo.currentIndex(), 3)
        self.assertEqual(len(view.action_buttons), 1)
        self.assertEqual(view.service.acknowledged, [])

    def test_slow_alert_poll_keeps_cards_and_coalesces_no_extra_queries(self):
        view = self.view()
        read, entered, release = self.delayed([_alert()])
        with patch.object(view.repository, "list_alerts", side_effect=read) as query:
            view._auto_refresh_timer.timeout.emit()
            self.assertTrue(entered.wait(1))
            generation = view._read_generation
            for _ in range(10):
                view._auto_refresh_timer.timeout.emit()
            self.assertEqual(view._read_generation, generation)
            self.assertFalse(view._load_again)
            self.assertEqual(len(view.alerts), 1)
            self.assertTrue(view.refresh_button.isEnabled())
            release.set()
            self.wait(lambda: not view._reader.running)
        query.assert_called_once_with(limit=200)

    def test_poll_does_not_replace_pending_human_review_or_retry_ack(self):
        view = self.view()
        for fails in (False, True):
            read, entered, release = self.delayed([], fails=fails)
            with patch.object(view.repository, "list_alerts", side_effect=read) as query:
                view._auto_refresh_timer.timeout.emit()
                self.assertTrue(entered.wait(1))
                view._ack_pending = True
                context = view._review_context = (object(),)
                view._auto_refresh_timer.timeout.emit()
                release.set()
                self.wait(lambda: not view._reader.running)
                self.assertIs(view._review_context, context)
                self.assertTrue(view._ack_pending)
                self.assertEqual(len(view.alerts), 1)
                view._ack_pending = False
                view._review_context = None
            query.assert_called_once_with(limit=200)
        self.assertEqual(view.service.acknowledged, [])

    def test_failed_alert_poll_recovers_and_stops_when_hidden(self):
        view = self.view()
        with patch.object(view.repository, "list_alerts", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs(alerts.LOGGER, level="ERROR"):
            view._auto_refresh_timer.timeout.emit()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(view._load_status, "error")
        self.assertEqual(view.alerts, [])
        view._auto_refresh_timer.timeout.emit()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(view._load_status, "ready")
        with patch.object(view.repository, "list_alerts") as query:
            view.hide()
            view._auto_refresh_timer.timeout.emit()
        query.assert_not_called()
        self.assertFalse(view._auto_refresh_timer.isActive())


    def test_session_change_during_alert_poll_discards_old_delivery(self):
        view = self.view()
        read, entered, release = self.delayed([{**_alert(), "status_key": "resolved"}])
        with patch.object(view.repository, "list_alerts", side_effect=read):
            view._auto_refresh_timer.timeout.emit()
            self.assertTrue(entered.wait(1))
            self.parent.current_id = 9
            release.set()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(view._load_status, "idle")
        self.assertEqual(view.alerts, [])
        self.assertEqual(view.service.acknowledged, [])


if __name__ == "__main__":
    unittest.main()
