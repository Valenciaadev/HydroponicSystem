"""PERF-01: read-only sensor metadata belongs to its dialog/key/session."""
import unittest
from threading import Event, get_ident
from time import monotonic
from types import SimpleNamespace
from unittest.mock import Mock, patch

from PyQt5.QtCore import QSize, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog, QWidget

from tests.test_visual_review import build_home, wait_for_home_reads
from views import sensor_info_dialog as info


ROW = {"name": "pH del agua", "key": "ph", "unit": "pH", "description": "Acidez de la solución", "active": True}
DIAGNOSTIC = "SELECT private_field; private@example.invalid; password=synthetic-private"


class SensorInfoLifecycleTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.parent = QWidget()
        self.parent.current_id = 7
        self.parent.get_authenticated_user_id = lambda: self.parent.current_id
        self.parent.show()
        self.dialogs, self.releases = [], []

    def tearDown(self):
        for release in self.releases:
            release.set()
        for dialog in self.dialogs:
            dialog.close()
            self.wait(lambda: not dialog._reader.running)
            dialog.deleteLater()
        self.parent.deleteLater()
        self.app.processEvents()

    def wait(self, predicate):
        deadline = monotonic() + 3
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def delayed(self, value=ROW, *, fails=False):
        entered, release = Event(), Event()
        self.releases.append(release)
        def query(key, **kwargs):
            self.assertEqual(kwargs, {"strict": True})
            entered.set()
            release.wait(2)
            if fails:
                raise RuntimeError(DIAGNOSTIC)
            return value
        return query, entered, release

    def fields(self, dialog):
        return [getattr(dialog, name).input_field for name in
                ("name_input", "key_input", "unit_input", "description_input", "status_input")]

    def dialog(self):
        with patch.object(info, "get_sensor_info", return_value=ROW):
            dialog = info.SensorInfoDialog(self.parent, "ph", defer_load=True)
            self.dialogs.append(dialog)
            self.wait(lambda: not dialog._reader.running)
        return dialog

    def test_delayed_constructor_query_is_off_ui_and_fields_are_applied_on_ui(self):
        caller, threads = get_ident(), []
        read, entered, release = self.delayed()
        query_finished = Event()
        def query(*args, **kwargs):
            threads.append(get_ident())
            try:
                return read(*args, **kwargs)
            finally:
                query_finished.set()
        with patch.object(info, "get_sensor_info", side_effect=query):
            before = monotonic()
            dialog = info.SensorInfoDialog(self.parent, "ph", defer_load=True)
            self.dialogs.append(dialog)
            self.assertLess(monotonic() - before, 0.5)
            self.assertTrue(entered.wait(1))
            self.assertFalse(dialog.retry_button.isEnabled())
            ticks = []
            timer = QTimer()
            timer.timeout.connect(lambda: ticks.append((get_ident(), not query_finished.is_set())))
            timer.start(5)
            QTest.qWait(80)
            timer.stop()
            self.assertTrue(any(thread == caller and blocked for thread, blocked in ticks),
                            "Qt debe procesar un evento mientras la consulta sigue bloqueada")
            applied, original = [], dialog._apply_sensor_data
            dialog._apply_sensor_data = lambda row: (applied.append(get_ident()), original(row))
            release.set()
            self.wait(lambda: not dialog._reader.running)
        self.assertTrue(all(thread != caller for thread in threads))
        self.assertEqual(applied, [caller])
        self.assertEqual(dialog.name_input.input_field.text(), ROW["name"])
        self.assertTrue(all(field.isReadOnly() for field in self.fields(dialog)))

    def test_reject_discards_late_success_and_failure_and_keeps_slot_until_sql_finishes(self):
        for fails in (False, True):
            read, entered, release = self.delayed(fails=fails)
            with patch.object(info, "get_sensor_info", side_effect=read):
                dialog = info.SensorInfoDialog(self.parent, "ph", defer_load=True)
            self.dialogs.append(dialog)
            self.assertTrue(entered.wait(1))
            dialog.show()
            self.app.processEvents()
            dialog.reject()
            self.assertTrue(dialog._reader.running)
            release.set()
            self.wait(lambda: not dialog._reader.running)
            self.assertTrue(all(field.text() == "" for field in self.fields(dialog)))
            self.assertFalse(dialog._accept_results)

    def test_identity_change_discards_success_and_failure(self):
        dialog = self.dialog()
        for fails in (False, True):
            self.parent.current_id = 7
            read, entered, release = self.delayed(fails=fails)
            with patch.object(info, "get_sensor_info", side_effect=read):
                dialog.load_sensor_data_async()
            self.assertTrue(entered.wait(1))
            self.parent.current_id = 9
            release.set()
            self.wait(lambda: not dialog._reader.running)
            self.assertTrue(all(field.text() == "" for field in self.fields(dialog)))
            self.assertIn("pendientes", dialog.name_input.input_field.placeholderText())

    def test_reopen_while_old_sql_runs_coalesces_fresh_query_and_not_old_metadata(self):
        read, entered, release = self.delayed({**ROW, "name": "Anterior"})
        with patch.object(info, "get_sensor_info") as query:
            query.side_effect = lambda *args, **kwargs: read(*args, **kwargs) if query.call_count == 1 else ROW
            dialog = info.SensorInfoDialog(self.parent, "ph", defer_load=True)
            self.dialogs.append(dialog)
            self.assertTrue(entered.wait(1))
            dialog.show()
            dialog.reject()
            dialog.show()
            self.assertEqual(query.call_count, 1)
            release.set()
            self.wait(lambda: not dialog._reader.running and not dialog._read_again)
        self.assertEqual(query.call_count, 2)
        self.assertEqual(dialog.name_input.input_field.text(), ROW["name"])

    def test_new_key_requests_coalesce_and_validate_requested_sensor(self):
        dialog = self.dialog()
        read, entered, release = self.delayed()
        applied, original = [], dialog._apply_sensor_data
        dialog._apply_sensor_data = lambda row: (applied.append(row), original(row))
        newer = {**ROW, "key": "orp", "name": "ORP"}
        with patch.object(info, "get_sensor_info") as query:
            query.side_effect = lambda *args, **kwargs: read(*args, **kwargs) if query.call_count == 1 else newer
            dialog.load_sensor_data_async()
            self.assertTrue(entered.wait(1))
            dialog.sensor_key = "orp"
            for _ in range(3):
                dialog.load_sensor_data_async()
            release.set()
            self.wait(lambda: not dialog._reader.running and not dialog._read_again)
        self.assertEqual(query.call_count, 2)
        self.assertEqual([call.args[0] for call in query.call_args_list], ["ph", "orp"])
        self.assertEqual(applied, [newer])

    def test_error_retry_absence_wrong_key_and_malformed_snapshot_remain_safe(self):
        dialog = self.dialog()
        for value in (RuntimeError(DIAGNOSTIC), {**ROW, "key": "orp"}, object()):
            options = {"side_effect": value} if isinstance(value, Exception) else {"return_value": value}
            with patch.object(info, "get_sensor_info", **options), self.assertLogs(info.LOGGER, level="ERROR") as logs:
                dialog.load_sensor_data_async()
                self.wait(lambda: not dialog._reader.running)
            self.assertTrue(all(field.text() == "" for field in self.fields(dialog)))
            self.assertNotIn("SELECT", repr(logs.output))
            self.assertEqual(dialog.name_input.input_field.placeholderText(), "No fue posible cargar los datos")
        with patch.object(info, "get_sensor_info", return_value=ROW):
            dialog.retry_button.click()
            self.wait(lambda: not dialog._reader.running)
        self.assertEqual(dialog.name_input.input_field.text(), ROW["name"])
        with patch.object(info, "get_sensor_info", return_value=None):
            dialog.load_sensor_data_async()
            self.wait(lambda: not dialog._reader.running)
        self.assertEqual(dialog.name_input.input_field.placeholderText(), "Sensor no disponible")

    def test_partial_fields_failure_does_not_leave_previous_metadata(self):
        dialog = self.dialog()
        with patch.object(info, "get_sensor_info", return_value={**ROW, "description": object()}), \
             self.assertLogs(info.LOGGER, level="ERROR"):
            dialog.load_sensor_data_async()
            self.wait(lambda: not dialog._reader.running)
        self.assertTrue(all(field.text() == "" for field in self.fields(dialog)))
        self.assertTrue(dialog.retry_button.isEnabled())

    def test_sync_compatibility_discards_old_async_result(self):
        dialog = self.dialog()
        read, entered, release = self.delayed({**ROW, "name": "Anterior"})
        with patch.object(info, "get_sensor_info", side_effect=read):
            dialog.load_sensor_data_async()
        self.assertTrue(entered.wait(1))
        with patch.object(info, "get_sensor_info", return_value=ROW):
            dialog.load_sensor_data()
        self.assertTrue(dialog._reader.running)
        release.set()
        self.wait(lambda: not dialog._reader.running)
        self.assertEqual(dialog.name_input.input_field.text(), ROW["name"])

    def test_session_provider_failure_is_bounded_and_releases_retry(self):
        dialog = self.dialog()
        dialog._session_provider = lambda: (_ for _ in ()).throw(RuntimeError(DIAGNOSTIC))
        with self.assertLogs(info.LOGGER, level="ERROR") as logs:
            dialog.load_sensor_data_async()
        self.assertFalse(dialog._reader.running)
        self.assertTrue(dialog.retry_button.isEnabled())
        self.assertNotIn("SELECT", repr(logs.output))

    def test_sensor_view_supplies_core_session_and_reentry_does_not_replace_modal(self):
        for admin in (False, True):
            with build_home(QSize(1536, 864), is_admin=admin) as home:
                home.change_view(2)
                wait_for_home_reads(home)
                view = home.sensor_widget
                def inspect(dialog):
                    self.assertEqual(dialog._session_id(), 7)
                    self.assertIs(view._active_dialog, dialog)
                    view.show_sensor_info("orp")
                    self.assertIs(view._active_dialog, dialog)
                    dialog.reject()
                    return QDialog.Rejected
                with patch.object(info, "get_sensor_info", return_value=ROW), \
                     patch.object(QDialog, "exec_", new=inspect):
                    view.show_sensor_info("ph")
                self.assertIsNone(view._active_dialog)

    def test_sensor_page_hide_closes_owned_dialog_and_detaches_pending_metadata(self):
        with build_home(QSize(1536, 864)) as home:
            home.change_view(2)
            wait_for_home_reads(home)
            view = home.sensor_widget
            read, entered, release = self.delayed()
            with patch.object(info, "get_sensor_info", side_effect=read):
                dialog = info.SensorInfoDialog(view, "ph", defer_load=True, session_provider=view._user_id)
                self.dialogs.append(dialog)
                view._active_dialog = dialog
                self.assertTrue(entered.wait(1))
                dialog.show()
                view.hide()
                self.assertFalse(dialog._accept_results)
                self.assertFalse(dialog.isVisible())
                release.set()
                self.wait(lambda: not dialog._reader.running)
                self.assertTrue(all(field.text() == "" for field in self.fields(dialog)))
            view._active_dialog = None
            self.dialogs.remove(dialog)
            dialog.deleteLater()

    def test_cleanup_failure_does_not_escape_events_and_view_still_stops_polling(self):
        dialog = self.dialog()
        dialog.show()
        with patch.object(dialog, "stop_reads", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs(info.LOGGER, level="WARNING") as logs:
            dialog.reject()
        self.assertNotIn("SELECT", repr(logs.output))
        with build_home(QSize(1536, 864)) as home:
            home.change_view(2)
            wait_for_home_reads(home)
            view = home.sensor_widget
            # A failing boundary double must not replace the Qt signal handler
            # itself; the real event guard was exercised above via stop_reads.
            failing_dialog = SimpleNamespace(_stop_reads_safely=Mock(side_effect=RuntimeError(DIAGNOSTIC)), reject=Mock())
            view._active_dialog = failing_dialog
            with self.assertLogs("hydrobox", level="WARNING"):
                view.stop_reads()
            failing_dialog.reject.assert_called_once()
            self.assertFalse(view._freshness_timer.isActive())
            view._active_dialog = None


if __name__ == "__main__":
    unittest.main()
