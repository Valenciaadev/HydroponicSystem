"""Accepted writes are single-flight and off Qt; stale pages own no result."""
from contextlib import ExitStack
from threading import Event, get_ident
import unittest
from unittest.mock import Mock, patch

from PyQt5.QtCore import QEvent, QThreadPool, QTimer
from PyQt5.QtTest import QSignalSpy, QTest

from tests import test_crop_read_responsiveness as fixtures
from views import crop_management_view as crops, crop_writes as writes


class CropWriteResponsivenessTests(unittest.TestCase):
    setUpClass = fixtures.CropReadResponsivenessTests.__dict__['setUpClass']
    wait = fixtures.CropReadResponsivenessTests.wait

    def setUp(self):
        fixtures.CropReadResponsivenessTests.setUp(self)
        self.stack = ExitStack()
        self.query = self.stack.enter_context(patch.object(crops, 'get_crops', return_value=fixtures.ROWS))
        self.stack.enter_context(patch.object(crops, 'get_sensors_data', return_value=fixtures.RANGES))

    def tearDown(self):
        try:
            fixtures.CropReadResponsivenessTests.tearDown(self)
        finally:
            self.stack.close()

    def view(self):
        view = crops.CropManagementView(self.parent, defer_load=True)
        self.views.append(view)
        view.show()
        self.settled(view)
        self.query.reset_mock()
        return view

    def settled(self, view):
        self.wait(lambda: not view._selection_writer.running and not view._reader.running)

    def delayed_write(self, result=True, *, fail=False):
        entered, release = Event(), Event()
        self.releases.append(release)
        calls = []
        def operation(crop_id):
            calls.append((crop_id, get_ident()))
            entered.set()
            if not release.wait(5):
                raise AssertionError('Test write not released')
            if fail:
                raise RuntimeError(fixtures.DIAGNOSTIC)
            return result
        return operation, entered, release, calls

    def begin(self, view, operation):
        self.stack.enter_context(patch.object(crops, 'update_crop_selection', side_effect=operation))
        view.handle_crop_selection(8)
        self.wait(lambda: not view._selection_timer.isActive())

    def test_blocked_write_keeps_qt_alive_and_delivers_on_qt_after_reconciliation(self):
        self.assert_live_write(timer_interval=5)

    def test_live_write_probe_accepts_slower_timer_without_a_60ms_latency_claim(self):
        self.assert_live_write(timer_interval=40)

    def assert_live_write(self, *, timer_interval):
        view = self.view()
        operation, entered, release, calls = self.delayed_write()
        delivered, original = [], view._crop_write_completed
        view._crop_write_completed = lambda *args: (delivered.append(get_ident()), original(*args))
        spy = QSignalSpy(view.crop_changed)
        self.query.return_value = fixtures.SELECTED
        self.begin(view, operation)
        self.assertTrue(entered.wait(1))
        self.assertEqual(len(spy), 0)
        self.assertEqual(view._loaded_crops, fixtures.ROWS)
        ticks = []
        timer = QTimer()
        timer.timeout.connect(lambda: ticks.append(get_ident()))
        timer.start(timer_interval)
        try:
            # Qt may coalesce overdue ticks. Prove progress while the WRITE is
            # still held, not an unsupported three-ticks-in-60ms timing SLA.
            self.wait(lambda: len(ticks) >= 3)
        finally:
            timer.stop()
        self.assertGreaterEqual(len(ticks), 3)
        self.assertFalse(release.is_set())
        self.assertTrue(view._selection_writer.running)
        self.assertEqual(set(ticks), {get_ident()})
        self.assertFalse(view.select_crop_button.isEnabled())
        self.assertFalse(view.refresh_button.isEnabled())
        self.assertEqual(view.select_crop_button.text(), 'Guardando…')
        self.query.assert_not_called()
        release.set()
        self.settled(view)
        self.assertNotEqual(calls[0][1], get_ident())
        self.assertEqual(delivered, [get_ident()])
        self.assertEqual(list(spy), [[8]])
        self.assertEqual(view._loaded_crops, fixtures.SELECTED)
        self.query.assert_called_once_with(strict=True)

    def test_confirmed_write_does_not_emit_before_delayed_postwrite_read(self):
        view = self.view()
        entered, release = Event(), Event()
        self.releases.append(release)
        def read(**kwargs):
            entered.set()
            release.wait(5)
            return fixtures.SELECTED
        self.query.side_effect = read
        spy = QSignalSpy(view.crop_changed)
        self.begin(view, Mock(return_value=True))
        self.wait(entered.is_set)
        self.assertEqual(list(spy), [])
        self.assertTrue(view._selection_pending)
        release.set()
        self.settled(view)
        self.assertEqual(list(spy), [[8]])

    def test_ambiguous_false_and_private_exception_reread_without_retry_or_confirmation(self):
        for failure in (False, True):
            with self.subTest(exception=failure):
                view = self.view()
                operation, entered, release, calls = self.delayed_write(False, fail=failure)
                spy = QSignalSpy(view.crop_changed)
                log = self.stack.enter_context(patch.object(writes, 'log_event'))
                self.begin(view, operation)
                self.assertTrue(entered.wait(1))
                release.set()
                self.settled(view)
                self.assertEqual(len(calls), 1)
                self.assertEqual(list(spy), [])
                self.assertIn('No se pudo confirmar', view.selection_notice.text())
                self.assertNotIn('revert', view.selection_notice.text())
                self.assertNotIn(fixtures.DIAGNOSTIC, repr(log.call_args_list) + view.selection_notice.text())
                self.query.assert_called_once_with(strict=True)
                view.close()

    def test_duplicate_entrypoints_and_refresh_do_not_overlap_or_repeat_write(self):
        view = self.view()
        operation, entered, release, calls = self.delayed_write()
        self.begin(view, operation)
        self.assertTrue(entered.wait(1))
        for _ in range(3):
            view.handle_crop_selection(7)
            view.finalize_db_update(7)
            view.load_crops_async()
            view.load_crops()
            view.show_crop_selection_dialog()
        self.assertEqual(len(calls), 1)
        self.assertIsNone(view.dialog)
        self.query.assert_not_called()
        release.set()
        self.settled(view)
        self.assertEqual(len(calls), 1)
        self.query.assert_called_once_with(strict=True)

    def test_hide_reopen_keeps_write_slot_and_discards_old_confirmation_for_same_or_new_user(self):
        for user_id in (7, 9):
            with self.subTest(user_id=user_id):
                self.parent.current_id = 7
                view = self.view()
                operation, entered, release, calls = self.delayed_write()
                spy = QSignalSpy(view.crop_changed)
                self.begin(view, operation)
                self.assertTrue(entered.wait(1))
                view.hide()
                self.parent.current_id = user_id
                view.show()
                self.app.processEvents()
                self.assertTrue(view._selection_writer.running)
                self.assertFalse(view._selection_pending)
                self.assertFalse(view.select_crop_button.isEnabled())
                view.handle_crop_selection(7)
                self.assertEqual(len(calls), 1)
                self.query.assert_not_called()
                release.set()
                self.settled(view)
                self.assertEqual(list(spy), [])
                self.assertEqual(len(calls), 1)
                self.query.assert_called_once_with(strict=True)
                self.assertTrue(view.select_crop_button.isEnabled())
                view.close()

    def test_identity_change_without_hide_cannot_emit_or_keep_old_snapshot(self):
        view = self.view()
        operation, entered, release, _ = self.delayed_write()
        spy = QSignalSpy(view.crop_changed)
        self.begin(view, operation)
        self.assertTrue(entered.wait(1))
        self.parent.current_id = 9
        self.query.return_value = fixtures.SELECTED
        release.set()
        self.settled(view)
        self.assertEqual(list(spy), [])
        self.assertEqual(view._loaded_crops, fixtures.SELECTED)
        self.assertFalse(view._selection_pending)

    def test_write_accepted_by_pool_still_runs_once_after_hide_without_widget_capture(self):
        view = self.view()
        write = self.stack.enter_context(patch.object(crops, 'update_crop_selection', return_value=True))
        pool = QThreadPool.globalInstance()
        with patch.object(pool, 'start') as start:
            view.handle_crop_selection(8)
            self.wait(lambda: view._selection_writer.running)
        job = start.call_args.args[0]
        self.assertNotIn('self', job.operation.__code__.co_freevars)
        view.hide()
        write.assert_not_called()
        pool.start(job)
        self.settled(view)
        write.assert_called_once_with(8)
        self.query.assert_not_called()

    def test_destroyed_view_drops_delivery_but_does_not_abort_accepted_write(self):
        view = self.view()
        operation, entered, release, calls = self.delayed_write()
        completed = self.stack.enter_context(patch.object(view, '_crop_write_completed'))
        self.begin(view, operation)
        self.assertTrue(entered.wait(1))
        job = view._selection_writer._job
        self.views.remove(view)
        view.deleteLater()
        self.app.sendPostedEvents(None, QEvent.DeferredDelete)
        release.set()
        self.wait(lambda: job.operation is None)
        self.app.processEvents()
        completed.assert_not_called()
        self.assertEqual(len(calls), 1)

    def test_failed_refresh_after_confirmed_write_does_not_claim_rollback(self):
        view = self.view()
        spy = QSignalSpy(view.crop_changed)
        self.query.side_effect = RuntimeError(fixtures.DIAGNOSTIC)
        with patch.object(crops, 'log_event'):
            self.begin(view, Mock(return_value=True))
            self.settled(view)
        self.assertEqual(list(spy), [[8]])
        self.assertIn('se guardó', view.selection_notice.text())
        self.assertIsNone(view._loaded_crops)
        self.assertTrue(view.select_crop_button.isEnabled())

    def test_failure_to_dispatch_is_unconfirmed_and_releases_controls(self):
        view = self.view()
        write = self.stack.enter_context(patch.object(crops, 'update_crop_selection'))
        with patch.object(view._selection_writer, 'start', side_effect=RuntimeError(fixtures.DIAGNOSTIC)), \
                patch.object(writes, 'log_event') as log:
            view.handle_crop_selection(8)
            self.wait(lambda: not view._selection_timer.isActive())
            self.settled(view)
        write.assert_not_called()
        self.assertIn('No se pudo confirmar', view.selection_notice.text())
        self.assertTrue(view.select_crop_button.isEnabled())
        self.assertNotIn(fixtures.DIAGNOSTIC, repr(log.call_args_list))

    def test_discarded_read_cannot_release_write_guard_or_overlap_postwrite_refresh(self):
        view = self.view()
        read_entered, read_release = Event(), Event()
        self.releases.append(read_release)
        def old_read(**kwargs):
            read_entered.set()
            read_release.wait(5)
            return fixtures.ROWS
        self.query.side_effect = old_read
        view.load_crops_async()
        self.assertTrue(read_entered.wait(1))
        operation, entered, release, calls = self.delayed_write()
        self.begin(view, operation)
        self.assertTrue(entered.wait(1))
        read_release.set()
        self.wait(lambda: not view._reader.running)
        self.assertTrue(view._selection_writer.running)
        self.assertTrue(view._selection_pending)
        self.assertFalse(view.select_crop_button.isEnabled())
        self.query.side_effect = None
        self.query.return_value = fixtures.SELECTED
        release.set()
        self.settled(view)
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.query.call_count, 2)
        self.assertEqual(view._loaded_crops, fixtures.SELECTED)

    def test_identity_failure_before_dispatch_never_accepts_write_or_keeps_old_data(self):
        view = self.view()
        with patch.object(view, '_queue_crop_selection') as queue:
            view.handle_crop_selection(8)
        write = self.stack.enter_context(patch.object(crops, 'update_crop_selection'))
        with patch.object(self.parent, 'get_authenticated_user_id', side_effect=RuntimeError(fixtures.DIAGNOSTIC)), \
                patch.object(crops, 'log_event') as log:
            queue.call_args.args[0]()
        write.assert_not_called()
        self.assertFalse(view._selection_writer.running)
        self.assertFalse(view._selection_pending)
        self.assertIsNone(view._loaded_crops)
        self.assertNotIn(fixtures.DIAGNOSTIC, repr(log.call_args_list) + view.selection_notice.text())
