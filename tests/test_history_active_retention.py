"""Liveness of active Main/History snapshots; no RSS/SLA or physical I/O claims."""
import gc
import unittest
import weakref
from unittest.mock import patch

from PyQt5 import sip
from PyQt5.QtTest import QTest

from tests import test_application_pdf as fixtures


class _Marker(float):
    pass


class ActiveHistoryRetentionTests(unittest.TestCase):
    setUpClass = classmethod(fixtures.ApplicationPDFTests.setUpClass.__func__)
    tearDown = fixtures.ApplicationPDFTests.tearDown
    wait = fixtures.ApplicationPDFTests.wait
    make = fixtures.ApplicationPDFTests.make
    authenticate = fixtures.ApplicationPDFTests.authenticate
    gate = fixtures.ApplicationPDFTests.gate
    window = fixtures.ApplicationPDFTests.window
    view = fixtures.ApplicationPDFTests.view
    idle = fixtures.ApplicationPDFTests.idle
    blocked_rename = fixtures.ApplicationPDFTests.blocked_rename

    def setUp(self):
        fixtures.ApplicationPDFTests.setUp(self)
        self.references = []
        self.queries['get_measurements_by_month'].side_effect = self._fresh_rows

    def _fresh_rows(self, **kwargs):
        # One weak-referenceable cell shared by EVERY row in a fresh period.
        # Retaining even one raw row keeps its marker alive. The fixture keeps
        # only weakrefs, never returned rows/snapshots or renderer call history.
        marker = _Marker(6.2)
        self.references.append(weakref.ref(marker))
        return [(marker, 350, 20, 10, 22, 65, fixtures.ROW[-1])] * 2048

    def active(self):
        window, _ = self.window()
        # Mock(return_value=...) would record snapshots in call_args_list and
        # create artificial retention that the pure production port doesn't have.
        window.history_pdf_controller._render = lambda *_: fixtures.DOCUMENT
        return window, self.view(window)

    def disable_gc(self):
        enabled = gc.isenabled()
        gc.disable()
        self.addCleanup(gc.enable if enabled else gc.disable)

    def collect_cycles(self):
        # Test-only: Matplotlib creates ordinary collectable Python cycles.
        # No production gc.collect, collection deadline or process RSS assertion.
        QTest.qWait(10)
        gc.collect()

    def open_graphs(self, view):
        frame = view.content_frames['Datos con gráficas']
        if frame.isHidden():
            view.toggle_content_frame(frame, view.arrow_buttons['Datos con gráficas'], 'Datos con gráficas')
        self.wait(lambda: view._drawn_history_snapshot is view._history_snapshot)

    def test_hidden_unplotted_period_is_released_without_cyclic_gc(self):
        self.disable_gc()
        window, view = self.active()
        self.assertEqual(len(view.all_data), 2048)
        self.assertIs(view.all_data, view._history_snapshot['rows'])
        self.assertEqual(view.table.rowCount(), 15)
        self.assertIsNone(view.canvas1)
        view.next_page()
        self.assertEqual(view.table.rowCount(), 15)
        self.assertIsNotNone(self.references[-1]())
        view.hide()
        self.assertIsNone(self.references[-1]())
        self.assertEqual(view.all_data, [])
        self.assertIsNone(view._history_snapshot)
        self.assertIsNone(view._pdf_source)

    def test_completed_pdf_does_not_keep_an_extra_period_after_hide(self):
        self.disable_gc()
        window, view = self.active()
        view.generate_pdf()
        self.idle(window)
        self.assertTrue(window.history_pdf_controller.last_result.saved)
        self.assertIsNone(window.history_pdf_controller._job)
        view.hide()
        self.assertIsNone(self.references[-1]())
        self.assertIsNone(view._pdf_source)
        self.assertFalse(window.history_pdf_controller.state.busy)

    def test_live_measurements_keep_only_export_period_until_job_finishes_without_gc(self):
        self.disable_gc()
        window, view = self.active()
        entered, release, hold = self.gate()
        window.history_pdf_controller._render = lambda *_: (hold(), fixtures.DOCUMENT)[1]
        view.generate_pdf()
        self.wait(entered.is_set)
        old = self.references[-1]
        for count in (2, 3):
            window.edge_measurement_saved.emit({})
            self.wait(lambda: len(self.references) == count and view._can_export_history_snapshot())
        self.assertIsNotNone(old())
        self.assertIsNone(self.references[1]())  # Superseded live READ, not retained by export.
        self.assertIsNotNone(self.references[2]())
        release.set()
        self.idle(window)
        self.assertTrue(window.history_pdf_controller.last_result.saved)
        self.assertIsNone(old())
        self.assertIsNone(view._pdf_source)
        self.assertIsNotNone(self.references[2]())
        view.hide()
        self.assertTrue(all(reference() is None for reference in self.references))

    def test_hidden_preparing_job_keeps_required_rows_only_until_real_completion(self):
        self.disable_gc()
        window, view = self.active()
        entered, release, hold = self.gate()
        def render(snapshot, cancelled):
            hold()
            return fixtures.DOCUMENT
        window.history_pdf_controller._render = render
        view.generate_pdf()
        self.wait(entered.is_set)
        view.hide()
        self.assertIsNone(view._pdf_source)
        self.assertIsNotNone(self.references[-1]())
        self.assertTrue(window.history_pdf_controller.state.busy)
        release.set()
        self.idle(window)
        self.assertIsNone(self.references[-1]())
        self.assertTrue(window.history_pdf_controller.last_result.cancelled)

    def test_admitted_rename_has_released_raw_rows_even_while_save_is_blocked(self):
        self.disable_gc()
        window, view = self.active()
        entered, release, operation, _ = self.blocked_rename()
        view.generate_pdf()
        self.wait(entered.is_set)
        job = window.history_pdf_controller._job
        self.assertTrue(job.state.admitted)
        self.assertIsNone(job._request)
        self.assertIsNone(job._render)
        view.hide()
        self.assertIsNone(self.references[-1]())
        self.assertTrue(window.history_pdf_controller.state.busy)
        release.set()
        self.idle(window)
        self.assertEqual(operation.call_count, 1)

    def test_refresh_keeps_only_current_read_and_the_still_running_old_pdf_period(self):
        self.disable_gc()
        window, view = self.active()
        entered, release, hold = self.gate()
        def render(snapshot, cancelled):
            hold()
            return fixtures.DOCUMENT
        window.history_pdf_controller._render = render
        view.generate_pdf()
        self.wait(entered.is_set)
        old = self.references[-1]
        view.load_history_async(force=True)
        self.wait(view._can_export_history_snapshot)
        self.assertEqual(len(self.references), 2)
        self.assertIsNotNone(old())  # Worker still needs the old period to finish.
        self.assertIsNotNone(self.references[-1]())
        release.set()
        self.idle(window)
        self.assertIsNone(old())
        self.assertIsNotNone(self.references[-1]())
        self.assertEqual(view.all_data[0][0], 6.2)
        view.hide()
        self.assertTrue(all(reference() is None for reference in self.references))

    def test_repeated_plotted_exports_reuse_three_canvases_and_release_old_periods(self):
        window, view = self.active()
        identities = None
        for cycle in range(4):
            with self.subTest(cycle=cycle):
                if cycle:
                    view.show()
                    self.wait(view._can_export_history_snapshot)
                self.open_graphs(view)
                current = tuple(id(getattr(view, name)) for name in ('canvas1', 'canvas2', 'canvas3'))
                identities = current if identities is None else identities
                self.assertEqual(current, identities)
                self.assertEqual([len(getattr(view, name).axes) for name in ('fig1', 'fig2', 'fig3')], [2, 1, 1])
                self.assertIs(view._drawn_history_snapshot, view._history_snapshot)
                view.generate_pdf()
                self.idle(window)
                view.hide()
                self.collect_cycles()
                self.assertTrue(all(reference() is None for reference in self.references))
                self.assertIsNone(view._graph_request)
                self.assertIsNone(view._drawn_history_snapshot)
                self.assertEqual(tuple(id(getattr(view, name)) for name in ('canvas1', 'canvas2', 'canvas3')), identities)

    def test_destroyed_view_and_figures_are_not_retained_by_process_signals(self):
        window, view = self.active()
        self.open_graphs(view)
        view.generate_pdf()
        self.idle(window)
        figures = [weakref.ref(getattr(view, name)) for name in ('fig1', 'fig2', 'fig3')]
        reference = weakref.ref(view)
        view.hide()
        self.widgets.remove(view)  # Do not mistake a fixture-owned wrapper for a leak.
        sip.delete(view)
        del view
        self.collect_cycles()
        self.assertIsNone(reference())
        self.assertTrue(all(figure() is None for figure in figures))
        self.assertTrue(all(marker() is None for marker in self.references))
        self.assertIsNone(window.history_pdf_controller._scope)

    def test_failed_read_does_not_retain_rows_in_error_tracebacks(self):
        self.disable_gc()
        window, view = self.active()
        with patch('views.history_view.get_weekly_averages', side_effect=ValueError('synthetic-private')):
            view.load_history_async(force=True)
            self.wait(lambda: not view._reader.running and view._load_status == 'error')
        self.assertTrue(all(reference() is None for reference in self.references))
        self.assertFalse(view.pdf_button.isEnabled())
        self.assertIsNone(view._history_snapshot)


if __name__ == '__main__':
    unittest.main()
