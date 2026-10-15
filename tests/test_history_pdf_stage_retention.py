"""Completed PDF bytes must not live through the ready-file handshake."""
import gc
import tempfile
import unittest
from pathlib import Path
from threading import Event, Thread
from unittest.mock import patch

from views import history_pdf_staging as staging


class PDFStageRetentionTests(unittest.TestCase):
    def setUp(self):
        enabled = gc.isenabled()
        gc.disable()
        self.addCleanup(gc.enable if enabled else gc.disable)

    def renderer(self, released):
        class Document(bytes):
            def __del__(self):
                released.set()

        def render(snapshot, cancelled):
            return Document(b'%PDF-synthetic\n' + b'x' * (2 * 1024 * 1024) + b'\n%%EOF\n')
        return render

    def test_rendered_payload_released_before_offer_and_acknowledgement(self):
        released = Event()
        receipt = staging.PDFStageReceipt(Event())
        with tempfile.TemporaryDirectory(prefix='hydrobox-stage-retention-') as directory:
            path = Path(directory)
            observed = []
            def offer(current):
                self.assertTrue(released.is_set(), 'PDF still retained after its file was closed')
                files = list(path.iterdir())
                self.assertEqual(len(files), 1)
                self.assertTrue(files[0].read_bytes().endswith(b'\n%%EOF\n'))
                observed.append(current)
                current.acknowledge()
            wait = receipt.wait_for_acknowledgement
            def acknowledge():
                self.assertTrue(released.is_set())
                wait()
            with patch.object(receipt, 'wait_for_acknowledgement', side_effect=acknowledge):
                staging.prepare_history_pdf({}, path, receipt, offer, self.renderer(released))
            self.assertEqual(observed, [receipt])
            self.assertEqual(list(path.iterdir()), [])
            self.assertIsNone(receipt.claim())

    def test_payload_released_while_worker_keeps_ownership_until_ack_or_cancel(self):
        for cancelled in (False, True):
            with self.subTest(cancelled=cancelled), tempfile.TemporaryDirectory(prefix='hydrobox-stage-retention-') as directory:
                released, offered, done = Event(), Event(), Event()
                receipt = staging.PDFStageReceipt(Event())
                errors = []
                def run():
                    try:
                        staging.prepare_history_pdf({}, Path(directory), receipt,
                                                    lambda current: offered.set(), self.renderer(released))
                    except BaseException as error:
                        errors.append(error)
                    finally:
                        done.set()
                thread = Thread(target=run)
                thread.start()
                try:
                    self.assertTrue(offered.wait(3))
                    self.assertTrue(released.is_set(), 'Waiting worker still owns full PDF bytes')
                    self.assertFalse(done.is_set())
                    self.assertEqual(len(list(Path(directory).iterdir())), 1)
                    if cancelled:
                        receipt.cancelled.set()
                    else:
                        receipt.acknowledge()
                    self.assertTrue(done.wait(3))
                finally:
                    receipt.acknowledge()
                    thread.join(3)
                self.assertFalse(thread.is_alive())
                self.assertEqual(errors, [])
                self.assertEqual(list(Path(directory).iterdir()), [])

    def test_ready_timeout_and_offer_failure_do_not_retain_payload_in_error_frames(self):
        for failure in ('timeout', 'offer'):
            with self.subTest(failure=failure), tempfile.TemporaryDirectory(prefix='hydrobox-stage-retention-') as directory:
                released = Event()
                receipt = staging.PDFStageReceipt(Event())
                def offer(current):
                    if failure == 'offer':
                        raise RuntimeError('synthetic delivery failure')
                error_type = TimeoutError if failure == 'timeout' else RuntimeError
                with patch.object(staging, 'monotonic', side_effect=[0, 121]):
                    try:
                        staging.prepare_history_pdf({}, Path(directory), receipt, offer, self.renderer(released))
                    except error_type as error:
                        # Keep the exception and its actual traceback alive here.
                        self.assertIsNotNone(error.__traceback__)
                        self.assertTrue(released.is_set())
                    else:
                        self.fail('Expected delivery failure')
                self.assertEqual(list(Path(directory).iterdir()), [])
                self.assertIsNone(receipt.claim())

    def test_cancel_during_close_discards_ready_file_without_offering_it(self):
        receipt = staging.PDFStageReceipt(Event())
        released, offered = Event(), []
        native = staging.tempfile.NamedTemporaryFile
        class CancelOnClose:
            def __init__(self, **kwargs):
                self.stream = native(**kwargs)
            def __enter__(self):
                return self.stream
            def __exit__(self, *args):
                result = self.stream.__exit__(*args)
                receipt.cancelled.set()
                return result
        with tempfile.TemporaryDirectory(prefix='hydrobox-stage-retention-') as directory:
            with patch.object(staging.tempfile, 'NamedTemporaryFile', CancelOnClose):
                staging.prepare_history_pdf({}, Path(directory), receipt,
                                            offered.append, self.renderer(released))
            self.assertEqual(offered, [])
            self.assertTrue(released.is_set())
            self.assertEqual(list(Path(directory).iterdir()), [])
            self.assertIsNone(receipt.claim())

    def test_close_failure_cleans_file_and_retires_without_publishing(self):
        receipt = staging.PDFStageReceipt(Event())
        offered = []
        native = staging.tempfile.NamedTemporaryFile
        class FailOnClose:
            def __init__(self, **kwargs):
                self.stream = native(**kwargs)
            def __enter__(self):
                return self.stream
            def __exit__(self, *args):
                self.stream.__exit__(*args)
                raise OSError('synthetic close failure')
        with tempfile.TemporaryDirectory(prefix='hydrobox-stage-retention-') as directory:
            with patch.object(staging.tempfile, 'NamedTemporaryFile', FailOnClose), self.assertRaises(OSError):
                staging.prepare_history_pdf({}, Path(directory), receipt,
                                            offered.append, self.renderer(Event()))
            self.assertEqual(offered, [])
            self.assertEqual(list(Path(directory).iterdir()), [])
            self.assertIsNone(receipt.claim())

    def test_compatibility_entrypoint_preserves_bytes_and_caller_owned_reference(self):
        released = Event()
        receipt = staging.PDFStageReceipt(Event())
        document = self.renderer(released)({}, receipt.cancelled)
        with tempfile.TemporaryDirectory(prefix='hydrobox-stage-retention-') as directory:
            def offer(current):
                self.assertFalse(released.is_set())  # The caller deliberately owns it.
                files = list(Path(directory).iterdir())
                self.assertEqual(len(files), 1)
                self.assertEqual(files[0].read_bytes(), document)
                current.acknowledge()
            staging.stage_history_pdf(document, Path(directory), receipt, offer)
            self.assertFalse(released.is_set())
            self.assertEqual(list(Path(directory).iterdir()), [])
        del document
        self.assertTrue(released.is_set())


if __name__ == '__main__':
    unittest.main()
