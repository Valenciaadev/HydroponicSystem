"""PERF-01: crop reads are isolated; writes keep their confirmation contract."""
import unittest
from threading import Event, get_ident
from time import monotonic
from unittest.mock import patch

from PyQt5.QtCore import QTimer
from PyQt5.QtTest import QSignalSpy, QTest
from PyQt5.QtWidgets import QApplication, QDialog, QLabel, QPushButton, QWidget

from views import crop_management_view as crops


ROWS = [{"id": 7, "name": "Lechuga", "selected": True},
        {"id": 8, "name": "Espinaca", "selected": False}]
SELECTED = [{**row, "selected": row["id"] == 8} for row in ROWS]
RANGES = [{"name": "pH del agua", "min": 5.5, "max": 6.6, "unit": "pH"}]
DIAGNOSTIC = "SELECT private_field; private@example.invalid; password=synthetic-private"


class CropReadResponsivenessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.parent = QWidget()
        self.parent.current_id = 7
        self.parent.get_authenticated_user_id = lambda: self.parent.current_id
        self.views, self.dialogs, self.releases = [], [], []
        self.parent.show()
        self.app.processEvents()

    def tearDown(self):
        for release in self.releases:
            release.set()
        for dialog in self.dialogs:
            dialog.close()
            self.wait(lambda: not dialog._crop_reader.running)
        for view in self.views:
            view.close()
            self.wait(lambda: not view._reader.running and not view._selection_writer.running)
            view.deleteLater()
        self.parent.deleteLater()
        self.app.processEvents()

    def wait(self, predicate):
        deadline = monotonic() + 3
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def delayed(self, result=ROWS, fails=False):
        entered, release = Event(), Event()
        self.releases.append(release)
        def read(*args, **kwargs):
            entered.set()
            release.wait(2)
            if fails:
                raise RuntimeError(DIAGNOSTIC)
            return result
        return read, entered, release

    def view(self):
        with patch.object(crops, "get_crops", return_value=ROWS), \
             patch.object(crops, "get_sensors_data", return_value=RANGES):
            view = crops.CropManagementView(self.parent)
        self.views.append(view)
        view._defer_load = True
        view.show()
        self.app.processEvents()
        return view

    def selector(self, view):
        with patch.object(QDialog, "exec_", lambda dialog: dialog.show()):
            view.show_crop_selection_dialog()
        self.dialogs.append(view.dialog)
        return view.dialog

    def labels(self, view):
        return " ".join(label.text() for label in view.findChildren(QLabel)
                        if not label.isHidden())

    def test_constructor_catalog_and_ranges_run_off_ui_and_delivery_stays_on_ui(self):
        caller, threads = get_ident(), []
        read, entered, release = self.delayed()
        def query(**kwargs):
            self.assertEqual(kwargs, {"strict": True})
            threads.append(get_ident())
            return read()
        def ranges(crop_id, **kwargs):
            self.assertEqual(kwargs, {"strict": True})
            threads.append(get_ident())
            return RANGES
        with patch.object(crops, "get_crops", side_effect=query), \
             patch.object(crops, "get_sensors_data", side_effect=ranges) as range_query:
            before = monotonic()
            view = crops.CropManagementView(self.parent, defer_load=True)
            self.views.append(view)
            self.assertLess(monotonic() - before, 0.5)
            self.assertTrue(entered.wait(1))
            self.assertIsNone(view._loaded_crops)
            self.assertFalse(view.refresh_button.isEnabled())
            ticks = []
            timer = QTimer()
            timer.timeout.connect(lambda: ticks.append(get_ident()))
            timer.start(5)
            QTest.qWait(80)
            timer.stop()
            self.assertGreaterEqual(len(ticks), 3)
            self.assertEqual(set(ticks), {caller})
            applied, original = [], view._catalog_loaded
            view._catalog_loaded = lambda *args, **kwargs: (applied.append(get_ident()), original(*args, **kwargs))
            release.set()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(range_query.call_count, len(ROWS))
        self.assertTrue(all(thread != caller for thread in threads))
        self.assertEqual(applied, [caller])
        self.assertEqual(view._loaded_crops, ROWS)
        self.assertEqual(set(view.details_frames), {7, 8})
        self.assertTrue(view.refresh_button.isEnabled())

    def test_refresh_coalesces_and_never_renders_discarded_snapshot(self):
        view = self.view()
        read, entered, release = self.delayed(SELECTED)
        applied, original = [], view._catalog_loaded
        view._catalog_loaded = lambda snapshot, owner, **kwargs: (applied.append(snapshot[0]), original(snapshot, owner, **kwargs))
        with patch.object(crops, "get_crops") as query, \
             patch.object(crops, "get_sensors_data", return_value=RANGES):
            query.side_effect = lambda **kwargs: read() if query.call_count == 1 else ROWS
            view.load_crops_async()
            self.assertTrue(entered.wait(1))
            for _ in range(3):
                view.load_crops_async()
            self.assertEqual(query.call_count, 1)
            release.set()
            self.wait(lambda: not view._reader.running and not view._catalog_again)
        self.assertEqual(query.call_count, 2)
        self.assertEqual(applied, [ROWS])

    def test_identity_change_discards_success_and_failure(self):
        view = self.view()
        for fails in (False, True):
            self.parent.current_id = 7
            read, entered, release = self.delayed(fails=fails)
            with patch.object(crops, "get_crops", side_effect=read), \
                 patch.object(crops, "get_sensors_data", return_value=RANGES):
                view.load_crops_async()
            self.assertTrue(entered.wait(1))
            self.parent.current_id = 9
            release.set()
            self.wait(lambda: not view._reader.running)
            self.assertIsNone(view._loaded_crops)
            self.assertEqual(view._catalog_status, "idle")
            self.assertEqual(view.details_frames, {})

    def test_hide_discards_read_and_show_loads_fresh_snapshot(self):
        view = self.view()
        read, entered, release = self.delayed()
        with patch.object(crops, "get_crops", side_effect=read), \
             patch.object(crops, "get_sensors_data", return_value=RANGES):
            view.load_crops_async()
        self.assertTrue(entered.wait(1))
        view.hide()
        release.set()
        self.wait(lambda: not view._reader.running)
        self.assertIsNone(view._loaded_crops)
        with patch.object(crops, "get_crops", return_value=SELECTED) as query, \
             patch.object(crops, "get_sensors_data", return_value=RANGES):
            view.show()
            self.wait(lambda: not view._reader.running)
        query.assert_called_once_with(strict=True)
        self.assertEqual(view._loaded_crops, SELECTED)

    def test_error_is_bounded_not_empty_and_explicit_retry_recovers(self):
        view = self.view()
        with patch.object(crops, "get_crops", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs(crops.LOGGER, level="ERROR") as logs:
            view.load_crops_async()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(view._catalog_status, "error")
        self.assertIn("No se pudo cargar", self.labels(view))
        for private in ("SELECT", "private@example.invalid", "synthetic-private"):
            self.assertNotIn(private, repr(logs.output) + self.labels(view))
        with patch.object(crops, "get_crops", return_value=[]):
            view.refresh_button.click()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(view._loaded_crops, [])
        self.assertEqual(view._catalog_status, "ready")
        self.assertIn("No hay cultivos", self.labels(view))

    def test_range_failure_keeps_catalog_without_inventing_zero_limits(self):
        view = self.view()
        with patch.object(crops, "get_crops", return_value=ROWS), \
             patch.object(crops, "get_sensors_data", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs(crops.LOGGER, level="ERROR") as logs:
            view.load_crops_async()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(view._loaded_crops, ROWS)
        view.details_frames[7].show()
        self.assertIn("No se pudieron cargar los rangos", self.labels(view))
        self.assertFalse(view.findChildren(QLabel, "range_values"))
        self.assertNotIn("SELECT", repr(logs.output))

    def test_partial_render_failure_clears_catalog_and_allows_retry(self):
        view = self.view()
        with patch.object(crops, "get_crops", return_value=ROWS), \
             patch.object(crops, "get_sensors_data", return_value=RANGES), \
             patch.object(view, "add_crop_card", side_effect=ValueError(DIAGNOSTIC)), \
             self.assertLogs(crops.LOGGER, level="ERROR"):
            view.load_crops_async()
            self.wait(lambda: not view._reader.running)
        self.assertIsNone(view._loaded_crops)
        self.assertEqual(view.details_frames, {})
        self.assertTrue(view.refresh_button.isEnabled())

    def test_selector_read_is_nonblocking_and_closed_dialog_cannot_receive_result(self):
        view = self.view()
        read, entered, release = self.delayed()
        with patch.object(crops, "get_crops", side_effect=read):
            dialog = self.selector(view)
        self.assertTrue(entered.wait(1))
        ticks = []
        QTimer.singleShot(0, lambda: ticks.append(True))
        QTest.qWait(30)
        self.assertEqual(ticks, [True])
        dialog.close()
        release.set()
        self.wait(lambda: not dialog._crop_reader.running)
        self.assertFalse(any(button.text() == "Lechuga" for button in dialog.findChildren(QPushButton)))

    def test_reopened_selector_owns_its_result_not_the_previous_dialog(self):
        view = self.view()
        read, entered, release = self.delayed(SELECTED)
        with patch.object(crops, "get_crops", side_effect=read):
            old = self.selector(view)
        self.assertTrue(entered.wait(1))
        old.close()
        with patch.object(crops, "get_crops", return_value=ROWS):
            current = self.selector(view)
            self.wait(lambda: not current._crop_reader.running)
        release.set()
        self.wait(lambda: not old._crop_reader.running)
        selected = [button.text() for button in current.findChildren(QPushButton) if button.isChecked()]
        self.assertEqual(selected, ["Lechuga"])

    def test_selector_failure_is_inline_and_identity_failure_does_not_leave_loading(self):
        view = self.view()
        with patch.object(crops, "get_crops", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs(crops.LOGGER, level="ERROR") as logs:
            dialog = self.selector(view)
            self.wait(lambda: not dialog._crop_reader.running)
        self.assertIn("No se pudo cargar", self.labels(dialog))
        self.assertNotIn("SELECT", repr(logs.output) + self.labels(dialog))
        dialog.close()
        with patch.object(self.parent, "get_authenticated_user_id", side_effect=RuntimeError(DIAGNOSTIC)), \
             patch.object(crops, "get_crops") as query, \
             self.assertLogs(crops.LOGGER, level="ERROR"):
            dialog = self.selector(view)
        query.assert_not_called()
        self.assertIn("No se pudo cargar", self.labels(dialog))

    def test_delayed_ranges_also_keep_ui_alive(self):
        view = self.view()
        read, entered, release = self.delayed(RANGES)
        with patch.object(crops, "get_crops", return_value=ROWS), \
             patch.object(crops, "get_sensors_data", side_effect=read):
            view.load_crops_async()
            self.assertTrue(entered.wait(1))
            ticks = []
            QTimer.singleShot(0, lambda: ticks.append(True))
            QTest.qWait(30)
            self.assertEqual(ticks, [True])
            self.assertIsNone(view._loaded_crops)
            release.set()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(view._loaded_crops, ROWS)

    def test_confirmed_write_waits_for_async_refresh_without_optimistic_emit(self):
        view = self.view()
        read, entered, release = self.delayed(SELECTED)
        spy = QSignalSpy(view.crop_changed)
        with patch.object(view, "_queue_crop_selection") as queue, \
             patch.object(crops, "update_crop_selection", return_value=True) as write, \
             patch.object(crops, "get_crops", side_effect=read), \
             patch.object(crops, "get_sensors_data", return_value=RANGES):
            view.handle_crop_selection(8)
            view.handle_crop_selection(8)
            queue.assert_called_once()
            queue.call_args.args[0]()
            self.wait(entered.is_set)
            self.assertEqual(len(spy), 0)
            self.assertTrue(view._selection_pending)
            release.set()
            self.wait(lambda: not view._reader.running and not view._selection_writer.running)
        write.assert_called_once_with(8)
        self.assertEqual(list(spy), [[8]])
        self.assertEqual(view._loaded_crops, SELECTED)
        self.assertFalse(view._selection_pending)

    def test_refresh_failure_does_not_claim_rollback_or_retry_mutation(self):
        view = self.view()
        for confirmed in (False, True):
            spy = QSignalSpy(view.crop_changed)
            with patch.object(crops, "update_crop_selection", return_value=confirmed) as write, \
                 patch.object(crops, "get_crops", side_effect=RuntimeError(DIAGNOSTIC)), \
                 self.assertLogs(crops.LOGGER, level="ERROR"):
                view._selection_pending = True
                view.finalize_db_update(8)
                self.wait(lambda: not view._reader.running)
            write.assert_called_once_with(8)
            self.assertEqual(len(spy), int(confirmed))
            self.assertIn("se guardó" if confirmed else "No se pudo confirmar", view.selection_notice.text())
            self.assertNotIn("revert", view.selection_notice.text())
            self.assertTrue(view.select_crop_button.isEnabled())

    def test_discarded_old_read_cannot_release_guard_before_queued_write(self):
        view = self.view()
        read, entered, release = self.delayed()
        with patch.object(crops, "get_crops", side_effect=read), \
             patch.object(crops, "get_sensors_data", return_value=RANGES):
            view.load_crops_async()
        self.assertTrue(entered.wait(1))
        with patch.object(view, "_queue_crop_selection") as queue:
            view.handle_crop_selection(8)
            release.set()
            self.wait(lambda: not view._reader.running)
            self.assertTrue(view._selection_pending)
            view.handle_crop_selection(8)
            queue.assert_called_once()
        with patch.object(crops, "update_crop_selection", return_value=True) as write, \
             patch.object(crops, "get_crops", return_value=SELECTED), \
             patch.object(crops, "get_sensors_data", return_value=RANGES):
            queue.call_args.args[0]()
            self.wait(lambda: not view._reader.running and not view._selection_writer.running)
        write.assert_called_once_with(8)

    def test_queued_write_is_not_executed_after_identity_change(self):
        view = self.view()
        with patch.object(view, "_queue_crop_selection") as queue, \
             patch.object(crops, "update_crop_selection") as write:
            view.handle_crop_selection(8)
            self.parent.current_id = 9
            queue.call_args.args[0]()
        write.assert_not_called()
        self.assertFalse(view._selection_pending)

    def test_confirmed_write_does_not_emit_to_new_identity(self):
        view = self.view()
        spy = QSignalSpy(view.crop_changed)
        read, entered, release = self.delayed(SELECTED)
        with patch.object(crops, "update_crop_selection", return_value=True) as write, \
             patch.object(crops, "get_crops", side_effect=read), \
             patch.object(crops, "get_sensors_data", return_value=RANGES):
            view._selection_pending = True
            view.finalize_db_update(8)
        self.assertTrue(entered.wait(1))
        self.parent.current_id = 9
        release.set()
        self.wait(lambda: not view._reader.running)
        write.assert_called_once_with(8)
        self.assertEqual(len(spy), 0)
        self.assertIsNone(view._loaded_crops)


    def test_timer_updates_selection_and_ranges_and_keeps_expanded_crop(self):
        view = self.view()
        with patch.object(crops, "get_crops", return_value=ROWS), \
             patch.object(crops, "get_sensors_data", return_value=RANGES):
            view.load_crops_async()
            self.wait(lambda: not view._reader.running)
        view.toggle_details(7)
        card = view.details_frames[7]
        with patch.object(crops, "get_crops", return_value=ROWS), \
             patch.object(crops, "get_sensors_data", return_value=RANGES):
            view._auto_refresh_timer.timeout.emit()
            self.wait(lambda: not view._reader.running)
        self.assertIs(view.details_frames[7], card)
        updated = [{**row, "max": 7.2} for row in RANGES]
        with patch.object(crops, "get_crops", return_value=SELECTED), \
             patch.object(crops, "get_sensors_data", return_value=updated):
            view._auto_refresh_timer.start(20)
            self.wait(lambda: view._loaded_crops == SELECTED)
            view._auto_refresh_timer.stop()
        self.assertEqual(view.current_expanded, 7)
        self.assertTrue(view.details_frames[7].isVisible())
        self.assertEqual(view._range_snapshots[7], updated)
        self.assertIn("7.2", self.labels(view))

    def test_slow_poll_and_late_selector_do_not_clear_cards_or_queue_reads(self):
        view = self.view()
        for fails in (False, True):
            read, entered, release = self.delayed(SELECTED, fails=fails)
            with patch.object(crops, "get_crops", side_effect=read) as query, \
                 patch.object(crops, "get_sensors_data", return_value=RANGES):
                view._auto_refresh_timer.timeout.emit()
                self.assertTrue(entered.wait(1))
                for _ in range(10):
                    view._auto_refresh_timer.timeout.emit()
                self.assertFalse(view._catalog_again)
                self.assertEqual(view._loaded_crops, ROWS)
                view.dialog = QDialog(view)
                view.dialog.show()
                release.set()
                self.wait(lambda: not view._reader.running)
                self.assertEqual(view._loaded_crops, ROWS)
                self.assertTrue(view.dialog.isVisible())
                view.dialog.close()
            query.assert_called_once_with(strict=True)
        view._selection_pending = True
        with patch.object(crops, "get_crops") as query:
            view._auto_refresh_timer.timeout.emit()
        query.assert_not_called()
        view._selection_pending = False

    def test_failed_poll_recovers_and_hidden_crop_page_does_not_poll(self):
        view = self.view()
        with patch.object(crops, "get_crops", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs(crops.LOGGER, level="ERROR"):
            view._auto_refresh_timer.timeout.emit()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(view._catalog_status, "error")
        with patch.object(crops, "get_crops", return_value=ROWS) as query, \
             patch.object(crops, "get_sensors_data", return_value=RANGES):
            view._auto_refresh_timer.timeout.emit()
            self.wait(lambda: not view._reader.running)
            self.assertEqual(view._catalog_status, "ready")
            query.reset_mock()
            view.hide()
            view._auto_refresh_timer.timeout.emit()
        query.assert_not_called()
        self.assertFalse(view._auto_refresh_timer.isActive())


    def test_session_change_during_crop_poll_discards_old_catalog(self):
        for fails in (False, True):
            self.parent.current_id = 7
            view = self.view()
            read, entered, release = self.delayed(SELECTED, fails=fails)
            with patch.object(crops, "get_crops", side_effect=read), \
                 patch.object(crops, "get_sensors_data", return_value=RANGES):
                view._auto_refresh_timer.timeout.emit()
                self.assertTrue(entered.wait(1))
                self.parent.current_id = 9
                release.set()
                self.wait(lambda: not view._reader.running)
            self.assertIsNone(view._loaded_crops)
            self.assertIsNone(view._range_snapshots)
            self.assertEqual(view._catalog_status, "idle")


if __name__ == "__main__":
    unittest.main()
