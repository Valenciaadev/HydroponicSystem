"""Worker writes/cleanup, Qt-only commit, and safe queued stage ownership."""
import tempfile
import unittest
from pathlib import Path
from threading import Event, Thread, get_ident
from unittest.mock import Mock, patch

from PyQt5.QtCore import QCoreApplication, QEvent, QThreadPool, QTimer, Qt

from tests import test_history_read_responsiveness as fixtures
from views import history_pdf_export as pdf
from views import history_pdf_staging as staging


DOCUMENT = b'%PDF-synthetic\n' + b'0' * (2 * 1024 * 1024) + b'\n%%EOF\n'
PRIVATE = 'private@example.invalid /private/report.pdf password=synthetic'


class PDFStageReceiptTests(unittest.TestCase):
    def test_cancelled_receipt_cannot_publish_or_claim(self):
        cancel = Event()
        receipt = staging.PDFStageReceipt(cancel)
        cancel.set()
        self.assertFalse(receipt.publish(Path('unused')))
        self.assertIsNone(receipt.claim())

    def test_claim_is_single_use_and_ack_retires_without_path_access(self):
        receipt = staging.PDFStageReceipt(Event())
        path = Path('unused')
        self.assertTrue(receipt.publish(path))
        self.assertEqual(receipt.claim(), path)
        self.assertIsNone(receipt.claim())
        receipt.acknowledge()
        receipt.wait_for_acknowledgement()
        receipt.retire()
        self.assertIsNone(receipt.claim())

    def test_cancel_before_claim_retires_and_prevents_late_delivery(self):
        cancel = Event()
        receipt = staging.PDFStageReceipt(cancel)
        receipt.publish(Path('unused'))
        cancel.set()
        receipt.wait_for_acknowledgement()
        self.assertIsNone(receipt.claim())

    def test_ready_timeout_retires_but_never_authorizes_replace(self):
        receipt = staging.PDFStageReceipt(Event())
        receipt.publish(Path('unused'))
        with patch.object(staging, 'monotonic', side_effect=[0, 121]), self.assertRaises(TimeoutError):
            receipt.wait_for_acknowledgement()
        self.assertIsNone(receipt.claim())

    def test_cancel_after_claim_cannot_retire_under_qt_rename(self):
        cancel = Event()
        receipt = staging.PDFStageReceipt(cancel)
        receipt.publish(Path('unused'))
        receipt.claim()
        cancel.set()
        completed = Event()
        thread = Thread(target=lambda: (receipt.wait_for_acknowledgement(), completed.set()))
        thread.start()
        try:
            self.assertFalse(completed.wait(.15))
            receipt.acknowledge()
            self.assertTrue(completed.wait(2))
        finally:
            receipt.acknowledge()
            thread.join(2)

    def test_worker_cleans_file_when_delivery_itself_fails(self):
        receipt = staging.PDFStageReceipt(Event())
        with tempfile.TemporaryDirectory(prefix='hydrobox-stage-') as directory:
            with self.assertRaises(RuntimeError):
                staging.stage_history_pdf(DOCUMENT, Path(directory), receipt,
                                          Mock(side_effect=RuntimeError(PRIVATE)))
            self.assertEqual(list(Path(directory).iterdir()), [])
        self.assertIsNone(receipt.claim())

    def test_worker_rejects_short_writes_and_cleans_partial_file(self):
        receipt = staging.PDFStageReceipt(Event())
        with tempfile.TemporaryDirectory(prefix='hydrobox-stage-') as directory:
            native = staging.tempfile.NamedTemporaryFile
            def open_file(**kwargs):
                stream = native(**kwargs)
                stream.write = Mock(return_value=1)
                return stream
            offer = Mock()
            with patch.object(staging.tempfile, 'NamedTemporaryFile', side_effect=open_file), self.assertRaises(OSError):
                staging.stage_history_pdf(DOCUMENT, Path(directory), receipt, offer)
            self.assertEqual(list(Path(directory).iterdir()), [])
            offer.assert_not_called()

    def test_incomplete_document_never_opens_stage(self):
        for document in (b'partial', b'%PDF-incomplete', 'not bytes'):
            with self.subTest(document=document), patch.object(staging.tempfile, 'NamedTemporaryFile') as start, self.assertRaises(ValueError):
                staging.stage_history_pdf(document, Path('unused'), staging.PDFStageReceipt(Event()), Mock())
            start.assert_not_called()

    def test_delivery_timeout_cleans_ready_file_before_any_late_claim(self):
        receipt = staging.PDFStageReceipt(Event())
        with tempfile.TemporaryDirectory(prefix='hydrobox-stage-') as directory:
            with patch.object(staging, 'monotonic', side_effect=[0, 121]), self.assertRaises(TimeoutError):
                staging.stage_history_pdf(DOCUMENT, Path(directory), receipt, Mock())
            self.assertEqual(list(Path(directory).iterdir()), [])
        self.assertIsNone(receipt.claim())

    def test_cleanup_warning_is_typed_without_private_path_or_exception_text(self):
        receipt = staging.PDFStageReceipt(Event())
        unlink = Path.unlink
        def fail(path, **kwargs):
            unlink(path, **kwargs)
            raise OSError(PRIVATE)  # Inject only after deleting our own QA stage.
        with tempfile.TemporaryDirectory(prefix='hydrobox-stage-') as directory:
            def offer(stage):
                stage.acknowledge()
            with patch.object(Path, 'unlink', new=fail), patch.object(staging, 'log_event') as log:
                staging.stage_history_pdf(DOCUMENT, Path(directory), receipt, offer)
            self.assertNotIn(PRIVATE, str(log.call_args_list))
            self.assertEqual(log.call_args.kwargs['exception_type'], 'OSError')
            self.assertEqual(list(Path(directory).iterdir()), [])


