"""Active Main + deferred History export/barrier, synthetic filesystem/ports."""
from contextlib import ExitStack
from pathlib import Path
from tempfile import TemporaryDirectory
from threading import get_ident
import gc
import unittest
import weakref
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import Qt, QTimer, pyqtSignal
from PyQt5.QtTest import QTest

from tests import test_application_control as control_cases
from tests.test_alert_tick_controller import Fixture as AlertFixture
from tests.test_history_read_responsiveness import ROW, AVERAGES
from views import history_view as history
from views import history_pdf_job as pdf_job
from views.history_pdf_export import compute_history_pdf
import main


DOCUMENT = b'%PDF-1.4\nsynthetic\n%%EOF'
PRIVATE = 'synthetic-private-path-and-SQL'


class ApplicationPDFTests(unittest.TestCase):
    setUpClass = classmethod(control_cases.ApplicationControlTests.setUpClass.__func__)
    wait = control_cases.ApplicationControlTests.wait
    make = control_cases.ApplicationControlTests.make
    authenticate = control_cases.ApplicationControlTests.authenticate
    gate = control_cases.ApplicationControlTests.gate

    def setUp(self):
        control_cases.ApplicationControlTests.setUp(self)
        self.stack = ExitStack()
        self.directory = self.stack.enter_context(TemporaryDirectory(prefix='hydrobox-pdf-active-'))
        self.destination = Path(self.directory) / 'chosen.pdf'
        self.destination.write_bytes(b'original')
        self.queries = {}
        for name in ('get_all_measurements', 'get_measurements_by_month', 'get_measurements_by_quarter',
                     'get_measurements_by_semester', 'get_measurements_by_year'):
            self.queries[name] = self.stack.enter_context(patch.object(history, name, return_value=[ROW]))
        self.stack.enter_context(patch.object(history, 'get_all_averages', return_value=AVERAGES))
        self.stack.enter_context(patch.object(history, 'get_weekly_averages', return_value=[AVERAGES] * 4))
        self.stack.enter_context(patch.object(history, 'get_monthly_averages',
                                              side_effect=lambda count, **kw: [AVERAGES] * count))
        self.stack.enter_context(patch.object(history, 'get_date_ranges',
            side_effect=lambda **kw: [f'Periodo {i}' for i in range(kw.get('months') or 4)]))

    def tearDown(self):
        try:
            control_cases.ApplicationControlTests.tearDown(self)
        finally:
            self.stack.close()

    def window(self, *, development=False):
        window, fixture = self.make(development=development)
        if development:
            window.control_runtime.activate(None, 'administrator')
            self.wait(lambda: not window.control_controller.state.executor.barrier)
        else:
            self.authenticate(window)
        window.control_runtime._finish_quit = Mock()
        window.history_pdf_controller._render = Mock(return_value=DOCUMENT)
        return window, fixture

    def view(self, window):
        view = history.HistoryView(window, defer_load=True)
        view.setWindowFlag(Qt.Window, True)
        self.widgets.append(view)
        view._choose_pdf_destination = Mock(return_value=str(self.destination))
        view._show_pdf_error = Mock()
        view._show_pdf_saved_warning = Mock()
        view.show()
        self.wait(view._can_export_history_snapshot)
        return view

    def idle(self, window):
        self.wait(lambda: not window.history_pdf_controller.state.busy)

    def blocked_rename(self):
        entered, release, hold = self.gate()
        original, threads = pdf_job.os.replace, []
        def replace(source, destination):
            threads.append(get_ident())
            hold()
            original(source, destination)
        operation = self.stack.enter_context(patch.object(pdf_job.os, 'replace', side_effect=replace))
        return entered, release, operation, threads

    def measurement_refresh(self, window, view):
        source = view._history_snapshot
        newer = (6.8, *ROW[1:])
        self.queries['get_measurements_by_month'].return_value = [newer]
        window.edge_measurement_saved.emit({})
        self.wait(lambda: view._history_snapshot is not None
                  and view._history_snapshot is not source and not view._reader.running)
        self.assertEqual(view.all_data, (newer,))
        self.assertEqual(source['rows'], (ROW,))

    def test_measurement_in_selector_exports_click_time_rows_and_year(self):
        window, _ = self.window()
        view = self.view(window)
        source = view._history_snapshot
        render = window.history_pdf_controller._render
        def choose():
            self.measurement_refresh(window, view)
            clock.now.return_value.year = 2027  # A selector can span a calendar boundary.
            return str(self.destination)
        view._choose_pdf_destination.side_effect = choose
        with patch('views.history_pdf_runtime.datetime') as clock:
            clock.now.return_value.year = 2026
            view.generate_pdf()
            self.idle(window)
        snapshot = render.call_args.args[0]
        self.assertIs(snapshot['rows'], source['rows'])
        self.assertIs(snapshot['values'], source['values'])
        self.assertIs(snapshot['labels'], source['labels'])
        self.assertEqual(snapshot['filter'], source['filter'])
        self.assertEqual(snapshot['year'], 2026)
        clock.now.assert_called_once_with()
        self.assertTrue(window.history_pdf_controller.last_result.saved)
        self.assertEqual(self.destination.read_bytes(), DOCUMENT)
        self.assertIsNone(view._pdf_source)
        self.assertIsNone(view._pdf_context)
        self.assertIsNone(view._pdf_session)
        self.assertIsNone(view._pdf_lease)

    def test_measurement_during_render_updates_history_without_cancelling_pdf(self):
        window, _ = self.window()
        view = self.view(window)
        source = view._history_snapshot
        entered, release, hold = self.gate()
        def render(snapshot, cancelled):
            self.assertIs(snapshot['rows'], source['rows'])
            hold()
            self.assertFalse(cancelled.is_set())
            return DOCUMENT
        window.history_pdf_controller._render = render
        view.generate_pdf()
        self.wait(entered.is_set)
        self.measurement_refresh(window, view)
        self.assertIs(view._pdf_source, source)
        self.assertFalse(view.pdf_button.isEnabled())
        release.set()
        self.idle(window)
        self.assertTrue(window.history_pdf_controller.last_result.saved)
        self.assertTrue(view.pdf_button.isEnabled())
        self.assertIsNone(view._pdf_source)

    def test_automatic_read_error_does_not_cancel_existing_pdf(self):
        window, _ = self.window()
        view = self.view(window)
        entered, release, hold = self.gate()
        window.history_pdf_controller._render = lambda *_: (hold(), DOCUMENT)[1]
        view.generate_pdf()
        self.wait(entered.is_set)
        self.queries['get_measurements_by_month'].side_effect = OSError(PRIVATE)
        window.edge_measurement_saved.emit({})
        self.wait(lambda: view._load_status == 'error' and not view._reader.running)
        self.assertIsNone(view._history_snapshot)
        self.assertIsNotNone(view._pdf_source)
        release.set()
        self.idle(window)
        self.assertTrue(window.history_pdf_controller.last_result.saved)
        self.assertEqual(self.destination.read_bytes(), DOCUMENT)
        self.assertFalse(view.pdf_button.isEnabled())
        self.assertIsNone(view._pdf_source)
        view._show_pdf_error.assert_not_called()

    def test_pdf_can_finish_while_automatic_read_is_still_running(self):
        window, _ = self.window()
        view = self.view(window)
        entered, release, hold = self.gate()
        window.history_pdf_controller._render = lambda *_: (hold(), DOCUMENT)[1]
        view.generate_pdf()
        self.wait(entered.is_set)
        reading, read_release, read_hold = self.gate()
        self.queries['get_measurements_by_month'].side_effect = lambda **_: (read_hold(), [ROW])[1]
        window.edge_measurement_saved.emit({})
        self.wait(reading.is_set)
        self.assertEqual(view._load_status, 'loading')
        release.set()
        self.idle(window)
        self.assertTrue(window.history_pdf_controller.last_result.saved)
        self.assertTrue(view._reader.running)
        self.assertFalse(view.pdf_button.isEnabled())
        self.assertIsNone(view._pdf_source)
        read_release.set()
        self.wait(view._can_export_history_snapshot)
        self.assertTrue(view.pdf_button.isEnabled())

    def test_coalesced_automatic_reads_preserve_pdf_intent(self):
        window, _ = self.window()
        view = self.view(window)
        entered, release, hold = self.gate()
        window.history_pdf_controller._render = lambda *_: (hold(), DOCUMENT)[1]
        view.generate_pdf()
        self.wait(entered.is_set)
        reading, read_release, read_hold = self.gate()
        query = self.queries['get_measurements_by_month']
        query.side_effect = lambda **_: (read_hold(), [ROW])[1]
        before = query.call_count
        window.edge_measurement_saved.emit({})
        self.wait(reading.is_set)
        window.edge_measurement_saved.emit({})
        self.wait(lambda: view._read_again)
        read_release.set()
        self.wait(lambda: query.call_count == before + 2 and view._can_export_history_snapshot())
        release.set()
        self.idle(window)
        self.assertTrue(window.history_pdf_controller.last_result.saved)

    def test_manual_refresh_and_filter_still_cancel_after_automatic_update(self):
        for action in ('refresh', 'filter'):
            with self.subTest(action=action):
                window, _ = self.window()
                view = self.view(window)
                entered, release, hold = self.gate()
                window.history_pdf_controller._render = lambda *_: (hold(), DOCUMENT)[1]
                view.generate_pdf()
                self.wait(entered.is_set)
                self.measurement_refresh(window, view)
                if action == 'refresh':
                    view.history_refresh_button.click()
                else:
                    view.filter_combo.setCurrentText('Todo')
                self.assertIsNone(view._pdf_source)
                release.set()
                self.idle(window)
                self.assertTrue(window.history_pdf_controller.last_result.cancelled)
                self.assertEqual(self.destination.read_bytes(), b'original')
                view.hide()
                self.queries['get_measurements_by_month'].return_value = [ROW]

    def test_same_actor_relogin_after_automatic_update_still_cancels_pdf(self):
        window, _ = self.window()
        view = self.view(window)
        entered, release, hold = self.gate()
        window.history_pdf_controller._render = lambda *_: (hold(), DOCUMENT)[1]
        view.generate_pdf()
        self.wait(entered.is_set)
        self.measurement_refresh(window, view)
        self.authenticate(window)
        release.set()
        self.idle(window)
        self.assertTrue(window.history_pdf_controller.last_result.cancelled)
        self.assertEqual(self.destination.read_bytes(), b'original')
        self.assertIsNone(view._pdf_source)
        view._show_pdf_error.assert_not_called()

    def test_measurement_after_admission_keeps_exactly_one_save(self):
        window, _ = self.window()
        view = self.view(window)
        entered, release, operation, _ = self.blocked_rename()
        view.generate_pdf()
        self.wait(entered.is_set)
        self.assertTrue(window.history_pdf_controller._job.state.admitted)
        self.measurement_refresh(window, view)
        release.set()
        self.idle(window)
        self.assertTrue(window.history_pdf_controller.last_result.saved)
        self.assertEqual(operation.call_count, 1)
        self.assertEqual(self.destination.read_bytes(), DOCUMENT)

    def test_old_source_is_released_and_next_export_uses_new_snapshot(self):
        class Snapshot(dict):
            pass
        window, _ = self.window()
        view = self.view(window)
        view._history_snapshot = Snapshot(view._history_snapshot)
        retained = weakref.ref(view._history_snapshot)
        entered, release, hold = self.gate()
        window.history_pdf_controller._render = lambda *_: (hold(), DOCUMENT)[1]
        view.generate_pdf()
        self.wait(entered.is_set)
        self.measurement_refresh(window, view)
        self.assertIsNotNone(retained())
        release.set()
        self.idle(window)
        gc.collect()
        self.assertIsNone(retained())
        new_source = view._history_snapshot
        render = window.history_pdf_controller._render = Mock(return_value=DOCUMENT)
        view.generate_pdf()
        self.idle(window)
        self.assertIs(render.call_args.args[0]['rows'], new_source['rows'])

    def test_cancelled_selector_releases_click_time_source(self):
        window, _ = self.window()
        view = self.view(window)
        def choose():
            self.measurement_refresh(window, view)
            return ''
        view._choose_pdf_destination.side_effect = choose
        view.generate_pdf()
        self.idle(window)
        window.history_pdf_controller._render.assert_not_called()
        self.assertIsNone(view._pdf_source)
        self.assertIsNone(view._pdf_context)
        self.assertIsNone(view._pdf_lease)

    def test_failed_automatic_read_in_selector_still_exports_captured_data(self):
        window, _ = self.window()
        view = self.view(window)
        source = view._history_snapshot
        render = window.history_pdf_controller._render
        def choose():
            self.queries['get_measurements_by_month'].side_effect = OSError(PRIVATE)
            window.edge_measurement_saved.emit({})
            self.wait(lambda: view._load_status == 'error' and not view._reader.running)
            return str(self.destination)
        view._choose_pdf_destination.side_effect = choose
        view.generate_pdf()
        self.idle(window)
        self.assertIs(render.call_args.args[0]['rows'], source['rows'])
        self.assertTrue(window.history_pdf_controller.last_result.saved)
        self.assertIsNone(view._pdf_source)

    def test_manual_refresh_in_selector_after_measurement_still_cancels(self):
        window, _ = self.window()
        view = self.view(window)
        def choose():
            self.measurement_refresh(window, view)
            view.history_refresh_button.click()
            return str(self.destination)
        view._choose_pdf_destination.side_effect = choose
        view.generate_pdf()
        self.idle(window)
        window.history_pdf_controller._render.assert_not_called()
        self.assertEqual(self.destination.read_bytes(), b'original')
        self.assertIsNone(view._pdf_source)

    def test_active_view_uses_process_worker_no_legacy_reader_or_qt_rename(self):
        window, _ = self.window()
        view = self.view(window)
        self.assertIs(view._pdf_process, window.control_runtime.pdf)
        self.assertFalse(hasattr(view, '_pdf_reader'))
        source, threads = view._history_snapshot, []
        def render(snapshot, cancelled):
            threads.append(get_ident())
            self.assertIs(snapshot['rows'], source['rows'])
            self.assertNotIn('destination', snapshot)
            return DOCUMENT
        window.history_pdf_controller._render = render
        entered, release, operation, rename_threads = self.blocked_rename()
        view.generate_pdf()
        self.wait(entered.is_set)
        self.assertFalse(view.pdf_button.isEnabled())
        ticks = []
        QTimer.singleShot(0, lambda: ticks.append(True))
        self.wait(lambda: bool(ticks))
        self.assertTrue(window.history_pdf_controller.state.busy)
        release.set()
        self.idle(window)
        self.assertEqual(self.destination.read_bytes(), DOCUMENT)
        self.assertEqual(operation.call_count, 1)
        self.assertEqual(threads, rename_threads)
        self.assertNotEqual(threads[0], get_ident())
        self.assertTrue(view.pdf_button.isEnabled())
        view._show_pdf_error.assert_not_called()

    def test_development_token_without_actor_id_can_export(self):
        window, _ = self.window(development=True)
        self.assertIsNone(window.get_authenticated_user_id())
        self.assertIsNotNone(window.get_authenticated_session_token())
        self.view(window).generate_pdf()
        self.idle(window)
        self.assertEqual(self.destination.read_bytes(), DOCUMENT)

    def test_operator_can_export_with_the_same_process_owner(self):
        window, _ = self.window()
        controller = window.history_pdf_controller
        self.authenticate(window, role='operator')
        self.view(window).generate_pdf()
        self.idle(window)
        self.assertIs(window.history_pdf_controller, controller)
        self.assertEqual(self.destination.read_bytes(), DOCUMENT)

    def test_active_default_renderer_produces_complete_pdf_at_exact_destination(self):
        window, _ = self.window()
        window.history_pdf_controller._render = compute_history_pdf
        view = self.view(window)
        view.generate_pdf()
        self.idle(window)
        document = self.destination.read_bytes()
        self.assertTrue(document.startswith(b'%PDF-'))
        self.assertTrue(document.rstrip().endswith(b'%%EOF'))
        self.assertEqual(list(Path(self.directory).iterdir()), [self.destination])
        view._show_pdf_error.assert_not_called()

    def test_selector_reserves_before_nested_events_and_cancel_releases_only_on_return(self):
        window, _ = self.window()
        view = self.view(window)
        def choose():
            self.assertEqual(window.history_pdf_controller.state.phase, 'selecting')
            view.generate_pdf()
            self.assertEqual(view._choose_pdf_destination.call_count, 1)
            window.request_exit()
            self.wait(lambda: window.control_controller.state.closed)
            self.assertFalse(window.control_runtime.closed)
            self.assertTrue(window.history_pdf_controller.state.busy)
            return ''
        view._choose_pdf_destination.side_effect = choose
        view.generate_pdf()
        self.wait(lambda: window.control_runtime.closed)
        self.assertEqual(self.destination.read_bytes(), b'original')

    def test_selector_exception_is_contained_releases_and_sanitizes(self):
        window, _ = self.window()
        view = self.view(window)
        view._choose_pdf_destination.side_effect = OSError(PRIVATE)
        view.generate_pdf()
        self.assertFalse(window.history_pdf_controller.state.busy)
        view._show_pdf_error.assert_called_once_with()
        self.assertEqual(self.destination.read_bytes(), b'original')

    def test_same_actor_relogin_in_selector_does_not_export_or_adopt_old_read(self):
        window, _ = self.window()
        view = self.view(window)
        first = window.get_authenticated_session_token()
        def choose():
            self.authenticate(window)
            return str(self.destination)
        view._choose_pdf_destination.side_effect = choose
        view.generate_pdf()
        self.assertIsNot(first, window.get_authenticated_session_token())
        self.assertFalse(view._can_export_history_snapshot())
        self.assertFalse(window.history_pdf_controller.state.busy)
        window.history_pdf_controller._render.assert_not_called()
        view._show_pdf_error.assert_not_called()
        self.assertEqual(self.destination.read_bytes(), b'original')
        view.load_history_async(force=True)
        self.wait(view._can_export_history_snapshot)

    def test_read_started_under_old_issued_token_cannot_be_adopted_by_same_actor(self):
        window, _ = self.window()
        entered, release, hold = self.gate()
        def query(**kwargs):
            hold()
            return [ROW]
        self.queries['get_measurements_by_month'].side_effect = query
        view = history.HistoryView(window, defer_load=True)
        view.setWindowFlag(Qt.Window, True)
        self.widgets.append(view)
        view.show()
        self.wait(entered.is_set)
        self.authenticate(window)
        release.set()
        self.wait(lambda: not view._reader.running)
        self.assertFalse(view._can_export_history_snapshot())
        self.assertIsNone(view._history_snapshot)

    def test_filter_changed_in_selector_cannot_export_old_snapshot(self):
        window, _ = self.window()
        view = self.view(window)
        def choose():
            view.filter_combo.setCurrentText('Todo')
            return str(self.destination)
        view._choose_pdf_destination.side_effect = choose
        view.generate_pdf()
        self.idle(window)
        window.history_pdf_controller._render.assert_not_called()

    def test_view_destruction_in_selector_keeps_slot_until_actual_return(self):
        window, _ = self.window()
        view = self.view(window)
        def choose():
            sip.delete(view)
            self.assertTrue(window.history_pdf_controller.state.busy)
            return str(self.destination)
        view._choose_pdf_destination.side_effect = choose
        view.generate_pdf()
        self.assertFalse(window.history_pdf_controller.state.busy)
        window.history_pdf_controller._render.assert_not_called()

    def test_cancel_render_on_hide_keeps_process_slot_until_worker_exit(self):
        window, _ = self.window()
        view = self.view(window)
        entered, release, hold = self.gate()
        window.history_pdf_controller._render = lambda *_: (hold(), DOCUMENT)[1]
        view.generate_pdf()
        self.wait(entered.is_set)
        view.hide()
        replacement = self.view(window)
        self.assertFalse(replacement.pdf_button.isEnabled())
        replacement.generate_pdf()
        replacement._choose_pdf_destination.assert_not_called()
        release.set()
        self.idle(window)
        self.assertEqual(self.destination.read_bytes(), b'original')
        self.assertTrue(replacement.pdf_button.isEnabled())
        view._show_pdf_error.assert_not_called()
        replacement._show_pdf_error.assert_not_called()

    def test_refresh_before_final_admission_cancels_prepared_job(self):
        window, _ = self.window()
        view = self.view(window)
        entered, release, hold = self.gate()
        window.history_pdf_controller._render = lambda *_: (hold(), DOCUMENT)[1]
        view.generate_pdf()
        self.wait(entered.is_set)
        view.load_history_async(force=True)
        release.set()
        self.idle(window)
        self.assertEqual(self.destination.read_bytes(), b'original')
        self.assertTrue(window.history_pdf_controller.last_result.cancelled)

    def test_admitted_rename_survives_logout_page_deletion_and_new_session(self):
        window, _ = self.window()
        view = self.view(window)
        entered, release, operation, _ = self.blocked_rename()
        view.generate_pdf()
        self.wait(entered.is_set)
        job = window.history_pdf_controller._job
        window.clear_authenticated_user()
        sip.delete(view)
        self.authenticate(window, actor=9)
        replacement = self.view(window)
        self.assertFalse(replacement.pdf_button.isEnabled())
        release.set()
        self.idle(window)
        self.assertFalse(job._thread.is_alive())
        self.assertEqual(operation.call_count, 1)
        self.assertEqual(self.destination.read_bytes(), DOCUMENT)
        replacement._show_pdf_error.assert_not_called()
        replacement._show_pdf_saved_warning.assert_not_called()

    def test_exit_after_permission_before_syscall_still_attempts_exactly_once(self):
        window, _ = self.window()
        view = self.view(window)
        entered, release, hold = self.gate()
        original_wait, original_replace = pdf_job.PDFExportJob._await_admission, pdf_job.os.replace
        def wait_permission(job):
            code = original_wait(job)
            if not code:
                hold()
            return code
        with (patch.object(pdf_job.PDFExportJob, '_await_admission', wait_permission),
              patch.object(pdf_job.os, 'replace', wraps=original_replace) as operation):
            view.generate_pdf()
            self.wait(entered.is_set)
            self.assertTrue(window.history_pdf_controller._job.state.admitted)
            operation.assert_not_called()
            window.request_exit()
            self.wait(lambda: window.control_controller.state.closed)
            self.assertFalse(window.control_runtime.closed)
            release.set()
            self.wait(lambda: window.control_runtime.closed)
        self.assertEqual(operation.call_count, 1)
        self.assertEqual(self.destination.read_bytes(), DOCUMENT)

    def test_control_six_offs_finish_while_admitted_pdf_and_alerts_are_blocked(self):
        window, control = self.window()
        view = self.view(window)
        alerts = AlertFixture()
        alerts.summary = {key: 0 for key in alerts.summary}
        alerts.release.clear()
        self.releases.append(alerts.release)
        window.alert_controller._factory = alerts.factory
        window._run_alert_tick()
        self.wait(alerts.entered.is_set)
        entered, release, _, _ = self.blocked_rename()
        view.generate_pdf()
        self.wait(entered.is_set)
        before = sum(item[0] == 'write' for item in control.trace)
        closed = []
        window.control_runtime.shutdown_ready.connect(closed.append)
        window.request_exit()
        self.wait(lambda: window.control_controller.state.closed)
        writes = [item for item in control.trace if item[0] == 'write'][before:]
        self.assertEqual(len(writes), 6)
        self.assertTrue(all(item[3] == 0 for item in writes))
        self.assertFalse(window.control_runtime.closed)
        alerts.release.set()
        self.wait(lambda: window.alert_controller.state.closed)
        self.assertFalse(window.control_runtime.closed)
        self.assertIn('PDF', window.control_runtime.wait_dialog.message.text())
        window.control_runtime._finish_quit.assert_not_called()
        self.assertEqual(closed, [])
        release.set()
        self.wait(lambda: window.control_runtime.closed)
        self.assertEqual(len(closed), 1)
        self.assertEqual(self.destination.read_bytes(), DOCUMENT)

    def test_pdf_finishes_first_but_close_waits_for_started_control(self):
        window, control = self.window()
        view = self.view(window)
        entered, release, control.command_hook = self.gate()
        token = window.get_authenticated_session_token()
        window.control_controller.set_state(token, 'fan', 1)
        self.wait(entered.is_set)
        view.generate_pdf()
        self.idle(window)
        window.request_exit()
        self.assertTrue(window.history_pdf_controller.state.closed)
        self.assertFalse(window.control_runtime.closed)
        release.set()
        self.wait(lambda: window.control_runtime.closed)

    def test_saved_diagnostic_failure_does_not_claim_unknown_save_and_reaches_exit_summary(self):
        window, _ = self.window()
        view = self.view(window)
        with patch.object(pdf_job, 'log_event', side_effect=OSError(PRIVATE)):
            view.generate_pdf()
            self.idle(window)
        self.assertTrue(window.history_pdf_controller.last_result.saved)
        view._show_pdf_error.assert_not_called()
        view._show_pdf_saved_warning.assert_called_once_with()
        window.request_exit()
        self.wait(lambda: window.control_runtime.closed)
        message = window.control_runtime.wait_dialog.message.text()
        self.assertIn('diagnósticos PDF sin confirmar: 1', message)
        self.assertIn('PDF sin confirmar: 0', message)
        self.assertNotIn(PRIVATE, message)

    def test_rename_failure_delivers_once_only_to_original_view_without_retry(self):
        window, _ = self.window()
        view = self.view(window)
        with patch.object(pdf_job.os, 'replace', side_effect=OSError(PRIVATE)) as operation:
            view.generate_pdf()
            self.idle(window)
        self.assertEqual(operation.call_count, 1)
        view._show_pdf_error.assert_called_once_with()
        self.assertEqual(window.history_pdf_controller.state.unconfirmed, 1)
        self.assertEqual(self.destination.read_bytes(), b'original')

    def test_exit_before_ready_cancels_render_and_waits_actual_join(self):
        window, _ = self.window()
        view = self.view(window)
        entered, release, hold = self.gate()
        window.history_pdf_controller._render = lambda *_: (hold(), DOCUMENT)[1]
        view.generate_pdf()
        self.wait(entered.is_set)
        job = window.history_pdf_controller._job
        window.request_exit()
        self.wait(lambda: window.control_controller.state.closed)
        self.assertFalse(window.control_runtime.closed)
        release.set()
        self.wait(lambda: window.control_runtime.closed)
        self.assertFalse(job._thread.is_alive())
        self.assertEqual(self.destination.read_bytes(), b'original')

    def test_wait_for_shutdown_keeps_qt_alive_until_pdf_join(self):
        window, _ = self.window()
        view = self.view(window)
        entered, release, _, _ = self.blocked_rename()
        view.generate_pdf()
        self.wait(entered.is_set)
        observations = []
        window.request_exit()
        QTimer.singleShot(80, lambda: (observations.append(not window.control_runtime.closed), release.set()))
        window.control_runtime.wait_for_shutdown()
        self.assertEqual(observations, [True])
        self.assertTrue(window.control_runtime.closed)

    def test_reentrant_exit_at_reservation_never_opens_selector(self):
        window, _ = self.window()
        view = self.view(window)
        def exit_if_selecting(state):
            if state.phase == 'selecting':
                window.request_exit()
        window.history_pdf_controller.state_changed.connect(exit_if_selecting)
        view.generate_pdf()
        self.wait(lambda: window.control_runtime.closed)
        view._choose_pdf_destination.assert_not_called()

    def test_provider_failure_after_selector_prevents_submission_without_private_error(self):
        window, _ = self.window()
        view = self.view(window)
        def choose():
            window.get_authenticated_session_token = Mock(side_effect=RuntimeError(PRIVATE))
            return str(self.destination)
        view._choose_pdf_destination.side_effect = choose
        view.generate_pdf()
        self.idle(window)
        window.history_pdf_controller._render.assert_not_called()
        view._show_pdf_error.assert_not_called()

    def test_saved_warning_nested_logout_does_not_present_again_in_new_session(self):
        window, _ = self.window()
        view = self.view(window)
        view._show_pdf_saved_warning.side_effect = window.clear_authenticated_user
        with patch.object(pdf_job, 'log_event', side_effect=OSError(PRIVATE)):
            view.generate_pdf()
            self.idle(window)
        view._show_pdf_saved_warning.assert_called_once_with()
        self.authenticate(window)
        replacement = self.view(window)
        QTest.qWait(30)
        replacement._show_pdf_saved_warning.assert_not_called()

    def test_deleted_view_during_saved_warning_cannot_escape_qt_slot_or_deny_saved(self):
        window, _ = self.window()
        view = self.view(window)
        def lose_parent():
            sip.delete(view)
            raise RuntimeError(PRIVATE)
        view._show_pdf_saved_warning.side_effect = lose_parent
        with patch.object(pdf_job, 'log_event', side_effect=OSError(PRIVATE)):
            view.generate_pdf()
            self.idle(window)
        self.assertTrue(window.history_pdf_controller.last_result.saved)
        self.assertEqual(window.history_pdf_controller.state.unconfirmed, 0)
        self.assertEqual(window.history_pdf_controller.state.diagnostic_failed, 2)
        self.assertEqual(self.destination.read_bytes(), DOCUMENT)
        view._show_pdf_error.assert_not_called()

    def test_selector_error_modal_failure_is_bounded_and_releases_actual_reservation(self):
        window, _ = self.window()
        view = self.view(window)
        view._choose_pdf_destination.side_effect = OSError(PRIVATE)
        view._show_pdf_error.side_effect = RuntimeError(PRIVATE)
        with patch.object(pdf_job, 'log_event') as diagnostic:
            view.generate_pdf()
        diagnostic.assert_not_called()
        self.assertFalse(window.history_pdf_controller.state.busy)
        self.assertEqual(window.history_pdf_controller.state.diagnostic_failed, 1)
        self.assertFalse(window.history_pdf_controller.presentation_failed(object()))
        self.assertEqual(self.destination.read_bytes(), b'original')

    def test_diagnostic_handler_retains_slot_and_close_until_actual_worker_exit(self):
        window, _ = self.window()
        view = self.view(window)
        entered, release, hold = self.gate()
        with patch.object(pdf_job, 'log_event', side_effect=lambda *a, **kw: hold()):
            view.generate_pdf()
            self.wait(entered.is_set)
            job = window.history_pdf_controller._job
            self.assertEqual(self.destination.read_bytes(), DOCUMENT)
            window.request_exit()
            self.wait(lambda: window.control_controller.state.closed)
            self.assertFalse(window.control_runtime.closed)
            self.assertTrue(job._thread.is_alive())
            release.set()
            self.wait(lambda: window.control_runtime.closed)
        self.assertFalse(job._thread.is_alive())

    def test_failure_after_logout_is_only_retained_in_process_not_shown_to_new_page(self):
        window, _ = self.window()
        view = self.view(window)
        entered, release, hold = self.gate()
        def fail(*args):
            hold()
            raise OSError(PRIVATE)
        with patch.object(pdf_job.os, 'replace', side_effect=fail) as operation:
            view.generate_pdf()
            self.wait(entered.is_set)
            window.clear_authenticated_user()
            self.authenticate(window)
            replacement = self.view(window)
            release.set()
            self.idle(window)
        self.assertEqual(operation.call_count, 1)
        self.assertEqual(window.history_pdf_controller.state.unconfirmed, 1)
        view._show_pdf_error.assert_not_called()
        replacement._show_pdf_error.assert_not_called()

    def test_cleanup_failure_is_retained_and_no_private_path_in_exit_warning(self):
        window, _ = self.window()
        view = self.view(window)
        def cannot_remove(path, *args, **kwargs):
            raise OSError(PRIVATE)
        with (patch.object(pdf_job.os, 'replace', side_effect=OSError(PRIVATE)),
              patch.object(Path, 'unlink', cannot_remove)):
            view.generate_pdf()
            self.idle(window)
        self.assertTrue(window.history_pdf_controller.last_result.cleanup_failed)
        self.assertEqual(window.history_pdf_controller.state.cleanup_failed, 1)
        window.request_exit()
        self.wait(lambda: window.control_runtime.closed)
        message = window.control_runtime.wait_dialog.message.text()
        self.assertIn('limpieza sin confirmar: 1', message)
        self.assertNotIn(PRIVATE, message)

    def test_start_failure_has_no_qt_filesystem_diagnostic_or_stranded_lease(self):
        window, _ = self.window()
        view = self.view(window)
        with (patch.object(pdf_job.Thread, 'start', side_effect=RuntimeError(PRIVATE)),
              patch.object(pdf_job, 'log_event') as diagnostic):
            view.generate_pdf()
            self.idle(window)
        diagnostic.assert_not_called()
        self.assertEqual(window.history_pdf_controller.state.unconfirmed, 1)
        view._show_pdf_error.assert_called_once_with()
        self.assertEqual(self.destination.read_bytes(), b'original')

    def test_runner_finally_keeps_instance_lock_until_pdf_join(self):
        window, _ = self.window()
        view = self.view(window)
        entered, release, _, _ = self.blocked_rename()
        view.generate_pdf()
        self.wait(entered.is_set)
        app, lock = Mock(), Mock()
        lock.acquire.return_value = True
        observed = []
        def event_loop():
            QTimer.singleShot(80, lambda: (observed.append(lock.release.called), release.set()))
            return 17
        app.exec_.side_effect = event_loop
        lock.release.side_effect = lambda: observed.append(window.control_runtime.closed)
        with (patch.object(main, 'apply_application_theme'),
              patch.object(main, 'DEVELOPMENT_MODE', True), patch.object(window, 'show_admin_panel'),
              patch.object(main.atexit, 'register'), patch.object(main.signal, 'signal')):
            code = main.run_desktop_application([], application_factory=lambda _: app,
                window_factory=lambda: window, instance_lock_factory=lambda: lock,
                logging_configurator=lambda: None)
        self.assertEqual(code, 17)
        self.assertEqual(observed, [False, True])
        lock.release.assert_called_once_with()

    def test_real_home_retirement_does_not_stop_process_pdf_poll_or_spawn_second_owner(self):
        class PageStub(control_cases.StubWidget):
            crop_changed = pyqtSignal()
            authentication_required = pyqtSignal()
            def on_crop_changed(self):
                pass
            def release_camera(self):
                pass
            def receive_sensor_data(self, value):
                pass
        window, _ = self.window()
        controller = window.history_pdf_controller
        with (patch.multiple('views.home_view', SummaryView=PageStub, SensorView=PageStub,
                             AlertView=PageStub, UserManagementView=PageStub,
                             CropManagementView=PageStub, AutomationView=PageStub, SmartRuleView=PageStub),
              patch('views.home_view.HomeView.showFullScreen')):
            window.show_admin_panel()
        home = window.admin_home
        home.show()
        home.stacked_layout.setCurrentIndex(3)
        view = home.history_widget
        self.wait(view._can_export_history_snapshot)
        view._choose_pdf_destination = Mock(return_value=str(self.destination))
        entered, release, operation, _ = self.blocked_rename()
        view.generate_pdf()
        self.wait(entered.is_set)
        window.switch_to_user_selection()
        self.assertFalse(hasattr(window, 'admin_home'))
        self.assertIs(window.history_pdf_controller, controller)
        self.assertTrue(controller._poll.isActive())
        release.set()
        self.idle(window)
        self.assertEqual(operation.call_count, 1)
        self.assertEqual(self.destination.read_bytes(), DOCUMENT)


if __name__ == '__main__':
    unittest.main()
