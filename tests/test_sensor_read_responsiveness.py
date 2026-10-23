"""PERF-01: lazy catalog/telemetry and truthful, session-owned sensor reads."""
import unittest
from threading import Event, get_ident
from time import monotonic
from unittest.mock import patch

from PyQt5.QtCore import QSize, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QWidget

from services.operational_status import OperationalStatusService
from tests.test_operational_status_views import FakeMeasurements, NOW
from tests.test_visual_review import build_home, wait_for_home_reads
from views import sensor_view as sensors


CATALOG = [{"key": "ph", "name": "pH del agua", "unit": "pH"}]
DIAGNOSTIC = "SELECT private_field; private@example.invalid; password=synthetic-private"


class SensorReadResponsivenessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.parent = QWidget()
        self.parent.current_id = 7
        self.parent.get_authenticated_user_id = lambda: self.parent.current_id
        self.parent.show()
        self.views, self.releases = [], []
        self.repository = FakeMeasurements()
        self.status_service = OperationalStatusService(now_utc=lambda: NOW)

    def tearDown(self):
        for release in self.releases:
            release.set()
        for view in self.views:
            view.close()
            self.wait(lambda: not view._status_reader.running)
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
        def read(*args, **kwargs):
            entered.set()
            release.wait(2)
            if fails:
                raise RuntimeError(DIAGNOSTIC)
            return value
        return read, entered, release

    def view(self, *, show=True):
        view = sensors.SensorView(self.parent, measurement_repository=self.repository,
                                  status_service=self.status_service, defer_load=True)
        self.views.append(view)
        if show:
            with patch.object(sensors, "get_sensors_catalog", return_value=CATALOG):
                view.show()
                self.wait(lambda: not view._status_reader.running)
        return view

    def test_lazy_constructor_has_no_queries_and_delayed_catalog_keeps_ui_alive(self):
        read, entered, release = self.delayed(CATALOG)
        catalog_returned = Event()
        workers, caller = [], get_ident()
        def catalog(**kwargs):
            self.assertEqual(kwargs, {"strict": True})
            workers.append(get_ident())
            try:
                return read()
            finally:
                catalog_returned.set()
        def latest():
            workers.append(get_ident())
            return self.repository.readings
        with patch.object(sensors, "get_sensors_catalog", side_effect=catalog) as query, \
             patch.object(self.repository, "get_latest_readings", side_effect=latest) as readings:
            before = monotonic()
            view = self.view(show=False)
            self.assertLess(monotonic() - before, 0.5)
            query.assert_not_called()
            readings.assert_not_called()
            self.assertFalse(view._freshness_timer.isActive())
            view.show()
            self.assertTrue(entered.wait(1))
            self.assertEqual(view._sensor_widgets, {})
            ticks = []
            timer = QTimer()
            timer.timeout.connect(lambda: ticks.append(get_ident()))
            timer.start(5)
            try:
                self.wait(lambda: len(ticks) >= 3)
            finally:
                timer.stop()
            self.assertGreaterEqual(len(ticks), 3)
            self.assertFalse(catalog_returned.is_set(), "Heartbeats must occur while catalog I/O is still blocked")
            self.assertEqual(set(ticks), {caller})
            applied, original = [], view._apply_readings
            view._apply_readings = lambda rows: (applied.append(get_ident()), original(rows))
            release.set()
            self.wait(lambda: not view._status_reader.running)
        self.assertTrue(all(thread != caller for thread in workers))
        self.assertEqual(applied, [caller])
        self.assertEqual(view._sensor_widgets["ph"]["reading"].text(), "0 pH")
        self.assertTrue(view._freshness_timer.isActive())

    def test_delayed_telemetry_keeps_event_loop_alive_without_old_current_labels(self):
        view = self.view()
        read, entered, release = self.delayed(self.repository.readings)
        with patch.object(self.repository, "get_latest_readings", side_effect=read):
            view.refresh_freshness_async()
            self.assertTrue(entered.wait(1))
            self.assertNotIn("Actualizada", view._sensor_widgets["ph"]["freshness"].text())
            ticks = []
            QTimer.singleShot(0, lambda: ticks.append(True))
            QTest.qWait(30)
            self.assertEqual(ticks, [True])
            release.set()
            self.wait(lambda: not view._status_reader.running)
        self.assertEqual(view._sensor_widgets["ph"]["reading"].text(), "0 pH")

    def test_timer_ticks_do_not_cancel_inflight_read_or_create_a_backlog(self):
        view = self.view()
        read, entered, release = self.delayed(self.repository.readings)
        with patch.object(self.repository, "get_latest_readings", side_effect=read) as query:
            view.refresh_freshness_async()
            self.assertTrue(entered.wait(1))
            generation = view._read_generation
            for _ in range(3):
                view._freshness_timer.timeout.emit()
            self.assertEqual(view._read_generation, generation)
            self.assertEqual(query.call_count, 1)
            release.set()
            self.wait(lambda: not view._status_reader.running)
        query.assert_called_once()
        self.assertEqual(view._sensor_widgets["ph"]["reading"].text(), "0 pH")

    def test_explicit_refresh_coalesces_and_does_not_apply_old_reading(self):
        view = self.view()
        old = {"ph": {**self.repository.readings["ph"], "value": 99}}
        read, entered, release = self.delayed(old)
        applied, original = [], view._apply_readings
        view._apply_readings = lambda rows: (applied.append(rows), original(rows))
        with patch.object(sensors, "get_sensors_catalog", return_value=CATALOG) as catalog, \
             patch.object(self.repository, "get_latest_readings") as query:
            query.side_effect = lambda: read() if query.call_count == 1 else self.repository.readings
            view.refresh_freshness_async()
            self.assertTrue(entered.wait(1))
            for _ in range(3):
                view.refresh_sensors_async()
            self.assertEqual(query.call_count, 1)
            release.set()
            self.wait(lambda: not view._status_reader.running and not view._pending_read)
        catalog.assert_called_once_with(strict=True)
        self.assertEqual(query.call_count, 2)
        self.assertEqual(applied, [self.repository.readings])

    def test_identity_change_discards_delayed_success_and_failure(self):
        view = self.view()
        for fails in (False, True):
            self.parent.current_id = 7
            read, entered, release = self.delayed(CATALOG, fails=fails)
            with patch.object(sensors, "get_sensors_catalog", side_effect=read):
                view.refresh_sensors_async()
            self.assertTrue(entered.wait(1))
            self.parent.current_id = 9
            release.set()
            self.wait(lambda: not view._status_reader.running)
            self.assertEqual(view._sensor_widgets, {})
            self.assertFalse(view._freshness_timer.isActive())
            self.assertEqual(view.telemetry_status_banner.state_label.text(), "Mediciones pendientes")

    def test_hide_stops_poll_and_delivery_then_show_loads_fresh_catalog(self):
        view = self.view()
        read, entered, release = self.delayed(self.repository.readings)
        with patch.object(self.repository, "get_latest_readings", side_effect=read) as query:
            view.refresh_freshness_async()
            self.assertTrue(entered.wait(1))
            view.hide()
            self.assertFalse(view._freshness_timer.isActive())
            view._freshness_timer.timeout.emit()
            self.assertTrue(view._status_reader.running)
            release.set()
            self.wait(lambda: not view._status_reader.running)
        query.assert_called_once()
        self.assertEqual(view._sensor_widgets, {})
        with patch.object(sensors, "get_sensors_catalog", return_value=CATALOG) as query:
            view.show()
            self.wait(lambda: not view._status_reader.running)
        query.assert_called_once_with(strict=True)
        self.assertTrue(view._freshness_timer.isActive())

    def test_catalog_failure_is_not_empty_and_timer_recovers_without_click(self):
        view = self.view()
        with patch.object(sensors, "get_sensors_catalog", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs(sensors.LOGGER, level="ERROR") as logs:
            view.refresh_sensors_async()
            self.wait(lambda: not view._status_reader.running)
        self.assertEqual(view.sensor_list_layout.itemAt(0).widget().title_label.text(), "No se pudo cargar el catálogo")
        self.assertTrue(view._freshness_timer.isActive())
        self.assertNotIn("SELECT", repr(logs.output))
        with patch.object(sensors, "get_sensors_catalog", return_value=CATALOG):
            view._freshness_timer.start(20)
            self.wait(lambda: bool(view._sensor_widgets) and not view._status_reader.running)
            view._freshness_timer.stop()
        self.assertEqual(set(view._sensor_widgets), {"ph"})
        self.assertFalse(view._retry_catalog)

    def test_catalog_retries_do_not_overlap_or_queue_when_query_is_slow(self):
        view = self.view()
        with patch.object(sensors, "get_sensors_catalog", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs(sensors.LOGGER, level="ERROR"):
            view.refresh_sensors_async()
            self.wait(lambda: not view._status_reader.running)
        read, entered, release = self.delayed(CATALOG)
        with patch.object(sensors, "get_sensors_catalog", side_effect=read) as query:
            view._freshness_timer.timeout.emit()
            self.assertTrue(entered.wait(1))
            generation = view._read_generation
            for _ in range(10):
                view._freshness_timer.timeout.emit()
            self.assertEqual(view._read_generation, generation)
            self.assertFalse(view._pending_read)
            release.set()
            self.wait(lambda: not view._status_reader.running)
        query.assert_called_once_with(strict=True)

    def test_failed_catalog_does_not_retry_after_hide_or_stop(self):
        for operation in ("hide", "stop_reads"):
            view = self.view()
            with patch.object(sensors, "get_sensors_catalog", side_effect=RuntimeError(DIAGNOSTIC)), \
                 self.assertLogs(sensors.LOGGER, level="ERROR"):
                view.refresh_sensors_async()
                self.wait(lambda: not view._status_reader.running)
            getattr(view, operation)()
            with patch.object(sensors, "get_sensors_catalog") as query:
                view._freshness_timer.timeout.emit()
                self.app.processEvents()
            query.assert_not_called()
            self.assertFalse(view._freshness_timer.isActive())
            self.assertFalse(view._retry_catalog)

    def test_empty_catalog_skips_telemetry_query_and_keeps_empty_distinct(self):
        view = self.view()
        with patch.object(sensors, "get_sensors_catalog", return_value=[]), \
             patch.object(self.repository, "get_latest_readings") as query:
            view.refresh_sensors_async()
            self.wait(lambda: not view._status_reader.running)
        query.assert_not_called()
        self.assertEqual(view.sensor_list_layout.itemAt(0).widget().title_label.text(), "No hay sensores disponibles")
        self.assertFalse(view._freshness_timer.isActive())

    def test_async_read_failure_clears_old_value_and_freshness_not_only_banner(self):
        view = self.view()
        with patch.object(self.repository, "get_latest_readings", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs(sensors.LOGGER, level="ERROR") as logs:
            view.refresh_freshness_async()
            self.wait(lambda: not view._status_reader.running)
        for label in view._sensor_widgets["ph"].values():
            self.assertNotIn("0 pH", label.text())
            self.assertNotIn("Actualizada", label.text())
            self.assertEqual(label.property("operationalTone"), "muted")
        self.assertEqual(view.telemetry_status_banner.state_label.text(), "Mediciones no disponibles")
        self.assertNotIn("SELECT", repr(logs.output))
        view.refresh_freshness_async()
        self.wait(lambda: not view._status_reader.running)
        self.assertEqual(view._sensor_widgets["ph"]["reading"].text(), "0 pH")

    def test_full_read_preserves_catalog_when_only_telemetry_fails(self):
        view = self.view()
        with patch.object(sensors, "get_sensors_catalog", return_value=CATALOG), \
             patch.object(self.repository, "get_latest_readings", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs(sensors.LOGGER, level="ERROR"):
            view.refresh_sensors_async()
            self.wait(lambda: not view._status_reader.running)
        self.assertEqual(set(view._sensor_widgets), {"ph"})
        self.assertTrue(view._catalog_ready)
        self.assertIn("no disponibles", view._sensor_widgets["ph"]["reading"].text())

    def test_sync_read_failure_also_invalidates_old_current_presentation(self):
        view = self.view()
        with patch.object(self.repository, "get_latest_readings", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs(sensors.LOGGER, level="ERROR"):
            view.refresh_freshness()
        self.assertIn("no disponibles", view._sensor_widgets["ph"]["reading"].text())
        self.assertNotIn("Actualizada", view._sensor_widgets["ph"]["freshness"].text())

    def test_partial_catalog_presentation_failure_clears_maps_and_recovers(self):
        view = self.view()
        with patch.object(sensors, "get_sensors_catalog", return_value=CATALOG), \
             patch.object(view, "_add_sensor_card", side_effect=ValueError(DIAGNOSTIC)), \
             self.assertLogs(sensors.LOGGER, level="ERROR"):
            view.refresh_sensors_async()
            self.wait(lambda: not view._status_reader.running)
        self.assertEqual(view._sensor_widgets, {})
        self.assertEqual(view._sensor_units, {})
        self.assertTrue(view.refresh_button.isEnabled())

    def test_partial_telemetry_presentation_failure_clears_remaining_values(self):
        view = self.view()
        with patch.object(view, "_apply_readings", side_effect=ValueError(DIAGNOSTIC)), \
             self.assertLogs(sensors.LOGGER, level="ERROR"):
            view.refresh_freshness_async()
            self.wait(lambda: not view._status_reader.running)
        self.assertIn("no disponibles", view._sensor_widgets["ph"]["reading"].text())
        self.assertTrue(view.refresh_button.isEnabled())

    def test_sync_compatibility_cancels_old_async_result_without_cancelling_sql(self):
        view = self.view()
        old = {"ph": {**self.repository.readings["ph"], "value": 99}}
        read, entered, release = self.delayed(old)
        with patch.object(self.repository, "get_latest_readings", side_effect=read):
            view.refresh_freshness_async()
        self.assertTrue(entered.wait(1))
        view.refresh_freshness()
        self.assertTrue(view._status_reader.running)
        release.set()
        self.wait(lambda: not view._status_reader.running)
        self.assertEqual(view._sensor_widgets["ph"]["reading"].text(), "0 pH")

    def test_home_both_roles_are_lazy_and_close_detaches_hidden_sensor_view(self):
        for admin in (False, True):
            with build_home(QSize(1536, 864), is_admin=admin) as home:
                view = home.sensor_widget
                self.assertFalse(view._catalog_ready)
                self.assertFalse(view._freshness_timer.isActive())
                home.change_view(2)
                wait_for_home_reads(home)
                self.assertEqual(len(view._sensor_widgets), 6)
                home.change_view(0)
                self.assertEqual(view._sensor_widgets, {})
                home.close()
                self.assertFalse(view._accept_reads)
                self.assertFalse(view._freshness_timer.isActive())

    def test_failed_cleanup_does_not_escape_qt_or_skip_other_home_cleanup(self):
        with build_home(QSize(1536, 864)) as home:
            with patch.object(home.sensor_widget, "stop_reads", side_effect=RuntimeError(DIAGNOSTIC)), \
                 patch.object(home.summary_widget, "release_camera") as camera, \
                 self.assertLogs("hydrobox", level="WARNING") as logs:
                home.close()
            camera.assert_called_once()
            self.assertNotIn("SELECT", repr(logs.output))


if __name__ == "__main__":
    unittest.main()