class HistoryPDFStageLifecycleTests(unittest.TestCase):
    setUpClass = fixtures.HistoryReadResponsivenessTests.__dict__['setUpClass']
    setUp = fixtures.HistoryReadResponsivenessTests.setUp
    tearDown = fixtures.HistoryReadResponsivenessTests.tearDown
    wait = fixtures.HistoryReadResponsivenessTests.wait
    view = fixtures.HistoryReadResponsivenessTests.view

    def export(self, view, target):
        view._choose_pdf_destination = Mock(return_value=str(target))
        view._show_pdf_error = Mock()
        self.stack.enter_context(patch.object(pdf, 'compute_history_pdf', return_value=DOCUMENT))
        view.generate_pdf()

    def block_write(self, *, fail=False):
        entered, release = Event(), Event()
        self.releases.append(release)
        native = staging.tempfile.NamedTemporaryFile
        threads, sizes = [], []
        def open_file(**kwargs):
            stream = native(**kwargs)
            write = stream.write
            def slow(data):
                threads.append(get_ident())
                sizes.append(len(data))
                entered.set()
                release.wait(4)
                if fail:
                    raise OSError(PRIVATE)
                return write(data)
            stream.write = slow
            return stream
        self.stack.enter_context(patch.object(staging.tempfile, 'NamedTemporaryFile', side_effect=open_file))
        return entered, release, threads, sizes

    def stage_callback(self, view, action):
        original = view._commit_pdf_stage
        view._pdf_stage_signals.ready.disconnect(original)
        def ready(receipt):
            action(receipt)
            original(receipt)
        view._pdf_stage_signals.ready.connect(ready, Qt.QueuedConnection)

    def test_delayed_write_keeps_qt_alive_and_only_replace_runs_on_qt(self):
        view = self.view()
        entered, release, threads, sizes = self.block_write()
        replaced = []
        native = pdf.os.replace
        def replace(stage, target):
            replaced.append(get_ident())
            return native(stage, target)
        with tempfile.TemporaryDirectory(prefix='hydrobox-stage-') as directory:
            target = Path(directory) / 'report.pdf'
            target.write_bytes(b'old')
            with patch.object(pdf.os, 'replace', side_effect=replace):
                self.export(view, target)
                self.assertTrue(entered.wait(1))
                ticks = []
                QTimer.singleShot(0, lambda: ticks.append(not release.is_set()))
                self.wait(lambda: bool(ticks))
                self.assertEqual(ticks, [True])
                self.assertEqual(target.read_bytes(), b'old')
                self.assertTrue(view._pdf_reader.running)
                self.assertFalse(view.pdf_button.isEnabled())
                view.generate_pdf()
                view._choose_pdf_destination.assert_called_once_with()
                release.set()
                self.wait(lambda: not view._pdf_reader.running)
            self.assertEqual(target.read_bytes(), DOCUMENT)
            self.assertEqual(list(Path(directory).iterdir()), [target])
        self.assertEqual(replaced, [get_ident()])
        self.assertTrue(all(thread != get_ident() for thread in threads))
        self.assertGreater(len(sizes), 1)
        self.assertLessEqual(max(sizes), staging.PDF_WRITE_CHUNK_BYTES)

    def test_hide_during_write_preserves_old_target_and_keeps_busy_slot(self):
        view = self.view()
        entered, release, _, _ = self.block_write()
        with tempfile.TemporaryDirectory(prefix='hydrobox-stage-') as directory:
            target = Path(directory) / 'report.pdf'
            target.write_bytes(b'old')
            self.export(view, target)
            self.assertTrue(entered.wait(1))
            view.hide()
            self.assertTrue(view._pdf_reader.running)
            self.assertTrue(view._pdf_cancelled.is_set())
            release.set()
            self.wait(lambda: not view._pdf_reader.running)
            self.assertEqual(target.read_bytes(), b'old')
            self.assertEqual(list(Path(directory).iterdir()), [target])
        view._show_pdf_error.assert_not_called()

    def test_failure_during_write_cleans_partial_stage_without_private_diagnostic(self):
        view = self.view()
        entered, release, _, _ = self.block_write(fail=True)
        with tempfile.TemporaryDirectory(prefix='hydrobox-stage-') as directory:
            target = Path(directory) / 'report.pdf'
            target.write_bytes(b'old')
            with patch.object(pdf, 'log_event') as log:
                self.export(view, target)
                self.assertTrue(entered.wait(1))
                release.set()
                self.wait(lambda: not view._pdf_reader.running)
            self.assertNotIn(PRIVATE, str(log.call_args_list))
            self.assertEqual(list(Path(directory).iterdir()), [target])
            self.assertEqual(target.read_bytes(), b'old')
        view._show_pdf_error.assert_called_once_with()

    def test_ready_delivery_rechecks_session_filter_refresh_hide_close_and_provider(self):
        for change in ('session', 'filter', 'refresh', 'hide', 'close', 'provider'):
            with self.subTest(change=change), tempfile.TemporaryDirectory(prefix='hydrobox-stage-') as directory:
                self.parent.current_id = 7
                view = self.view()
                target = Path(directory) / 'report.pdf'
                target.write_bytes(b'old')
                def action(receipt):
                    if change == 'session':
                        self.parent.current_id = 8
                    elif change == 'provider':
                        self.parent.get_authenticated_user_id = Mock(side_effect=RuntimeError(PRIVATE))
                    elif change == 'filter':
                        view.filter_combo.setCurrentText('Último año')
                    elif change == 'refresh':
                        view.populate_table(force=True)
                    else:
                        getattr(view, change)()
                self.stage_callback(view, action)
                self.export(view, target)
                self.wait(lambda: not view._pdf_reader.running and not view._reader.running)
                self.assertEqual(target.read_bytes(), b'old')
                self.assertEqual(list(Path(directory).iterdir()), [target])
                view._show_pdf_error.assert_not_called()
                self.parent.get_authenticated_user_id = lambda: self.parent.current_id
                view.close()

    def test_destroyed_view_cancels_worker_and_cleans_its_open_stage(self):
        view = self.view()
        entered, release, _, _ = self.block_write()
        with tempfile.TemporaryDirectory(prefix='hydrobox-stage-') as directory:
            target = Path(directory) / 'report.pdf'
            target.write_bytes(b'old')
            self.export(view, target)
            self.assertTrue(entered.wait(1))
            receipt = view._pdf_receipt
            self.views.remove(view)
            view.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.assertTrue(receipt.cancelled.is_set())
            release.set()
            self.assertTrue(QThreadPool.globalInstance().waitForDone(3000))
            self.assertEqual(list(Path(directory).iterdir()), [target])
            self.assertEqual(target.read_bytes(), b'old')

    def test_rename_failure_nested_close_still_acknowledges_and_cleans_stage(self):
        view = self.view()
        with tempfile.TemporaryDirectory(prefix='hydrobox-stage-') as directory:
            target = Path(directory) / 'report.pdf'
            target.write_bytes(b'old')
            self.export(view, target)
            view._show_pdf_error = Mock(side_effect=view.close)
            with patch.object(pdf.os, 'replace', side_effect=PermissionError(PRIVATE)):
                self.wait(lambda: not view._pdf_reader.running)
            self.assertEqual(target.read_bytes(), b'old')
            self.assertEqual(list(Path(directory).iterdir()), [target])
        view._show_pdf_error.assert_called_once_with()

    def test_destruction_after_ready_signal_cannot_commit_or_orphan_ready_file(self):
        view = self.view()
        destroyed = []
        def destroy(receipt):
            self.views.remove(view)
            view.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            destroyed.append(receipt.cancelled.is_set())
        self.stage_callback(view, destroy)
        with tempfile.TemporaryDirectory(prefix='hydrobox-stage-') as directory:
            target = Path(directory) / 'report.pdf'
            target.write_bytes(b'old')
            with patch.object(pdf.os, 'replace') as replace:
                self.export(view, target)
                self.wait(lambda: bool(destroyed))
                self.assertTrue(QThreadPool.globalInstance().waitForDone(3000))
                replace.assert_not_called()
            self.assertEqual(destroyed, [True])
            self.assertEqual(target.read_bytes(), b'old')
            self.assertEqual(list(Path(directory).iterdir()), [target])

    def test_stage_creation_failure_preserves_target_and_restores_retry(self):
        view = self.view()
        with tempfile.TemporaryDirectory(prefix='hydrobox-stage-') as directory:
            target = Path(directory) / 'report.pdf'
            target.write_bytes(b'old')
            with patch.object(staging.tempfile, 'NamedTemporaryFile', side_effect=PermissionError(PRIVATE)):
                self.export(view, target)
                self.wait(lambda: not view._pdf_reader.running)
            self.assertEqual(target.read_bytes(), b'old')
            self.assertEqual(list(Path(directory).iterdir()), [target])
        self.assertTrue(view.pdf_button.isEnabled())
        view._show_pdf_error.assert_called_once_with()
