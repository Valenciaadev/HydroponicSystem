"""PERF-01: History SQL is queued, presentation/export ownership stays Qt."""
import os
import unittest
from contextlib import ExitStack
from datetime import datetime
from threading import Event, get_ident
from time import monotonic
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QTimer, pyqtSignal
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QWidget

from views import history_view as history
from views.history_reads import read_history_snapshot


ROW = (6.2, 350, 20, 10, 22, 65, datetime(2026, 10, 12, 12))
AVERAGES = ROW[:6]
PRIVATE = "SELECT secret; private@example.invalid; password=synthetic-private"


class Parent(QWidget):
    edge_measurement_saved = pyqtSignal(dict)
    current_id = 7

    def get_authenticated_user_id(self):
        return self.current_id


class HistoryReadResponsivenessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.stack = ExitStack()
        self.views = []
        self.releases = []
        self.parent = Parent()
        self.parent.resize(900, 700)
        self.parent.show()
        self.app.processEvents()
        self.queries = {}
        for name in ("get_all_measurements", "get_measurements_by_month", "get_measurements_by_quarter",
                     "get_measurements_by_semester", "get_measurements_by_year"):
            self.queries[name] = self.stack.enter_context(patch.object(history, name, return_value=[ROW]))
        self.total = self.stack.enter_context(patch.object(history, "get_all_averages", return_value=AVERAGES))
        self.weeks = self.stack.enter_context(patch.object(history, "get_weekly_averages", return_value=[AVERAGES] * 4))
        self.months = self.stack.enter_context(patch.object(history, "get_monthly_averages",
                                                          side_effect=lambda count, **kw: [AVERAGES] * count))
        self.labels = self.stack.enter_context(patch.object(history, "get_date_ranges",
            side_effect=lambda **kw: [f"Periodo {i}" for i in range(kw.get("months") or 4)]))

    def tearDown(self):
        for release in self.releases:
            release.set()
        for view in self.views:
            view.close()
            self.wait(lambda: not view._reader.running)
            self.wait(lambda: not view._pdf_reader.running)
            view.deleteLater()
        self.parent.close()
        self.parent.deleteLater()
        self.app.processEvents()
        self.stack.close()

    def wait(self, condition):
        deadline = monotonic() + 5
        while not condition() and monotonic() < deadline:
            QTest.qWait(10)
        self.assertTrue(condition())

    def view(self, *, show=True, defer=True):
        view = history.HistoryView(self.parent, defer_load=defer)
        self.views.append(view)
        if show:
            view.show()
            self.wait(lambda: not view._reader.running and view._load_status != "loading")
        return view

    def block(self, query, *, result=None, fails=False):
        entered, release = Event(), Event()
        self.releases.append(release)
        threads = []
        def read(*args, **kw):
            threads.append(get_ident())
            entered.set()
            release.wait(4)
            if fails:
                raise RuntimeError(PRIVATE)
            return [ROW] if result is None else result
        query.side_effect = read
        return entered, release, threads

    def test_deferred_constructor_has_no_read_or_hidden_measurement_work(self):
        view = self.view(show=False)
        for query in self.queries.values():
            query.assert_not_called()
        self.parent.edge_measurement_saved.emit({})
        QTest.qWait(330)
        self.assertFalse(view._reader.running)
        for query in self.queries.values():
            query.assert_not_called()

    def test_delayed_read_keeps_qt_alive_and_rendering_on_ui_thread(self):
        entered, release, threads = self.block(self.queries["get_measurements_by_month"])
        view = self.view(show=False)
        rendered = []
        original = view.update_graphs
        view.update_graphs = lambda *a, **kw: (rendered.append(get_ident()), original(*a, **kw))[-1]
        view.show()
        self.assertTrue(entered.wait(1))
        self.assertEqual(view._load_status, "loading")
        self.assertFalse(view.pdf_button.isEnabled())
        self.assertFalse(view.read_progress.isHidden())
        ticks = []
        QTimer.singleShot(0, lambda: ticks.append((get_ident(), not release.is_set())))
        self.wait(lambda: bool(ticks))
        self.assertEqual(ticks, [(get_ident(), True)])
        release.set()
        self.wait(lambda: view._load_status == "ready")
        self.assertNotEqual(threads, [get_ident()])
        self.assertEqual(rendered, [get_ident()])
        self.assertEqual(view.all_data, (ROW,))

    def test_aggregate_and_labels_run_in_worker_without_sql_in_renderer(self):
        threads = []
        self.weeks.side_effect = lambda **kw: (threads.append(get_ident()), [AVERAGES] * 4)[1]
        self.labels.side_effect = lambda **kw: (threads.append(get_ident()), ["A", "B", "C", "D"])[1]
        view = self.view()
        self.assertTrue(all(thread != get_ident() for thread in threads))
        self.weeks.assert_called_once_with(strict=True)
        self.labels.assert_called_once_with(weeks=True)
        self.assertTrue(view.pdf_button.isEnabled())

    def test_period_switch_coalesces_and_never_applies_old_rows_or_axes(self):
        entered, release, _ = self.block(self.queries["get_measurements_by_month"], result=[(99,) * 7])
        view = self.view(show=False)
        view.show()
        self.assertTrue(entered.wait(1))
        view.filter_combo.setCurrentText("Último trimestre")
        view.filter_combo.setCurrentText("Último año")
        self.assertEqual(view.all_data, [])
        self.assertEqual(view.table.rowCount(), 0)
        self.assertFalse(view.pdf_button.isEnabled())
        self.queries["get_measurements_by_year"].assert_not_called()
        release.set()
        self.wait(lambda: view._load_status == "ready")
        self.queries["get_measurements_by_quarter"].assert_not_called()
        self.queries["get_measurements_by_year"].assert_called_once_with(strict=True)
        self.months.assert_called_once_with(12, strict=True)
        self.assertEqual(view.current_filter, "Último año")
        self.assertEqual(view.all_data, (ROW,))
        self.assertNotIn("99", view.table.item(0, 0).text())

    def test_refresh_invalidates_rows_figures_and_pdf_until_current_read_finishes(self):
        view = self.view()
        view.toggle_content_frame(view.content_frames["Datos con gráficas"],
                                  view.arrow_buttons["Datos con gráficas"], "Datos con gráficas")
        self.wait(lambda: view._graph_request is None)
        self.assertGreater(len(view.ax1.lines), 0)
        entered, release, _ = self.block(self.queries["get_measurements_by_month"])
        view.populate_table(force=True)
        self.assertTrue(entered.wait(1))
        self.assertEqual(view.all_data, [])
        self.assertIsNone(view._history_snapshot)
        self.assertEqual(len(view.ax1.lines), 0)
        self.assertFalse(view.pdf_button.isEnabled())
        release.set()
        self.wait(lambda: view._load_status == "ready")

    def test_error_is_private_and_explicit_retry_can_use_same_period(self):
        self.queries["get_measurements_by_month"].side_effect = RuntimeError(PRIVATE)
        log = self.stack.enter_context(patch("views.history_reads.log_event"))
        view = self.view()
        self.assertEqual(view._load_status, "error")
        self.assertEqual(view.all_data, [])
        self.assertNotIn(PRIVATE, str(log.call_args_list))
        self.assertIn("Actualizar", view.empty_table_state.message_label.text())
        self.assertTrue(view.history_refresh_button.isEnabled())
        self.queries["get_measurements_by_month"].side_effect = None
        view.history_refresh_button.click()
        self.wait(lambda: view._load_status == "ready")

    def test_none_and_malformed_rows_are_not_successful_empty(self):
        for result in (None, [("bad",)]):
            with self.subTest(result=result):
                self.queries["get_measurements_by_month"].return_value = result
                view = self.view()
                self.assertEqual(view._load_status, "error")
                self.assertFalse(view.pdf_button.isEnabled())
                view.close()

    def test_successful_empty_does_not_query_aggregates_or_become_failure(self):
        self.queries["get_measurements_by_month"].return_value = []
        view = self.view()
        self.assertEqual(view._load_status, "ready")
        self.assertIn("No hay mediciones", view.empty_table_state.title_label.text())
        self.weeks.assert_not_called()
        self.assertFalse(view.pdf_button.isEnabled())

    def test_failed_aggregate_clears_table_and_prevents_partial_export(self):
        self.weeks.side_effect = RuntimeError(PRIVATE)
        view = self.view()
        self.assertEqual(view._load_status, "error")
        self.assertEqual(view.all_data, [])
        self.assertEqual(view.table.rowCount(), 0)
        self.assertFalse(view.pdf_button.isEnabled())

    def test_session_change_or_provider_error_discards_success_and_failure(self):
        for fails, provider_error in ((False, False), (True, False), (False, True)):
            with self.subTest(fails=fails, provider_error=provider_error):
                self.parent.current_id = 7
                entered, release, _ = self.block(self.queries["get_measurements_by_month"], fails=fails)
                view = self.view(show=False)
                view.show()
                self.assertTrue(entered.wait(1))
                if provider_error:
                    self.parent.get_authenticated_user_id = Mock(side_effect=RuntimeError(PRIVATE))
                else:
                    self.parent.current_id = 8
                release.set()
                self.wait(lambda: not view._reader.running)
                self.assertNotEqual(view._load_status, "ready")
                self.assertEqual(view.all_data, [])
                self.assertFalse(view.pdf_button.isEnabled())
                view.close()
                self.parent.get_authenticated_user_id = lambda: self.parent.current_id

    def test_hide_retains_worker_slot_discards_delivery_and_reopen_reads_fresh(self):
        entered, release, _ = self.block(self.queries["get_measurements_by_month"], result=[(99,) * 7])
        view = self.view(show=False)
        view.show()
        self.assertTrue(entered.wait(1))
        view.hide()
        self.assertTrue(view._reader.running)
        self.assertEqual(view.all_data, [])
        self.queries["get_measurements_by_month"].side_effect = None
        view.show()
        release.set()
        self.wait(lambda: view._load_status == "ready")
        self.assertEqual(view.all_data, (ROW,))

    def test_close_cancels_owned_debounce_and_ignores_hidden_notifications(self):
        view = self.view()
        count = self.queries["get_measurements_by_month"].call_count
        self.parent.edge_measurement_saved.emit({})
        self.assertTrue(view._refresh_timer.isActive())
        view.close()
        self.assertFalse(view._refresh_timer.isActive())
        self.parent.edge_measurement_saved.emit({})
        QTest.qWait(330)
        self.assertEqual(self.queries["get_measurements_by_month"].call_count, count)

    def test_render_failure_erases_partial_table_and_figure_snapshot(self):
        view = self.view(show=False)
        view.update_graphs = Mock(side_effect=RuntimeError(PRIVATE))
        view.show()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(view._load_status, "error")
        self.assertEqual(view.table.rowCount(), 0)
        self.assertIsNone(view._history_snapshot)
        self.assertFalse(view.pdf_button.isEnabled())

    def test_pdf_rechecks_identity_after_nested_file_dialog(self):
        view = self.view()
        def choose(*a, **kw):
            self.parent.current_id = 8
            return "unused-synthetic.pdf", ""
        with patch.object(history.QFileDialog, "getSaveFileName", side_effect=choose), \
                patch.object(view, "_write_pdf") as write:
            view.generate_pdf()
        write.assert_not_called()
        self.assertEqual(view.all_data, [])

    def test_compatibility_constructor_remains_synchronous_and_reuses_filter(self):
        view = self.view(show=False, defer=False)
        self.assertEqual(view.all_data, [ROW])
        count = self.queries["get_measurements_by_month"].call_count
        view.populate_table()
        self.assertEqual(self.queries["get_measurements_by_month"].call_count, count)
        self.assertFalse(view._reader.running)

    def test_worker_snapshot_rejects_bad_aggregate_labels(self):
        with self.assertRaises(ValueError):
            read_history_snapshot("Mes anterior", Mock(return_value=[ROW]),
                                  Mock(return_value=[AVERAGES] * 4), Mock(return_value=["only one"]), None)

    def test_pagination_never_requeries_the_current_snapshot(self):
        self.queries["get_measurements_by_month"].return_value = [ROW] * 20
        view = self.view()
        count = self.queries["get_measurements_by_month"].call_count
        view.next_page()
        self.assertEqual(view.table.rowCount(), 5)
        view.previous_page()
        self.assertEqual(view.table.rowCount(), 15)
        self.assertEqual(self.queries["get_measurements_by_month"].call_count, count)

    def test_loaded_table_fills_its_card_instead_of_a_narrow_centered_strip(self):
        view = self.view()
        view.resize(1200, 800)
        view.toggle_content_frame(view.content_frames["Datos con tabla"],
                                  view.arrow_buttons["Datos con tabla"], "Datos con tabla")
        self.app.processEvents()
        self.assertGreater(view.table.width(), view.record_frame.width() * 0.8)

    def test_partial_table_render_failure_clears_all_cached_rows(self):
        view = self.view(show=False)
        original = view.show_page
        def render():
            if view.all_data:
                view.table.setRowCount(1)
                raise RuntimeError(PRIVATE)
            return original()
        view.show_page = render
        view.show()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(view._load_status, "error")
        self.assertEqual(view.all_data, [])
        self.assertEqual(view.table.rowCount(), 0)
        self.assertIsNone(view._history_snapshot)

    def test_failed_table_renderer_is_not_recalled_during_error_cleanup(self):
        view = self.view(show=False)
        view.show_page = Mock(side_effect=RuntimeError(PRIVATE))
        view.show()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(view._load_status, "error")
        view.show_page.assert_called_once()
        self.assertEqual(view.all_data, [])
        self.assertFalse(view.pdf_button.isEnabled())

    def test_repeated_notifications_debounce_to_one_fresh_read(self):
        view = self.view()
        count = self.queries["get_measurements_by_month"].call_count
        for _ in range(10):
            self.parent.edge_measurement_saved.emit({})
        self.wait(lambda: self.queries["get_measurements_by_month"].call_count > count)
        self.wait(lambda: not view._reader.running)
        QTest.qWait(340)
        self.assertEqual(self.queries["get_measurements_by_month"].call_count, count + 1)

    def test_home_defers_history_for_both_roles_and_closes_its_reader(self):
        from PyQt5.QtCore import QSize
        from tests.test_visual_review import build_home
        for admin in (True, False):
            with self.subTest(admin=admin), build_home(QSize(1280, 720), is_admin=admin) as home:
                view = home.history_widget
                self.assertTrue(view._defer_load)
                self.assertEqual(view._load_status, "idle")
                home.stacked_layout.setCurrentIndex(3)
                self.wait(lambda: view._load_status == "ready")
                home.close()
                self.assertFalse(view._accept_reads)
                self.assertIsNone(view._history_snapshot)
