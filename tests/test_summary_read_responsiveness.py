"""PERF-01: selected crop/ranges have UI-owned generations, not UI SQL."""
import unittest
from contextlib import ExitStack
from threading import Event, get_ident
from time import monotonic
from unittest.mock import patch

from PyQt5.QtCore import QSize, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLabel, QWidget

from views import summary_view as summary
from tests.test_visual_review import build_home, wait_for_home_reads


CATALOG = [{"id": 7, "name": "Lechuga", "selected": 1},
           {"id": 8, "name": "Espinaca", "selected": 0}]
RANGES = [{"key": "ph", "min": 5.5, "max": 6.5, "unit": "pH"}]
DIAGNOSTIC = "SELECT private_field; private@example.invalid; password=synthetic-private"


class SummaryReadResponsivenessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.parent = QWidget()
        self.parent.current_id = 7
        self.parent.get_authenticated_user_id = lambda: self.parent.current_id
        self.views, self.releases = [], []
        self.patches = ExitStack()
        self.patches.enter_context(patch.object(summary, "create_bar_graph", side_effect=lambda: QLabel("Graph")))
        self.patches.enter_context(patch.object(summary, "create_line_graph", side_effect=lambda: QLabel("Graph")))
        self.parent.show()

    def tearDown(self):
        for release in self.releases:
            release.set()
        for view in self.views:
            view.close()
            self.wait(lambda: not view._range_reader.running)
            view.deleteLater()
        self.parent.deleteLater()
        self.app.processEvents()
        self.patches.close()

    def wait(self, predicate):
        deadline = monotonic() + 3
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def delayed(self, value, *, fails=False, timeout=2):
        entered, release = Event(), Event()
        self.releases.append(release)
        def query(*args, **kwargs):
            entered.set()
            release.wait(timeout)
            if fails:
                raise RuntimeError(DIAGNOSTIC)
            return value
        return query, entered, release

    def view(self):
        with patch.object(summary, "get_crops", return_value=CATALOG), \
             patch.object(summary, "get_sensors_data", return_value=RANGES):
            view = summary.SummaryView(self.parent, defer_load=True)
            self.views.append(view)
            view.show()
            self.wait(lambda: not view._range_reader.running)
        return view

    def test_delayed_constructor_reads_run_in_worker_and_deliver_to_ui(self):
        self._assert_constructor_read_is_responsive()

    def test_delayed_heartbeat_still_proves_ui_liveness_while_query_is_held(self):
        original = QTimer.start
        def delayed_start(timer, *args):
            # Reproduce a timer arriving beyond the old fixed 80 ms window.
            # Keep the real event loop, blocked query and Qt thread assertions.
            return original(timer, 160) if args == (5,) else original(timer, *args)
        with patch.object(QTimer, "start", delayed_start):
            self._assert_constructor_read_is_responsive()

    def _assert_constructor_read_is_responsive(self):
        caller, workers = get_ident(), []
        read, entered, release = self.delayed(CATALOG, timeout=5)
        query_finished = Event()
        def query(**kwargs):
            self.assertEqual(kwargs, {"strict": True})
            workers.append(get_ident())
            try:
                return read()
            finally:
                query_finished.set()
        def ranges(crop_id, **kwargs):
            self.assertEqual(crop_id, 7)
            self.assertEqual(kwargs, {"strict": True})
            workers.append(get_ident())
            return RANGES
        with patch.object(summary, "get_crops", side_effect=query), \
             patch.object(summary, "get_sensors_data", side_effect=ranges):
            before = monotonic()
            view = summary.SummaryView(self.parent, defer_load=True)
            self.views.append(view)
            self.assertLess(monotonic() - before, 0.5)
            self.assertTrue(entered.wait(1))
            self.assertEqual(view.ideal_ranges, {})
            self.assertIn("Consultando", view.tooltips_dict["Nivel pH del agua"])
            ticks = []
            timer = QTimer()
            timer.timeout.connect(lambda: ticks.append((get_ident(), not query_finished.is_set())))
            timer.start(5)
            try:
                self.wait(lambda: any(thread == caller and blocked for thread, blocked in ticks))
            finally:
                timer.stop()
            self.assertTrue(any(thread == caller and blocked for thread, blocked in ticks),
                            "Qt debe procesar un evento mientras la consulta sigue bloqueada")
            self.assertEqual({thread for thread, _ in ticks}, {caller})
            applied, original = [], view._build_tooltips_from_sensors_data
            view._build_tooltips_from_sensors_data = lambda *args: (applied.append(get_ident()), original(*args))
            release.set()
            self.wait(lambda: not view._range_reader.running)
        self.assertTrue(all(thread != caller for thread in workers))
        self.assertEqual(applied, [caller])
        self.assertEqual(view.ideal_ranges["Nivel pH del agua"], (5.5, 6.5))

    def test_delayed_ranges_keep_event_loop_alive_and_old_limits_are_removed(self):
        view = self.view()
        read, entered, release = self.delayed(RANGES)
        with patch.object(summary, "get_crops", return_value=CATALOG), \
             patch.object(summary, "get_sensors_data", side_effect=read):
            view.on_crop_changed(8)
            self.assertTrue(entered.wait(1))
            self.assertEqual(view.ideal_ranges, {})
            self.assertFalse(view.range_refresh_button.isEnabled())
            ticks = []
            QTimer.singleShot(0, lambda: ticks.append(True))
            QTest.qWait(30)
            self.assertEqual(ticks, [True])
            release.set()
            self.wait(lambda: not view._range_reader.running)
        self.assertIn("Espinaca", view.tooltips_dict["Nivel pH del agua"])

    def test_newer_crop_requests_coalesce_and_old_limits_never_return(self):
        view = self.view()
        read, entered, release = self.delayed(CATALOG)
        applied, original = [], view._build_tooltips_from_sensors_data
        view._build_tooltips_from_sensors_data = lambda name, rows: (applied.append(name), original(name, rows))
        with patch.object(summary, "get_crops") as query, \
             patch.object(summary, "get_sensors_data", return_value=RANGES) as ranges:
            query.side_effect = lambda **kwargs: read() if query.call_count == 1 else CATALOG
            view.refresh_ranges_async(7)
            self.assertTrue(entered.wait(1))
            for _ in range(3):
                view.on_crop_changed(8)
            self.assertEqual(query.call_count, 1)
            release.set()
            self.wait(lambda: not view._range_reader.running and not view._range_pending)
        self.assertEqual(query.call_count, 2)
        self.assertEqual(applied, ["Espinaca"])
        self.assertEqual([call.args[0] for call in ranges.call_args_list], [7, 8])

    def test_identity_change_discards_success_and_failure(self):
        view = self.view()
        for fails in (False, True):
            self.parent.current_id = 7
            read, entered, release = self.delayed(CATALOG, fails=fails)
            with patch.object(summary, "get_crops", side_effect=read), \
                 patch.object(summary, "get_sensors_data", return_value=RANGES):
                view.refresh_ranges_async()
            self.assertTrue(entered.wait(1))
            self.parent.current_id = 9
            release.set()
            self.wait(lambda: not view._range_reader.running)
            self.assertEqual(view.ideal_ranges, {})
            self.assertEqual(view._range_status, "idle")

    def test_hide_and_hidden_crop_change_do_not_present_old_or_launch_extra_read(self):
        view = self.view()
        read, entered, release = self.delayed(CATALOG)
        with patch.object(summary, "get_crops", side_effect=read) as query, \
             patch.object(summary, "get_sensors_data", return_value=RANGES):
            view.refresh_ranges_async()
            self.assertTrue(entered.wait(1))
            view.hide()
            view.on_crop_changed(8)
            release.set()
            self.wait(lambda: not view._range_reader.running)
        query.assert_called_once_with(strict=True)
        self.assertEqual(view.ideal_ranges, {})
        selected = [{**crop, "selected": crop["id"] == 8} for crop in CATALOG]
        with patch.object(summary, "get_crops", return_value=selected) as query, \
             patch.object(summary, "get_sensors_data", return_value=RANGES):
            view.show()
            self.wait(lambda: not view._range_reader.running)
        query.assert_called_once_with(strict=True)
        self.assertIn("Espinaca", view.tooltips_dict["Nivel pH del agua"])

    def test_close_detaches_inflight_result_without_cancelling_sql_slot(self):
        view = self.view()
        read, entered, release = self.delayed(CATALOG)
        with patch.object(summary, "get_crops", side_effect=read), \
             patch.object(summary, "get_sensors_data", return_value=RANGES):
            view.refresh_ranges_async()
            self.assertTrue(entered.wait(1))
            view.close()
            self.assertTrue(view._range_reader.running)
            release.set()
            self.wait(lambda: not view._range_reader.running)
        self.assertEqual(view.ideal_ranges, {})
        self.assertEqual(view._range_status, "idle")

    def test_read_failure_is_bounded_and_explicit_retry_recovers(self):
        view = self.view()
        for target in ("get_crops", "get_sensors_data"):
            with patch.object(summary, "get_crops", return_value=CATALOG), \
                 patch.object(summary, "get_sensors_data", return_value=RANGES), \
                 patch.object(summary, target, side_effect=RuntimeError(DIAGNOSTIC)), \
                 self.assertLogs(summary.LOGGER, level="ERROR") as logs:
                view.refresh_ranges_async()
                self.wait(lambda: not view._range_reader.running)
            self.assertEqual(view._range_status, "error")
            self.assertEqual(view.ideal_ranges, {})
            self.assertIn("reintentar", view.range_refresh_button.toolTip())
            for private in ("SELECT", "private@example.invalid", "synthetic-private"):
                self.assertNotIn(private, repr(logs.output) + str(view.tooltips_dict))
        with patch.object(summary, "get_crops", return_value=CATALOG), \
             patch.object(summary, "get_sensors_data", return_value=RANGES):
            view.range_refresh_button.click()
            self.wait(lambda: not view._range_reader.running)
        self.assertEqual(view._range_status, "ready")

    def test_failed_catalog_or_ranges_recovers_on_existing_timer_without_click(self):
        view = self.view()
        for target in ("get_crops", "get_sensors_data"):
            with patch.object(summary, "get_crops", return_value=CATALOG), \
                 patch.object(summary, "get_sensors_data", return_value=RANGES), \
                 patch.object(summary, target, side_effect=RuntimeError(DIAGNOSTIC)), \
                 self.assertLogs(summary.LOGGER, level="ERROR"):
                view.refresh_ranges_async()
                self.wait(lambda: not view._range_reader.running)
            self.assertEqual(view._range_status, "error")
            self.assertIn("automáticamente", view.tooltips_dict["Nivel pH del agua"])
            with patch.object(summary, "get_crops", return_value=CATALOG), \
                 patch.object(summary, "get_sensors_data", return_value=RANGES):
                view.freshness_timer.start(20)
                self.wait(lambda: view._range_status == "ready" and not view._range_reader.running)
                view.freshness_timer.stop()
            self.assertEqual(view.ideal_ranges["Nivel pH del agua"], (5.5, 6.5))

    def test_retry_tick_does_not_cancel_slow_query_or_poll_healthy_ranges(self):
        view = self.view()
        with patch.object(summary, "get_crops") as query:
            view.freshness_timer.timeout.emit()
        query.assert_not_called()
        with patch.object(summary, "get_crops", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs(summary.LOGGER, level="ERROR"):
            view.refresh_ranges_async()
            self.wait(lambda: not view._range_reader.running)
        read, entered, release = self.delayed(CATALOG)
        with patch.object(summary, "get_crops", side_effect=read) as query, \
             patch.object(summary, "get_sensors_data", return_value=RANGES):
            view.freshness_timer.timeout.emit()
            self.assertTrue(entered.wait(1))
            generation = view._range_generation
            for _ in range(10):
                view.freshness_timer.timeout.emit()
            self.assertEqual(view._range_generation, generation)
            self.assertFalse(view._range_pending)
            release.set()
            self.wait(lambda: not view._range_reader.running)
        query.assert_called_once_with(strict=True)

    def test_failed_ranges_do_not_retry_after_hide_or_stop(self):
        for operation in ("hide", "stop_range_reads"):
            view = self.view()
            with patch.object(summary, "get_crops", side_effect=RuntimeError(DIAGNOSTIC)), \
                 self.assertLogs(summary.LOGGER, level="ERROR"):
                view.refresh_ranges_async()
                self.wait(lambda: not view._range_reader.running)
            getattr(view, operation)()
            with patch.object(summary, "get_crops") as query:
                view.freshness_timer.timeout.emit()
            query.assert_not_called()

    def test_absent_current_or_requested_crop_does_not_invent_limits(self):
        view = self.view()
        for target in (None, 8):
            with patch.object(summary, "get_crops", return_value=[]), \
                 patch.object(summary, "get_sensors_data") as query:
                view.refresh_ranges_async(target)
                self.wait(lambda: not view._range_reader.running)
            query.assert_not_called()
            self.assertEqual(view._range_status, "empty")
            self.assertEqual(view.ideal_ranges, {})
            self.assertNotIn("Consultando", view.tooltips_dict["Nivel pH del agua"])
            with patch.object(summary, "get_crops") as retry:
                view.freshness_timer.timeout.emit()
            retry.assert_not_called()

    def test_partial_presentation_failure_discards_new_ranges(self):
        view = self.view()
        def fail(*args):
            view.ideal_ranges = {"Nivel pH del agua": (0, 0)}
            raise ValueError(DIAGNOSTIC)
        with patch.object(summary, "get_crops", return_value=CATALOG), \
             patch.object(summary, "get_sensors_data", return_value=RANGES), \
             patch.object(view, "_build_tooltips_from_sensors_data", side_effect=fail), \
             self.assertLogs(summary.LOGGER, level="ERROR"):
            view.refresh_ranges_async()
            self.wait(lambda: not view._range_reader.running)
        self.assertEqual(view.ideal_ranges, {})
        self.assertTrue(view.range_refresh_button.isEnabled())

    def test_sync_compatibility_invalidates_pending_async_delivery(self):
        view = self.view()
        read, entered, release = self.delayed(CATALOG)
        with patch.object(summary, "get_crops", side_effect=read), \
             patch.object(summary, "get_sensors_data", return_value=RANGES):
            view.refresh_ranges_async(7)
        self.assertTrue(entered.wait(1))
        with patch.object(summary, "get_crops", return_value=CATALOG), \
             patch.object(summary, "get_sensors_data", return_value=RANGES):
            view.refresh_ideal_ranges_from_db(8)
        release.set()
        self.wait(lambda: not view._range_reader.running)
        self.assertIn("Espinaca", view.tooltips_dict["Nivel pH del agua"])

    def test_home_both_roles_use_deferred_reader_and_close_clears_hidden_summary(self):
        for admin in (False, True):
            with build_home(QSize(1536, 864), is_admin=admin) as home:
                self.assertTrue(home.summary_widget._defer_ranges)
                home.change_view(1)
                home.close()
                self.assertFalse(home.summary_widget._range_accept)
                self.assertEqual(home.summary_widget.ideal_ranges, {})

    def test_qa_waits_for_crop_reload_before_expanding_details(self):
        with build_home(QSize(1536, 864)) as home:
            home.change_view(5)
            wait_for_home_reads(home)
            home.change_view(0)
            home.change_view(5)
            wait_for_home_reads(home)
            home.crop_management_widget.toggle_details(1)
            self.app.processEvents()
            self.assertEqual(home.crop_management_widget.current_expanded, 1)
            self.assertTrue(home.crop_management_widget.details_frames[1].isVisible())

    def test_home_read_cleanup_failure_does_not_skip_camera_cleanup(self):
        with build_home(QSize(1536, 864)) as home:
            with patch.object(home.summary_widget, "stop_range_reads", side_effect=RuntimeError(DIAGNOSTIC)), \
                 patch.object(home.summary_widget, "release_camera") as cleanup, \
                 self.assertLogs("hydrobox", level="WARNING") as logs:
                home.close()
            cleanup.assert_called_once()
            self.assertNotIn("SELECT", repr(logs.output))


if __name__ == "__main__":
    unittest.main()
