"""Prepared PDF coordinator; temp files/issued synthetic tokens, not Main wiring."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from dataclasses import FrozenInstanceError
from pathlib import Path
import tempfile
from threading import Event, Thread, get_ident
import time
import unittest
import weakref
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QObject, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog

from controllers import history_pdf_controller as pdf
from views import history_pdf_job as jobs


DOCUMENT = b'%PDF-synthetic\ncomplete\n%%EOF\n'
PRIVATE = 'SQL private@example.invalid /private/report.pdf password=synthetic'


class HistoryPDFControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.session = object()  # Issued identity, not an ID (DEV also has one).
        self.controllers, self.pages, self.releases = [], [], []
        self.directory = tempfile.TemporaryDirectory(prefix='hydrobox-pdf-controller-')
        self.path = Path(self.directory.name) / 'chosen.pdf'
        self.path.write_bytes(b'previous')

    def wait(self, predicate):
        deadline = time.monotonic() + 5
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate(), 'PDF coordinator did not reach expected state')

    def make(self, render=None, provider=None):
        controller = pdf.HistoryPDFController(provider or (lambda: self.session), render or (lambda *_: DOCUMENT))
        self.controllers.append(controller)
        page, context = self.bind(controller)
        return controller, page, context

    def bind(self, controller, generation=1, filter_name='Todo'):
        page = QObject()
        self.pages.append(page)
        return page, controller.bind_context(self.session, page, generation, filter_name)

    def request(self, filter_name='Todo'):
        return jobs.PDFExportRequest((), filter_name, (), (), 2026, str(self.path))

    def start(self, controller, context):
        lease = controller.reserve(context)
        self.assertIsNotNone(lease)
        self.assertTrue(controller.submit(lease, context, self.request(context.filter_name)))
        return lease

    def delayed_render(self):
        entered, release, calls = Event(), Event(), []
        self.releases.append(release)
        def render(snapshot, cancelled):
            calls.append((snapshot, cancelled, get_ident()))
            entered.set()
            if not release.wait(5):
                raise RuntimeError('synthetic gate timeout')
            return DOCUMENT
        return render, entered, release, calls

    def tearDown(self):
        for release in self.releases:
            release.set()
        for controller in self.controllers:
            controller.request_exit()
            if controller._job is None and controller._lease is not None:
                controller.release(controller._lease)
            self.wait(lambda: controller.state.closed)
            sip.delete(controller)
        for page in self.pages:
            if not sip.isdeleted(page):
                sip.delete(page)
        self.directory.cleanup()

    def test_inert_construction_and_public_state_has_no_identity_or_path(self):
        renderer = Mock(return_value=DOCUMENT)
        controller, _, context = self.make(renderer)
        QTest.qWait(30)
        renderer.assert_not_called()
        state = controller.state
        self.assertFalse(state.busy or state.closed or state.closing)
        self.assertEqual(state.phase, 'idle')
        self.assertIsNone(controller.last_result)
        self.assertNotIn(str(self.path), repr(state))
        with self.assertRaises(FrozenInstanceError):
            state.busy = True
        with self.assertRaises(FrozenInstanceError):
            context.generation = 8

    def test_invalid_inputs_no_id_only_session_or_qobject_renderer(self):
        controller, page, _ = self.make()
        for session, generation, filter_name in ((7, 1, 'Todo'), (None, 1, 'Todo'),
                                                (page, 1, 'Todo'), (self.session, True, 'Todo'),
                                                (self.session, -1, 'Todo'), (self.session, 1, 'invalid')):
            with self.subTest(generation=generation, filter=filter_name), self.assertRaises(ValueError):
                controller.bind_context(session, page, generation, filter_name)
        with self.assertRaises(TypeError):
            pdf.HistoryPDFController(None, lambda *_: DOCUMENT)
        class BadPort(QObject):
            def render(self, *_):
                return DOCUMENT
        port = BadPort()
        with self.assertRaises(TypeError):
            pdf.HistoryPDFController(lambda: self.session, port.render)

    def test_only_exact_context_and_reservation_not_equal_forgery(self):
        controller, _, context = self.make()
        fake = pdf.PDFContext(context.serial, context.generation, context.filter_name)
        self.assertEqual(fake, context)
        self.assertIsNone(controller.reserve(fake))
        lease = controller.reserve(context)
        self.assertFalse(controller.reservation_current(object(), context))
        self.assertFalse(controller.reservation_current(lease, fake))
        self.assertFalse(controller.submit(lease, None, self.request()))
        self.assertFalse(controller.submit(lease, fake, self.request()))
        self.assertFalse(controller.submit(lease, context, self.request('Mes anterior')))
        self.assertFalse(controller.release(object()))
        self.assertTrue(controller.release(lease))
        self.assertFalse(controller.release(lease))

    def test_reserve_blocks_other_page_and_reentrant_selector_until_return(self):
        controller, _, context = self.make()
        lease = controller.reserve(context)  # BEFORE opening nested selector.
        self.assertEqual(controller.state.phase, 'selecting')
        self.assertIsNone(controller.reserve(context))
        _, second = self.bind(controller, generation=2)
        self.assertFalse(controller.reservation_current(lease, context))
        self.assertIsNone(controller.reserve(second))
        self.assertTrue(controller.release(lease))
        next_lease = controller.reserve(second)
        self.assertIsNotNone(next_lease)
        self.assertFalse(controller.release(lease))
        self.assertTrue(controller.release(next_lease))

    def test_nested_dialog_cancel_or_error_releases_only_in_callers_finally(self):
        for failure in (False, True):
            controller, _, context = self.make()
            lease = controller.reserve(context)
            selector = QDialog()
            attempted = []
            def nested():
                attempted.append(controller.reserve(context))
                selector.reject()
            QTimer.singleShot(0, nested)
            try:
                selector.exec_()
                if failure:
                    raise OSError(PRIVATE)
            except OSError:
                pass
            finally:
                self.assertTrue(controller.state.busy)
                self.assertTrue(controller.release(lease))
                sip.delete(selector)
            self.assertEqual(attempted, [None])
            self.assertFalse(controller.state.busy)
            self.assertEqual(self.path.read_bytes(), b'previous')

    def test_reserve_signal_invalidation_releases_before_selector_opens(self):
        controller, _, context = self.make()
        controller.state_changed.connect(lambda state: controller.invalidate(context) if state.busy else None)
        self.assertIsNone(controller.reserve(context))
        self.assertFalse(controller.state.busy)

    def test_reserve_signal_exit_rejects_admission_and_closes(self):
        controller, _, context = self.make()
        controller.state_changed.connect(lambda state: controller.request_exit() if state.busy else None)
        self.assertIsNone(controller.reserve(context))
        self.assertTrue(controller.state.closed)

    def test_session_switch_inside_provider_guard_cannot_admit(self):
        action = []
        def provider():
            result = self.session
            if action:
                action.pop()()
            return result
        controller, _, context = self.make(provider=provider)
        lease = controller.reserve(context)
        action.append(lambda: controller.invalidate(context))
        self.assertFalse(controller.submit(lease, context, self.request()))
        self.assertIsNone(controller._job)
        self.assertTrue(controller.release(lease))

    def test_ready_offered_once_no_replace_until_exact_admission(self):
        controller, _, context = self.make()
        offered, delivered = [], []
        controller.ready.connect(offered.append)
        controller.finished.connect(lambda lease, result: delivered.append((lease, result, get_ident())))
        lease = self.start(controller, context)
        job = controller._job
        self.wait(lambda: len(offered) == 1)
        QTest.qWait(65)
        self.assertEqual(offered, [lease])
        self.assertEqual(self.path.read_bytes(), b'previous')
        self.assertFalse(controller.release(lease))
        self.assertFalse(controller.admit(object(), context))
        self.assertTrue(controller.admit(lease, context))
        self.assertFalse(controller.admit(lease, context))
        self.wait(lambda: not controller.state.busy)
        self.assertFalse(job._thread.is_alive())
        self.assertEqual(len(delivered), 1)
        self.assertIs(delivered[0][0], lease)
        self.assertTrue(delivered[0][1].saved)
        self.assertEqual(delivered[0][2], get_ident())
        self.assertIs(controller.last_result, delivered[0][1])
        self.assertEqual(self.path.read_bytes(), DOCUMENT)

    def test_delivery_keeps_slot_busy_and_guard_is_valid_only_during_original_delivery(self):
        controller, _, context = self.make()
        seen = []
        controller.ready.connect(lambda lease: controller.admit(lease, context))
        def receive(lease, result):
            seen.append(controller.can_present(lease, context))
            self.assertTrue(controller.state.busy)
            self.assertIsNone(controller.reserve(context))
            self.assertFalse(controller.release(lease))
            controller._collect()  # Nested events cannot redeliver/recollect.
            controller.invalidate(context)
            self.assertFalse(controller.can_present(lease, context))
        controller.finished.connect(receive)
        lease = self.start(controller, context)
        self.wait(lambda: not controller.state.busy)
        self.assertEqual(seen, [True])
        self.assertFalse(controller.can_present(lease, context))

    def test_cancel_during_render_keeps_qt_alive_and_blocks_new_context_until_cleanup(self):
        render, entered, release, calls = self.delayed_render()
        controller, _, context = self.make(render)
        offered, delivered, beats = [], [], []
        controller.ready.connect(offered.append)
        controller.finished.connect(lambda *args: delivered.append(args))
        lease = self.start(controller, context)
        self.assertTrue(entered.wait(3))
        controller.invalidate(context)
        self.session = object()
        _, next_context = self.bind(controller)
        self.assertIsNone(controller.reserve(next_context))
        timer = QTimer(controller)
        timer.setInterval(5)
        timer.timeout.connect(lambda: beats.append(1))
        timer.start()
        self.wait(lambda: len(beats) >= 3)
        timer.stop()
        self.assertTrue(controller.state.busy)
        self.assertFalse(controller.release(lease))
        release.set()
        self.wait(lambda: not controller.state.busy)
        self.assertTrue(controller.last_result.cancelled)
        self.assertEqual((offered, delivered), ([], []))
        self.assertEqual(len(calls), 1)
        self.assertNotEqual(calls[0][2], get_ident())
        self.assertEqual(self.path.read_bytes(), b'previous')
        next_lease = controller.reserve(next_context)
        self.assertIsNotNone(next_lease)
        controller.release(next_lease)

    def test_destroyed_page_is_not_retained_and_new_page_cannot_steal_slot(self):
        render, entered, release, _ = self.delayed_render()
        controller, page, context = self.make(render)
        original = weakref.ref(page)
        self.start(controller, context)
        self.assertTrue(entered.wait(3))
        self.pages.remove(page)
        sip.delete(page)
        del page
        self.assertIsNone(original())
        _, new_context = self.bind(controller)
        self.assertIsNone(controller.reserve(new_context))
        release.set()
        self.wait(lambda: not controller.state.busy)
        self.assertTrue(controller.last_result.cancelled)

    def test_same_actor_new_issued_session_never_reuses_old_context(self):
        from dataclasses import dataclass
        @dataclass(frozen=True)
        class Session:
            actor: int | None
            serial: int
        self.session = Session(7, 1)
        controller, _, context = self.make()
        lease = controller.reserve(context)
        self.session = Session(7, 2)
        self.assertFalse(controller.submit(lease, context, self.request()))
        controller.release(lease)
        self.session = Session(7, 3)
        self.assertIsNone(controller.reserve(context))
        _, fresh = self.bind(controller)
        current = controller.reserve(fresh)
        self.assertIsNotNone(current)
        controller.release(current)

    def test_generation_and_filter_rebind_invalidate_old_ready_permission(self):
        for generation, filter_name in ((2, 'Todo'), (1, 'Mes anterior')):
            controller, _, context = self.make()
            offered = []
            controller.ready.connect(offered.append)
            lease = self.start(controller, context)
            self.wait(lambda: bool(offered))
            _, new_context = self.bind(controller, generation=generation, filter_name=filter_name)
            self.assertFalse(controller.admit(lease, context))
            self.assertIsNone(controller.reserve(new_context))
            self.wait(lambda: not controller.state.busy)
            self.assertTrue(controller.last_result.cancelled)
            self.assertEqual(self.path.read_bytes(), b'previous')

    def test_ready_handler_invalidates_before_admit_so_no_save(self):
        controller, _, context = self.make()
        def reject(lease):
            controller.invalidate(context)
            self.assertFalse(controller.admit(lease, context))
        controller.ready.connect(reject)
        self.start(controller, context)
        self.wait(lambda: not controller.state.busy)
        self.assertTrue(controller.last_result.cancelled)
        self.assertEqual(self.path.read_bytes(), b'previous')

    def test_session_provider_change_or_failure_while_rendering_cancels_without_private_ui(self):
        for failure in (False, True):
            render, entered, release, _ = self.delayed_render()
            provider = Mock(side_effect=lambda: self.session)
            controller, _, context = self.make(render, provider)
            delivered = []
            controller.finished.connect(lambda *args: delivered.append(args))
            self.start(controller, context)
            self.assertTrue(entered.wait(3))
            if failure:
                provider.side_effect = RuntimeError(PRIVATE)
            else:
                self.session = object()
            self.wait(lambda: controller._job.state.cancel_requested)
            release.set()
            self.wait(lambda: not controller.state.busy)
            self.assertEqual(delivered, [])
            self.assertTrue(controller.last_result.cancelled)
            self.assertNotIn(PRIVATE, repr(controller.state))

    def test_observed_stale_session_does_not_revive_even_if_old_token_restored(self):
        render, entered, release, _ = self.delayed_render()
        controller, _, context = self.make(render)
        original = self.session
        lease = self.start(controller, context)
        self.assertTrue(entered.wait(3))
        self.session = object()
        self.wait(lambda: controller._scope is None)
        self.session = original  # A trusted runtime should never recycle this.
        self.assertFalse(controller.admit(lease, context))
        release.set()
        self.wait(lambda: not controller.state.busy)
        self.assertIsNone(controller.reserve(context))

    def blocked_save(self):
        entered, release, calls = Event(), Event(), []
        self.releases.append(release)
        replace = os.replace
        def save(stage, destination):
            calls.append((stage, destination, get_ident()))
            entered.set()
            if not release.wait(5):
                raise RuntimeError('synthetic save timeout')
            replace(stage, destination)
        return save, entered, release, calls

    def test_admitted_save_survives_page_destruction_session_change_and_no_old_delivery(self):
        save, entered, release, calls = self.blocked_save()
        controller, page, context = self.make()
        delivered = []
        controller.finished.connect(lambda *args: delivered.append(args))
        controller.ready.connect(lambda lease: controller.admit(lease, context))
        with patch.object(jobs.os, 'replace', side_effect=save):
            lease = self.start(controller, context)
            self.wait(entered.is_set)
            sip.delete(page)
            self.session = object()
            _, next_context = self.bind(controller)
            self.assertIsNone(controller.reserve(next_context))
            self.assertFalse(controller.release(lease))
            self.assertTrue(controller.state.busy)
            release.set()
            self.wait(lambda: not controller.state.busy)
        self.assertTrue(controller.last_result.saved)
        self.assertEqual(delivered, [])
        self.assertEqual(len(calls), 1)
        self.assertNotEqual(calls[0][2], get_ident())
        self.assertEqual(Path(calls[0][1]), self.path)
        self.assertEqual(self.path.read_bytes(), DOCUMENT)

    def test_context_change_after_admit_before_syscall_still_saves_once(self):
        entered, release = Event(), Event()
        self.releases.append(release)
        class Paused(jobs.PDFExportJob):
            def _await_admission(self):
                code = super()._await_admission()
                entered.set()
                release.wait(5)
                return code
        controller, _, context = self.make()
        with patch.object(pdf, 'PDFExportJob', Paused):
            def approve(lease):
                self.assertTrue(controller.admit(lease, context))
                controller.invalidate(context)
            controller.ready.connect(approve)
            self.start(controller, context)
            self.wait(entered.is_set)
            self.assertFalse(controller._job.state.cancel_requested)
            self.assertEqual(self.path.read_bytes(), b'previous')
            release.set()
            self.wait(lambda: not controller.state.busy)
        self.assertTrue(controller.last_result.saved)

    def test_exit_waits_selector_return_and_shutdown_signal_once(self):
        controller, _, context = self.make()
        lease = controller.reserve(context)
        closed = []
        controller.shutdown_ready.connect(closed.append)
        controller.request_exit()
        self.assertFalse(controller.request_exit())
        self.assertFalse(controller.state.closed)
        self.assertTrue(controller.state.busy)
        self.assertIsNone(controller.reserve(context))
        self.assertFalse(controller.submit(lease, context, self.request()))
        self.assertTrue(controller.release(lease))
        self.assertTrue(controller.state.closed)
        self.assertEqual(closed, [None])
        self.assertIsNone(controller._provider)
        self.assertIsNone(controller._render)

    def test_exit_before_admission_cancels_and_waits_renderer_without_ready(self):
        render, entered, release, _ = self.delayed_render()
        controller, _, context = self.make(render)
        offered, closed = [], []
        controller.ready.connect(offered.append)
        controller.shutdown_ready.connect(closed.append)
        self.start(controller, context)
        self.assertTrue(entered.wait(3))
        controller.request_exit()
        QTest.qWait(35)
        self.assertTrue(controller.state.busy)
        self.assertFalse(controller.state.closed)
        release.set()
        self.wait(lambda: controller.state.closed)
        self.assertEqual(offered, [])
        self.assertEqual(len(closed), 1)
        self.assertTrue(closed[0].cancelled)

    def test_exit_after_admission_waits_disk_join_and_keeps_qt_alive(self):
        save, entered, release, _ = self.blocked_save()
        controller, _, context = self.make()
        controller.ready.connect(lambda lease: controller.admit(lease, context))
        with patch.object(jobs.os, 'replace', side_effect=save):
            self.start(controller, context)
            self.wait(entered.is_set)
            job = controller._job
            controller.request_exit()
            beats = []
            timer = QTimer(controller)
            timer.setInterval(5)
            timer.timeout.connect(lambda: beats.append(1))
            timer.start()
            self.wait(lambda: len(beats) >= 3)
            timer.stop()
            self.assertTrue(controller.state.busy)
            self.assertFalse(controller.state.closed)
            release.set()
            self.wait(lambda: controller.state.closed)
            self.assertFalse(job._thread.is_alive())
        self.assertTrue(controller.last_result.saved)

    def test_exit_during_result_delivery_keeps_slot_then_closes(self):
        controller, _, context = self.make()
        controller.ready.connect(lambda lease: controller.admit(lease, context))
        def delivered(lease, result):
            controller.request_exit()
            self.assertFalse(controller.state.closed)
            self.assertTrue(controller.state.busy)
            self.assertFalse(controller.can_present(lease, context))
        controller.finished.connect(delivered)
        self.start(controller, context)
        self.wait(lambda: controller.state.closed)
        self.assertTrue(controller.last_result.saved)

    def test_close_waits_actual_thread_tail_even_after_result_finished(self):
        entered, release = Event(), Event()
        self.releases.append(release)
        class Tail(jobs.PDFExportJob):
            def _run(self):
                super()._run()
                entered.set()
                release.wait(5)
        controller, _, context = self.make()
        controller.ready.connect(lambda lease: controller.admit(lease, context))
        with patch.object(pdf, 'PDFExportJob', Tail):
            self.start(controller, context)
            self.wait(entered.is_set)
            self.assertEqual(controller.state.phase, 'finished')
            controller.request_exit()
            QTest.qWait(30)
            self.assertFalse(controller.state.closed)
            self.assertTrue(controller.state.busy)
            release.set()
            self.wait(lambda: controller.state.closed)
        self.assertTrue(controller.last_result.saved)

    def test_start_constructor_failure_is_retained_bounded_and_not_retried(self):
        controller, _, context = self.make()
        with patch.object(pdf, 'PDFExportJob', side_effect=OSError(PRIVATE)) as factory, patch.object(jobs, 'log_event') as log:
            lease = self.start(controller, context)
            self.assertFalse(controller.state.busy)
            self.assertEqual(controller.last_result.code, 'PDF_START_FAILED')
            self.assertEqual(controller.state.unconfirmed, 1)
            self.assertEqual(factory.call_count, 1)
            self.assertNotIn(PRIVATE, str(log.call_args_list))
            self.assertFalse(controller.can_present(lease, context))

    def test_thread_start_failure_collects_terminal_receipt_without_duplicate_start(self):
        controller, _, context = self.make()
        with patch.object(Thread, 'start', side_effect=OSError(PRIVATE)) as start:
            self.start(controller, context)
            self.wait(lambda: not controller.state.busy)
            self.assertEqual(controller.last_result.code, 'PDF_START_FAILED')
            self.assertEqual(start.call_count, 1)

    def test_render_failure_not_exposed_and_next_export_requires_explicit_new_reservation(self):
        render = Mock(side_effect=RuntimeError(PRIVATE))
        controller, _, context = self.make(render)
        with patch.object(jobs, 'log_event') as log:
            self.start(controller, context)
            self.wait(lambda: not controller.state.busy)
            QTest.qWait(35)
            self.assertEqual(render.call_count, 1)
            self.assertEqual(controller.last_result.code, 'PDF_PREPARE_FAILED')
            self.assertNotIn(PRIVATE, str(log.call_args_list))
            self.assertEqual(controller.state.unconfirmed, 1)
        self.assertIsNotNone(controller.reserve(context))

    def test_ready_timeout_does_not_late_admit_or_keep_slot_forever(self):
        class Short(jobs.PDFExportJob):
            def __init__(self, request, render):
                super().__init__(request, render, ready_timeout=.1)
        controller, _, context = self.make()
        with patch.object(pdf, 'PDFExportJob', Short):
            lease = self.start(controller, context)
            self.wait(lambda: not controller.state.busy)
        self.assertEqual(controller.last_result.code, 'PDF_READY_TIMEOUT')
        self.assertFalse(controller.admit(lease, context))
        self.assertEqual(self.path.read_bytes(), b'previous')

    def test_diagnostic_failure_after_saved_does_not_deny_or_repeat_save(self):
        controller, _, context = self.make()
        controller.ready.connect(lambda lease: controller.admit(lease, context))
        with patch.object(jobs, 'log_event', side_effect=OSError(PRIVATE)), patch.object(
                jobs.os, 'replace', wraps=os.replace) as rename:
            self.start(controller, context)
            self.wait(lambda: not controller.state.busy)
            self.assertTrue(controller.last_result.saved)
            self.assertEqual(controller.state.unconfirmed, 0)
            self.assertEqual(controller.state.diagnostic_failed, 1)
            self.assertEqual(rename.call_count, 1)
        self.assertEqual(self.path.read_bytes(), DOCUMENT)

    def test_cleanup_failure_retained_after_old_context_retired(self):
        controller, _, context = self.make()
        ready = []
        controller.ready.connect(ready.append)
        self.start(controller, context)
        self.wait(lambda: bool(ready))
        with patch.object(Path, 'unlink', side_effect=PermissionError(PRIVATE)), patch.object(jobs, 'log_event') as log:
            controller.invalidate(context)
            self.wait(lambda: not controller.state.busy)
            self.assertTrue(controller.last_result.cancelled)
            self.assertEqual(controller.state.cleanup_failed, 1)
            self.assertTrue(controller.last_result.cleanup_failed)
            self.assertNotIn(PRIVATE, str(log.call_args_list))
        self.assertEqual(self.path.read_bytes(), b'previous')

    def test_controller_methods_are_rejected_on_non_qt_owner_thread(self):
        controller, _, context = self.make()
        errors = []
        def misuse():
            for call in (lambda: controller.state, lambda: controller.reserve(context), controller.request_exit):
                try:
                    call()
                except RuntimeError:
                    errors.append(1)
        worker = Thread(target=misuse)
        worker.start()
        worker.join(3)
        self.assertFalse(worker.is_alive())
        self.assertEqual(errors, [1, 1, 1])

    def test_exit_waits_blocked_cleanup_and_rejects_release_or_reuse(self):
        entered, release = Event(), Event()
        self.releases.append(release)
        unlink = Path.unlink
        def blocked(path, **kwargs):
            entered.set()
            release.wait(5)
            unlink(path, **kwargs)
        controller, _, context = self.make()
        offered = []
        controller.ready.connect(offered.append)
        lease = self.start(controller, context)
        self.wait(lambda: bool(offered))
        with patch.object(Path, 'unlink', blocked):
            controller.request_exit()
            self.wait(entered.is_set)
            self.assertTrue(controller.state.busy)
            self.assertFalse(controller.state.closed)
            self.assertFalse(controller.release(lease))
            self.assertFalse(controller.admit(lease, context))
            release.set()
            self.wait(lambda: controller.state.closed)
        self.assertTrue(controller.last_result.cancelled)
        self.assertEqual(list(self.path.parent.iterdir()), [self.path])

    def test_stale_session_observed_during_result_delivery_cannot_revive_context(self):
        controller, _, context = self.make()
        controller.ready.connect(lambda lease: controller.admit(lease, context))
        original, delivered = self.session, []
        controller.finished.connect(lambda *_: setattr(self, 'session', object()))
        controller.finished.connect(lambda lease, result: delivered.append(controller.can_present(lease, context)))
        self.start(controller, context)
        self.wait(lambda: not controller.state.busy)
        self.session = original
        self.assertIsNone(controller.reserve(context))
        self.assertEqual(delivered, [False])
        self.assertTrue(controller.last_result.saved)

    def test_disconnect_already_removed_does_not_break_cancel_or_shutdown(self):
        controller, page, context = self.make()
        page.destroyed.disconnect()
        self.assertTrue(controller.invalidate(context))
        self.assertTrue(controller.request_exit())
        self.assertTrue(controller.state.closed)

    def test_bind_state_signal_reentry_cannot_return_a_retired_context(self):
        controller, _, original = self.make()
        # Make the reservation change state (busy selecting), then invalidate from
        # a state callback before the reserve caller can open a dialog.
        observed = []
        def changed(state):
            if state.busy:
                self.session = object()
                observed.append(True)
        controller.state_changed.connect(changed)
        self.assertIsNone(controller.reserve(original))
        self.assertEqual(observed, [True])
        self.assertIsNone(controller._scope)
        self.assertFalse(controller.state.busy)

    def test_blocked_worker_log_waits_without_holding_qt_or_closing_early(self):
        entered, release, logging_threads = Event(), Event(), []
        self.releases.append(release)
        def log(*args, **kwargs):
            logging_threads.append(get_ident())
            entered.set()
            release.wait(5)
        controller, _, context = self.make()
        controller.ready.connect(lambda lease: controller.admit(lease, context))
        with patch.object(jobs, 'log_event', side_effect=log):
            self.start(controller, context)
            self.wait(entered.is_set)
            self.assertEqual(self.path.read_bytes(), DOCUMENT)
            controller.request_exit()
            beats = []
            timer = QTimer(controller)
            timer.setInterval(5)
            timer.timeout.connect(lambda: beats.append(1))
            timer.start()
            self.wait(lambda: len(beats) >= 3)
            timer.stop()
            self.assertTrue(controller.state.busy)
            self.assertFalse(controller.state.closed)
            release.set()
            self.wait(lambda: controller.state.closed)
        self.assertTrue(controller.last_result.saved)
        self.assertNotEqual(logging_threads, [get_ident()])
