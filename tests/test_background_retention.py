"""Queued errors must not keep failed READ/PDF frames alive until cyclic GC."""
import gc
import os
import unittest
import weakref
from unittest.mock import patch
from threading import Event, get_ident
from time import monotonic

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QCoreApplication, QEvent, QThreadPool, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QWidget
from views.background import BackgroundCall, _Work


class Payload:
    pass


class DiagnosticError(ValueError):
    errno = 1062


class BackgroundRetentionTests(unittest.TestCase):
    def setUp(self):
        enabled = gc.isenabled()
        gc.disable()
        self.addCleanup(gc.enable if enabled else gc.disable)

    def run_work(self, operation):
        work = _Work(operation)
        received = []
        work.signals.done.connect(received.append, Qt.DirectConnection)
        work.run()
        self.assertEqual(len(received), 1)
        return work, received[0]

    def test_success_releases_callable_capture_even_while_work_is_retained(self):
        class Operation:
            def __init__(self):
                self.payload = Payload()
            def __call__(self):
                return 7
        operation = Operation()
        reference = weakref.ref(operation.payload)
        work = _Work(operation)
        del operation
        received = []
        work.signals.done.connect(received.append, Qt.DirectConnection)
        work.run()
        self.assertEqual(received, [(True, 7)])
        self.assertIsNone(reference())
        self.assertIsNone(work.operation)

    def test_failed_frame_released_without_gc_and_error_metadata_preserved(self):
        references = []
        def query():
            payload = Payload()
            references.append(weakref.ref(payload))
            raise DiagnosticError("Known public validation")
        work, (success, error) = self.run_work(query)
        self.assertFalse(success)
        self.assertIsInstance(error, DiagnosticError)
        self.assertEqual((error.errno, error.args), (1062, ("Known public validation",)))
        self.assertIsNone(error.__traceback__)
        self.assertIsNone(references[0]())
        self.assertIsNone(work.operation)

    def test_cause_context_shared_and_cyclic_chains_lose_frames_not_diagnostics(self):
        references, errors = [], []
        def query():
            payload = Payload()
            references.append(weakref.ref(payload))
            try:
                raise DiagnosticError("inner")
            except DiagnosticError as inner:
                try:
                    raise RuntimeError("middle") from inner
                except RuntimeError as middle:
                    outer = ValueError("outer")
                    errors.extend((inner, middle, outer))
                    inner.__cause__ = outer  # Graph traversal must terminate.
                    raise outer from middle
        _, (success, error) = self.run_work(query)
        self.assertFalse(success)
        self.assertIs(error, errors[2])
        self.assertIs(error.__cause__, errors[1])
        self.assertIs(error.__context__, errors[1])
        self.assertIs(errors[1].__cause__, errors[0])
        self.assertIs(errors[0].__cause__, error)
        self.assertTrue(error.__suppress_context__)
        self.assertEqual([str(item) for item in errors], ["inner", "middle", "outer"])
        self.assertTrue(all(item.__traceback__ is None for item in errors))
        self.assertIsNone(references[0]())

    def test_returned_payload_is_not_removed_or_reinterpreted(self):
        payload = Payload()
        _, (success, result) = self.run_work(lambda: payload)
        self.assertTrue(success)
        self.assertIs(result, payload)


class QueuedBackgroundRetentionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.owner = QWidget()
        self.reader = BackgroundCall(self.owner)
        self.gates = []
        enabled = gc.isenabled()
        gc.disable()
        self.addCleanup(gc.enable if enabled else gc.disable)

    def tearDown(self):
        for gate in self.gates:
            gate.set()
        QThreadPool.globalInstance().waitForDone(5000)
        self.app.processEvents()
        if self.owner is not None:
            self.owner.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.app.processEvents()

    def wait(self, condition):
        deadline = monotonic() + 5
        while not condition() and monotonic() < deadline:
            self.app.processEvents()
            QTest.qWait(5)
        self.assertTrue(condition())

    def delayed_failure(self):
        entered, release = Event(), Event()
        self.gates.append(release)
        references, threads = [], []
        def query():
            payload = Payload()
            references.append(weakref.ref(payload))
            threads.append(get_ident())
            entered.set()
            release.wait(5)
            raise DiagnosticError("Known public validation")
        return query, entered, release, references, threads

    def test_queued_failure_releases_payload_before_qt_delivery_without_gc(self):
        query, entered, release, references, threads = self.delayed_failure()
        received, finished = [], []
        self.reader.finished.connect(lambda: finished.append(get_ident()))
        self.reader.start(query, self.fail, lambda error: received.append((error, get_ident())))
        self.assertTrue(entered.wait(1))
        release.set()
        self.assertTrue(QThreadPool.globalInstance().waitForDone(5000))
        # Do not process Qt events yet: the queued error itself must be frame-free.
        self.assertTrue(self.reader.running)
        self.assertIsNone(references[0]())
        self.assertEqual(received, [])
        self.wait(lambda: not self.reader.running)
        self.assertEqual((received[0][0].errno, received[0][1]), (1062, get_ident()))
        self.assertIsNone(received[0][0].__traceback__)
        self.assertNotEqual(threads, [get_ident()])
        self.assertEqual(finished, [get_ident()])

    def test_cancel_delivery_retains_slot_but_not_failed_payload_after_completion(self):
        query, entered, release, references, _ = self.delayed_failure()
        received = []
        self.reader.start(query, received.append, received.append)
        self.assertTrue(entered.wait(1))
        self.reader.cancel_delivery()
        self.assertTrue(self.reader.running)
        self.assertFalse(self.reader.start(lambda: 1, received.append, received.append))
        release.set()
        self.wait(lambda: not self.reader.running)
        self.assertEqual(received, [])
        self.assertIsNone(references[0]())

    def test_cancel_pending_releases_queued_capture_but_retains_owner_until_delivery(self):
        class Operation:
            def __init__(self):
                self.payload = Payload()
            def __call__(self):
                raise AssertionError('Cancelled queued operation must not run')
        operation = Operation()
        reference = weakref.ref(operation.payload)
        jobs, received = [], []
        with patch.object(QThreadPool, 'start', side_effect=jobs.append):
            self.reader.start(operation, received.append, received.append)
        del operation
        self.assertTrue(self.reader.cancel_pending())
        self.assertFalse(self.reader.cancel_pending())
        self.assertIsNone(reference())
        self.assertTrue(self.reader.running)
        self.assertFalse(self.reader.start(lambda: None, received.append, received.append))
        jobs[0].run()
        self.wait(lambda: not self.reader.running)
        self.assertEqual(received, [])

    def test_cancel_pending_does_not_interrupt_claimed_operation_or_release_slot(self):
        query, entered, release, references, _ = self.delayed_failure()
        received = []
        self.reader.start(query, received.append, received.append)
        self.assertTrue(entered.wait(1))
        self.assertFalse(self.reader.cancel_pending())
        self.assertTrue(self.reader.running)
        self.assertIsNotNone(references[0]())
        release.set()
        self.wait(lambda: not self.reader.running)
        self.assertEqual(received, [])
        self.assertIsNone(references[0]())

    def test_destroyed_owner_receives_no_result_and_failed_payload_is_released(self):
        query, entered, release, references, _ = self.delayed_failure()
        received = []
        self.reader.start(query, received.append, received.append)
        self.assertTrue(entered.wait(1))
        self.owner.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.owner = None
        release.set()
        self.assertTrue(QThreadPool.globalInstance().waitForDone(5000))
        self.app.processEvents()
        self.assertEqual(received, [])
        self.assertIsNone(references[0]())


if __name__ == "__main__":
    unittest.main()
