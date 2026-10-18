"""Explicit draw pipeline yields between Qt steps and rejects stale work."""
import tempfile
import unittest
from pathlib import Path
from threading import get_ident
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QTimer
from PyQt5.QtTest import QTest

from tests import test_history_read_responsiveness as fixtures
from views import history_view as history
from views import history_graphs as graphs
from views import history_pdf_export as pdf


class HistoryGraphCooperativeTests(unittest.TestCase):
    setUpClass = fixtures.HistoryReadResponsivenessTests.__dict__['setUpClass']
    setUp = fixtures.HistoryReadResponsivenessTests.setUp
    tearDown = fixtures.HistoryReadResponsivenessTests.tearDown
    wait = fixtures.HistoryReadResponsivenessTests.wait
    view = fixtures.HistoryReadResponsivenessTests.view
    block = fixtures.HistoryReadResponsivenessTests.block

    def open(self, view):
        view.toggle_content_frame(view.content_frames['Datos con gráficas'],
                                  view.arrow_buttons['Datos con gráficas'], 'Datos con gráficas')

    def manual(self):
        view = self.view()
        view._graph_timer.setInterval(60000)  # Drive each timeout explicitly in race tests.
        self.open(view)
        return view

    def finish(self, view):
        for _ in range(4):
            view._step_history_graphs()
        self.assertIsNone(view._graph_request)

    def test_open_returns_before_creating_canvases_or_completing_cache(self):
        view = self.view()
        with patch.object(history, 'FigureCanvas', wraps=history.FigureCanvas) as factory:
            self.open(view)
            factory.assert_not_called()
            self.assertIsNone(view._drawn_history_snapshot)
            self.assertTrue(view.pdf_button.isEnabled())
            self.assertTrue(view._can_export_history_snapshot())
            self.wait(lambda: view._drawn_history_snapshot is view._history_snapshot)
            self.assertEqual(factory.call_count, 3)

    def test_preparation_and_each_canvas_get_distinct_steps_and_cache_only_after_last(self):
        view = self.manual()
        self.assertEqual(view._graph_request.stage, 0)
        view._step_history_graphs()
        calls = []
        for index, canvas in enumerate((view.canvas1, view.canvas2, view.canvas3), 1):
            self.stack.enter_context(patch.object(canvas, 'draw', side_effect=lambda i=index: calls.append((i, get_ident()))))
        for index in range(1, 4):
            self.assertIsNone(view._drawn_history_snapshot)
            view._step_history_graphs()
            self.assertEqual(calls, [(i, get_ident()) for i in range(1, index + 1)])
        self.assertIs(view._drawn_history_snapshot, view._history_snapshot)
        self.assertIsNone(view._graph_request)

    def test_real_qt_timer_allows_other_events_between_owned_draws(self):
        view = self.manual()
        view._step_history_graphs()
        order = []
        for index, canvas in enumerate((view.canvas1, view.canvas2, view.canvas3), 1):
            def draw(i=index):
                if not view._graph_in_step:
                    return  # Native resize/exposure draws are not pipeline steps.
                if i > 1:
                    self.assertIn(('event', i - 1), order)
                order.append(('draw', i))
                self.assertEqual(get_ident(), qt_thread)
                QTimer.singleShot(0, lambda: order.append(('event', i)))
            self.stack.enter_context(patch.object(canvas, 'draw', side_effect=draw))
        qt_thread = get_ident()
        view._graph_timer.setInterval(1)
        view._graph_timer.start()
        self.wait(lambda: view._graph_request is None)
        self.assertEqual([item for item in order if item[0] == 'draw'], [('draw', 1), ('draw', 2), ('draw', 3)])

    def test_duplicate_requests_do_not_restart_pending_or_completed_snapshot(self):
        view = self.manual()
        request = view._graph_request
        view._step_history_graphs()
        view.update_graphs(view.all_data, snapshot=view._history_snapshot)
        self.assertIs(view._graph_request, request)
        self.assertEqual(request.stage, 1)
        self.finish(view)
        with patch.object(view, '_prepare_history_graphs') as prepare:
            view.update_graphs(view.all_data, snapshot=view._history_snapshot)
            QTest.qWait(10)
        prepare.assert_not_called()

    def test_collapse_partial_work_preserves_pdf_and_reopen_starts_fresh(self):
        view = self.manual()
        view._step_history_graphs()
        request, snapshot = view._graph_request, view._history_snapshot
        self.open(view)
        self.assertIsNone(view._graph_request)
        self.assertFalse(view._graph_timer.isActive())
        self.assertIsNone(view._drawn_history_snapshot)
        self.assertIs(view._history_snapshot, snapshot)
        self.assertTrue(view._can_export_history_snapshot())
        self.open(view)
        self.assertIsNot(view._graph_request, request)
        self.assertEqual(view._graph_request.stage, 0)
        self.finish(view)

    def test_opening_table_cancels_partial_work_without_new_sql(self):
        view = self.manual()
        count = self.queries['get_measurements_by_month'].call_count
        view.toggle_content_frame(view.content_frames['Datos con tabla'], view.arrow_buttons['Datos con tabla'], 'Datos con tabla')
        self.assertIsNone(view._graph_request)
        self.assertFalse(view._graph_timer.isActive())
        self.assertEqual(view.table.rowCount(), 1)
        self.assertEqual(self.queries['get_measurements_by_month'].call_count, count)

    def test_identity_and_provider_failure_between_steps_revoke_old_snapshot(self):
        for failure in (False, True):
            with self.subTest(failure=failure):
                self.parent.get_authenticated_user_id = lambda: self.parent.current_id
                self.parent.current_id = 7
                view = self.manual()
                view._step_history_graphs()
                if failure:
                    self.parent.get_authenticated_user_id = Mock(side_effect=RuntimeError(fixtures.PRIVATE))
                else:
                    self.parent.current_id = 9
                with patch.object(view.canvas1, 'draw') as draw:
                    view._step_history_graphs()
                draw.assert_not_called()
                self.assertIsNone(view._history_snapshot)
                self.assertFalse(view.pdf_button.isEnabled())
                self.assertIsNone(view._graph_request)
                view.close()

    def test_filter_switch_before_timeout_does_not_draw_old_period(self):
        view = self.manual()
        old = view._graph_request
        view.filter_combo.setCurrentText('Último año')
        self.wait(lambda: not view._reader.running)
        self.assertIsNot(view._graph_request, old)
        with patch.object(history, 'draw_history_graphs', wraps=history.draw_history_graphs) as prepare:
            self.finish(view)
        self.assertEqual(prepare.call_count, 1)
        self.assertEqual(prepare.call_args.args[1], 'Último año')

    def test_refresh_during_draw_cannot_complete_or_fail_a_new_read(self):
        for raises in (False, True):
            with self.subTest(raises=raises):
                view = self.manual()
                view._step_history_graphs()
                entered, release, _ = self.block(self.queries['get_measurements_by_month'])
                def draw():
                    view.populate_table(force=True)
                    self.assertTrue(entered.wait(1))
                    if raises:
                        raise RuntimeError(fixtures.PRIVATE)
                with patch.object(view.canvas1, 'draw', side_effect=draw):
                    view._step_history_graphs()
                self.assertEqual(view._load_status, 'loading')
                self.assertIsNone(view._graph_request)
                self.assertIsNone(view._drawn_history_snapshot)
                release.set()
                self.wait(lambda: not view._reader.running)
                self.finish(view)
                self.assertEqual(view._load_status, 'ready')
                view.close()
                self.queries['get_measurements_by_month'].side_effect = None

    def test_reentrant_timeout_cannot_draw_twice_or_advance_stage(self):
        view = self.manual()
        view._step_history_graphs()
        def draw():
            self.assertTrue(view._graph_in_step)
            view._step_history_graphs()
            self.assertEqual(view._graph_request.stage, 1)
        with patch.object(view.canvas1, 'draw', side_effect=draw) as call:
            view._step_history_graphs()
        call.assert_called_once_with()
        self.assertEqual(view._graph_request.stage, 2)

    def test_hide_and_reopen_during_draw_do_not_adopt_old_failure(self):
        view = self.manual()
        view._step_history_graphs()
        old = view._history_snapshot
        def draw():
            view.hide()
            view.show()
            self.wait(lambda: not view._reader.running)
            raise RuntimeError(fixtures.PRIVATE)
        with patch.object(view.canvas1, 'draw', side_effect=draw):
            view._step_history_graphs()
        self.assertEqual(view._load_status, 'ready')
        self.assertIsNot(view._history_snapshot, old)
        self.finish(view)
        self.assertTrue(view._can_export_history_snapshot())

    def test_factory_template_and_each_draw_failure_are_private_and_retryable(self):
        for stage in ('factory', 'template', 'canvas1', 'canvas2', 'canvas3'):
            with self.subTest(stage=stage):
                view = self.manual()
                if stage.startswith('canvas'):
                    view._step_history_graphs()
                    owner, attribute = getattr(view, stage), 'draw'
                else:
                    owner, attribute = view, '_ensure_history_canvases' if stage == 'factory' else '_prepare_history_graphs'
                with patch.object(owner, attribute, side_effect=RuntimeError(fixtures.PRIVATE)), \
                        patch('views.history_reads.log_event') as log:
                    self.finish(view)
                self.assertEqual(view._load_status, 'error')
                self.assertIsNone(view._history_snapshot)
                self.assertEqual(view.all_data, [])
                self.assertFalse(view.pdf_button.isEnabled())
                self.assertTrue(view.graphics_container.isHidden())
                self.assertNotIn(fixtures.PRIVATE, str(log.call_args_list))
                view.populate_table(force=True)
                self.wait(lambda: not view._reader.running)
                self.finish(view)
                self.assertEqual(view._load_status, 'ready')
                view.close()

    def test_cleanup_fault_stays_inside_qt_boundary_and_cannot_leave_export_enabled(self):
        view = self.manual()
        with patch.object(view, '_prepare_history_graphs', side_effect=RuntimeError(fixtures.PRIVATE)), \
                patch.object(view, '_history_unavailable', side_effect=RuntimeError(fixtures.PRIVATE)), \
                patch.object(graphs, 'log_event') as log:
            view._step_history_graphs()
        self.assertIsNone(view._graph_request)
        self.assertFalse(view._can_export_history_snapshot())
        self.assertFalse(view.pdf_button.isEnabled())
        self.assertTrue(view.graphics_container.isHidden())
        self.assertNotIn(fixtures.PRIVATE, str(log.call_args_list))

    def test_final_presentation_failure_revokes_snapshot_instead_of_caching_success(self):
        view = self.manual()
        view._step_history_graphs()
        view._step_history_graphs()
        view._step_history_graphs()
        with patch.object(view.graphics_container, 'show', side_effect=RuntimeError(fixtures.PRIVATE)):
            view._step_history_graphs()
        self.assertEqual(view._load_status, 'error')
        self.assertIsNone(view._drawn_history_snapshot)
        self.assertFalse(view._can_export_history_snapshot())

    def test_refresh_from_final_presentation_cannot_expose_old_canvas_during_new_read(self):
        view = self.manual()
        view._step_history_graphs()
        view._step_history_graphs()
        view._step_history_graphs()
        entered, release, _ = self.block(self.queries['get_measurements_by_month'])
        native = view.graphics_empty_state.hide
        def hide():
            native()
            view.populate_table(force=True)
            self.assertTrue(entered.wait(1))
        with patch.object(view.graphics_empty_state, 'hide', side_effect=hide):
            view._step_history_graphs()
        self.assertEqual(view._load_status, 'loading')
        self.assertIsNone(view._drawn_history_snapshot)
        self.assertTrue(view.graphics_container.isHidden())
        release.set()
        self.wait(lambda: not view._reader.running)
        self.finish(view)

    def test_destroy_before_delivery_removes_parented_timer_without_factory_calls(self):
        view = self.manual()
        with patch.object(history, 'FigureCanvas') as factory:
            sip.delete(view)
            QTest.qWait(30)
        factory.assert_not_called()
        self.assertTrue(sip.isdeleted(view._graph_timer))
        self.views.remove(view)

    def test_destroy_inside_draw_cannot_restart_deleted_timer_or_escape(self):
        view = self.manual()
        view._step_history_graphs()
        with patch.object(view.canvas1, 'draw', side_effect=lambda: sip.delete(view)):
            view._step_history_graphs()
        self.assertIsNone(view._graph_request)
        self.assertFalse(view._graph_in_step)
        self.views.remove(view)

    def test_pdf_export_does_not_need_finished_live_draw_pipeline(self):
        view = self.manual()
        snapshot = view._history_snapshot
        with tempfile.TemporaryDirectory(prefix='hydrobox-coop-') as directory:
            target = Path(directory) / 'report.pdf'
            view._choose_pdf_destination = lambda: str(target)
            with patch.object(pdf, 'compute_history_pdf', return_value=b'%PDF-synthetic\n%%EOF\n'):
                view.generate_pdf()
                self.wait(lambda: not view._pdf_reader.running)
            self.assertEqual(target.read_bytes(), b'%PDF-synthetic\n%%EOF\n')
        self.assertIs(view._history_snapshot, snapshot)
        self.assertIsNotNone(view._graph_request)
        self.assertIsNone(view._drawn_history_snapshot)


if __name__ == '__main__':
    unittest.main()
