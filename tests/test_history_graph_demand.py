"""PERF-01: hidden History does not construct or draw Qt plots."""
import unittest
from threading import get_ident
from unittest.mock import Mock, patch

from tests import test_history_read_responsiveness as fixtures
from views import history_view as history


class HistoryGraphDemandTests(unittest.TestCase):
    setUpClass = fixtures.HistoryReadResponsivenessTests.__dict__['setUpClass']
    setUp = fixtures.HistoryReadResponsivenessTests.setUp
    tearDown = fixtures.HistoryReadResponsivenessTests.tearDown
    wait = fixtures.HistoryReadResponsivenessTests.wait
    view = fixtures.HistoryReadResponsivenessTests.view
    block = fixtures.HistoryReadResponsivenessTests.block

    def toggle(self, view, name='Datos con gráficas'):
        view.toggle_content_frame(view.content_frames[name], view.arrow_buttons[name], name)
        self.wait(lambda: view._graph_request is None)

    def test_cold_hidden_load_table_refresh_and_pdf_need_no_qt_figures(self):
        with patch.object(history, 'FigureCanvas', side_effect=AssertionError('unused canvas')):
            view = self.view(show=False)
            self.assertIsNone(view.ax1)
            view.show()
            self.wait(lambda: view._load_status == 'ready')
            self.toggle(view, 'Datos con tabla')
            view.populate_table(force=True)
            self.wait(lambda: not view._reader.running)
            self.assertTrue(view.pdf_button.isEnabled())
            self.assertTrue(view._can_export_history_snapshot())
            self.assertIsNone(view.fig1)

    def test_first_open_creates_three_on_qt_and_reopening_reuses_snapshot(self):
        threads = []
        original = history.FigureCanvas
        def canvas(figure):
            threads.append(get_ident())
            return original(figure)
        with patch.object(history, 'FigureCanvas', side_effect=canvas), \
                patch.object(history, 'draw_history_graphs', wraps=history.draw_history_graphs) as draw:
            view = self.view()
            draw.assert_not_called()
            self.toggle(view)
            self.assertEqual(threads, [get_ident()] * 3)
            self.assertEqual(draw.call_count, 1)
            self.assertGreater(len(view.ax1.lines), 0)
            self.assertIs(view._drawn_history_snapshot, view._history_snapshot)
            self.toggle(view)
            self.toggle(view)
            self.assertEqual(draw.call_count, 1)

    def test_collapsed_refresh_keeps_only_current_data_until_open(self):
        with patch.object(history, 'draw_history_graphs', wraps=history.draw_history_graphs) as draw:
            view = self.view()
            self.toggle(view)
            self.toggle(view, 'Datos con tabla')
            view.filter_combo.setCurrentText('Último año')
            self.wait(lambda: not view._reader.running)
            self.assertEqual(draw.call_count, 1)
            self.assertEqual(len(view.ax1.lines), 0)
            self.toggle(view)
            self.assertEqual(draw.call_count, 2)
            self.assertEqual(draw.call_args.args[1], 'Último año')

    def test_visible_refresh_draws_current_snapshot_on_qt(self):
        threads = []
        original = history.draw_history_graphs
        def draw(*args):
            threads.append(get_ident())
            return original(*args)
        with patch.object(history, 'draw_history_graphs', side_effect=draw):
            view = self.view()
            self.toggle(view)
            view.populate_table(force=True)
            self.wait(lambda: not view._reader.running)
            self.wait(lambda: view._graph_request is None)
            self.assertEqual(threads, [get_ident()] * 2)
            self.assertFalse(view.graphics_container.isHidden())

    def test_empty_incomplete_and_failed_read_open_without_canvas(self):
        for state in ('empty', 'incomplete', 'error'):
            with self.subTest(state=state), patch.object(history, 'FigureCanvas') as canvas:
                self.queries['get_measurements_by_month'].return_value = [] if state == 'empty' else [fixtures.ROW]
                self.weeks.return_value = [(None,) * 6] * 4
                self.queries['get_measurements_by_month'].side_effect = RuntimeError(fixtures.PRIVATE) if state == 'error' else None
                view = self.view()
                self.toggle(view)
                canvas.assert_not_called()
                self.assertTrue(view.graphics_container.isHidden())
                self.assertFalse(view.pdf_button.isEnabled())
                view.close()

    def test_loading_open_waits_for_delivery_not_for_a_second_query(self):
        entered, release, _ = self.block(self.queries['get_measurements_by_month'])
        view = self.view(show=False)
        view.show()
        self.assertTrue(entered.wait(1))
        self.toggle(view)
        self.assertIsNone(view.canvas1)
        release.set()
        self.wait(lambda: not view._reader.running)
        self.wait(lambda: view._graph_request is None)
        self.assertIsNotNone(view.canvas1)
        self.queries['get_measurements_by_month'].assert_called_once_with(strict=True)

    def test_changed_identity_or_failed_provider_never_opens_old_plots(self):
        for provider_fails in (False, True):
            with self.subTest(provider_fails=provider_fails), patch.object(history, 'FigureCanvas') as canvas:
                self.parent.current_id = 7
                view = self.view()
                if provider_fails:
                    self.parent.get_authenticated_user_id = Mock(side_effect=RuntimeError(fixtures.PRIVATE))
                else:
                    self.parent.current_id = 8
                self.toggle(view)
                canvas.assert_not_called()
                self.assertIsNone(view._history_snapshot)
                self.assertFalse(view.pdf_button.isEnabled())
                view.close()
                self.parent.get_authenticated_user_id = lambda: self.parent.current_id

    def test_partial_canvas_creation_is_owned_cleaned_and_explicit_retry_succeeds(self):
        view = self.view()
        original = history.FigureCanvas
        created, retired = [], []
        def create(figure):
            if created:
                raise RuntimeError(fixtures.PRIVATE)
            widget = original(figure)
            delete = widget.deleteLater
            def retire():
                retired.append((widget.parent(), widget.isHidden()))
                delete()
            widget.deleteLater = retire
            created.append(widget)
            return widget
        with patch.object(history, 'FigureCanvas', side_effect=create):
            self.toggle(view)
        self.assertEqual(retired, [(view.graphics_container, True)])
        self.assertEqual(view.graphics_container.layout().count(), 0)
        self.assertIsNone(view.canvas1)
        self.assertEqual(view._load_status, 'error')
        self.assertIsNone(view._history_snapshot)
        view.history_refresh_button.click()
        self.wait(lambda: not view._reader.running)
        self.wait(lambda: view._graph_request is None)
        self.assertEqual(view._load_status, 'ready')
        self.assertIsNotNone(view.canvas1)

    def test_draw_failure_invalidates_every_cached_export_and_retry(self):
        view = self.view()
        with patch.object(history, 'draw_history_graphs', side_effect=RuntimeError(fixtures.PRIVATE)), \
                patch.object(history, 'log_event') as log:
            self.toggle(view)
        self.assertEqual(view._load_status, 'error')
        self.assertFalse(view.pdf_button.isEnabled())
        self.assertEqual(view.all_data, [])
        self.assertNotIn(fixtures.PRIVATE, str(log.call_args_list))
        view.populate_table(force=True)
        self.wait(lambda: not view._reader.running)
        self.assertEqual(view._load_status, 'ready')

    def test_close_and_reopen_expanded_graphs_use_fresh_snapshot(self):
        with patch.object(history, 'draw_history_graphs', wraps=history.draw_history_graphs) as draw:
            view = self.view()
            self.toggle(view)
            old = view._history_snapshot
            view.close()
            self.assertIsNone(view._drawn_history_snapshot)
            view.show()
            self.wait(lambda: not view._reader.running)
            self.wait(lambda: view._graph_request is None)
            self.assertIsNot(view._history_snapshot, old)
            self.assertEqual(draw.call_count, 2)

    def test_scoped_matplotlib_style_does_not_leak_to_other_views(self):
        from matplotlib import rcParams
        before = dict(rcParams)
        view = self.view()
        self.toggle(view)
        self.assertEqual(dict(rcParams), before)

    def test_canvas_draw_failure_clears_partial_axes_and_disables_export(self):
        view = self.view()
        self.toggle(view)
        self.toggle(view)
        with patch.object(view.canvas2, 'draw', side_effect=RuntimeError(fixtures.PRIVATE)):
            # New snapshot while closed; the failing Qt draw is demanded later.
            view.populate_table(force=True)
            self.wait(lambda: not view._reader.running)
            self.toggle(view)
        self.assertEqual(view._load_status, 'error')
        self.assertTrue(view.graphics_container.isHidden())
        self.assertEqual(len(view.ax1.lines), 0)
        self.assertEqual(len(view.ax1_orp.lines), 0)
        self.assertIsNone(view._history_snapshot)
        self.assertFalse(view.pdf_button.isEnabled())

    def test_cached_open_still_rechecks_session_before_reusing_plots(self):
        view = self.view()
        self.toggle(view)
        self.toggle(view)
        self.parent.current_id = 8
        with patch.object(history, 'draw_history_graphs') as draw:
            self.toggle(view)
        draw.assert_not_called()
        self.assertIsNone(view._history_snapshot)
        self.assertEqual(len(view.ax1.lines), 0)
        self.assertTrue(view.graphics_container.isHidden())

    def test_home_both_roles_have_no_history_canvases_at_start(self):
        from PyQt5.QtCore import QSize
        from tests.test_visual_review import build_home
        for admin in (False, True):
            with self.subTest(admin=admin), patch.object(history, 'FigureCanvas') as canvas, \
                    build_home(QSize(1280, 720), is_admin=admin) as home:
                canvas.assert_not_called()
                home.stacked_layout.setCurrentIndex(3)
                self.wait(lambda: not home.history_widget._reader.running)
                canvas.assert_not_called()

    def test_loaded_home_both_roles_open_current_charts_then_table_without_sql(self):
        from PyQt5.QtCore import QSize
        from tests.test_visual_review import build_home
        for admin in (False, True):
            with self.subTest(admin=admin), build_home(QSize(1920, 1080), is_admin=admin) as home:
                view = home.history_widget
                query = Mock(return_value=[fixtures.ROW])
                view._history_read_ports = lambda _: (
                    query, Mock(return_value=[fixtures.AVERAGES] * 4),
                    Mock(return_value=['A', 'B', 'C', 'D']), None)
                home.change_view(3)
                self.wait(lambda: not view._reader.running)
                self.assertIsNone(view.canvas1)
                self.toggle(view)
                self.assertGreater(len(view.ax1.lines), 0)
                self.assertTrue(view.pdf_button.isEnabled())
                self.toggle(view, 'Datos con tabla')
                self.assertEqual(view.table.rowCount(), 1)
                query.assert_called_once_with(strict=True)
