"""DEC-084 job only: no process coordinator, live views, DB or real hardware."""
import gc
import os
import subprocess
import sys
import tempfile
import time
import unittest
import weakref
from dataclasses import FrozenInstanceError, replace
from pathlib import Path
from threading import Event, get_ident
from unittest.mock import patch

from views import history_pdf_job as pdf
from views import history_pdf_staging as staging


DOCUMENT = b'%PDF-synthetic\ncontents\n%%EOF\n'


class PDFExportJobTests(unittest.TestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory(prefix='hydrobox-pdf-job-')
        self.addCleanup(self.directory.cleanup)
        self.path = Path(self.directory.name) / 'chosen.pdf'
        self.path.write_bytes(b'previous file')

    def request(self, **changes):
        return pdf.PDFExportRequest(**dict(dict(rows=(), filter_name='Todo', values=(),
                                               labels=(), year=2026, destination=str(self.path)), **changes))

    def job(self, *, request=None, render=None, cls=None, **kwargs):
        job = (cls or pdf.PDFExportJob)(request or self.request(), render or (lambda *_: DOCUMENT), **kwargs)
        def release():
            job.cancel()
            if job._thread.ident is not None:
                job._thread.join(3)
            self.assertFalse(job._thread.is_alive(), 'Test left a PDF thread alive')
        self.addCleanup(release)
        return job

    def until(self, predicate, timeout=4):
        deadline = time.monotonic() + timeout
        while time.monotonic() < deadline:
            value = predicate()
            if value:
                return value
            Event().wait(.002)
        self.fail('PDF worker did not reach expected state')

    def ready(self, job):
        self.until(lambda: job.state.phase == 'ready')

    def result(self, job):
        return self.until(job.collect)

    def assert_no_stage(self):
        self.assertEqual(list(self.path.parent.glob('.hydrobox-export-*.pdf')), [])

    def test_request_is_frozen_shallow_and_lexical_without_io_or_row_scan(self):
        class DoNotVisit:
            def __iter__(self):
                raise AssertionError('Rows visited on caller')
        rows = (DoNotVisit(),)
        with patch.object(Path, 'resolve', side_effect=AssertionError), patch.object(Path, 'stat', side_effect=AssertionError):
            request = self.request(rows=rows)
        self.assertIs(request.rows, rows)
        with self.assertRaises(FrozenInstanceError):
            request.year = 2000
        for field, invalid in (('rows', []), ('labels', []), ('values', []),
                               ('year', True), ('year', 0), ('year', 10000),
                               ('filter_name', 'private'), ('destination', 'relative.pdf'),
                               ('destination', str(self.path) + '\x00')):
            with self.subTest(field=field, invalid=invalid), self.assertRaises((TypeError, ValueError)):
                replace(request, **{field: invalid})
        for name in ('Todo', 'Mes anterior', 'Último trimestre', 'Último semestre', 'Último año'):
            self.assertEqual(self.request(filter_name=name).filter_name, name)

    def test_renderer_receives_only_existing_snapshot_on_worker(self):
        seen = []
        caller = get_ident()
        def render(snapshot, cancelled):
            seen.append((snapshot, get_ident(), cancelled))
            return DOCUMENT
        job = self.job(render=render)
        self.assertIsNone(job.collect())
        self.assertTrue(job.start())
        self.ready(job)
        self.assertEqual(seen[0][0], dict(rows=(), filter='Todo', values=(), labels=(), year=2026))
        self.assertNotEqual(seen[0][1], caller)
        self.assertTrue(job.cancel())
        self.assertTrue(self.result(job).cancelled)

    def test_job_rejects_invalid_renderer_request_and_ready_deadline(self):
        with self.assertRaises(TypeError):
            pdf.PDFExportJob({}, lambda *_: DOCUMENT)
        with self.assertRaises(TypeError):
            pdf.PDFExportJob(self.request(), None)
        for timeout in (0, -1, True, float('nan'), float('inf'), 121, '120'):
            with self.subTest(timeout=timeout), self.assertRaises(ValueError):
                pdf.PDFExportJob(self.request(), lambda *_: DOCUMENT, ready_timeout=timeout)

    def test_one_admission_one_replace_only_after_ready(self):
        real_replace = os.replace
        calls = []
        def save(stage, destination):
            calls.append((Path(stage), Path(destination), get_ident()))
            real_replace(stage, destination)
        job = self.job()
        with patch.object(pdf.os, 'replace', side_effect=save):
            self.assertFalse(job.admit())
            job.start()
            self.ready(job)
            self.assertEqual(calls, [])
            self.assertEqual(self.path.read_bytes(), b'previous file')
            self.assertTrue(job.admit())
            self.assertFalse(job.admit())
            result = self.result(job)
        self.assertEqual((result.saved, result.code, result.cleanup_failed), (True, 'PDF_SAVED', False))
        self.assertFalse(result.diagnostic_failed)
        self.assertIs(job.collect(), result)
        self.assertFalse(job.cancel())
        self.assertEqual(len(calls), 1)
        self.assertNotEqual(calls[0][2], get_ident())
        self.assertEqual(calls[0][1], self.path)
        self.assertEqual(calls[0][0].parent, self.path.parent)
        self.assertEqual(self.path.read_bytes(), DOCUMENT)
        self.assert_no_stage()
        with self.assertRaises(RuntimeError):
            job.start()
        with self.assertRaises(FrozenInstanceError):
            result.saved = False

    def test_cancel_before_start_does_not_render_or_write(self):
        job = self.job(render=lambda *_: self.fail('Cancelled render'))
        self.assertTrue(job.cancel())
        self.assertFalse(job.cancel())
        job.start()
        self.assertEqual(self.result(job).code, 'PDF_CANCELLED')
        self.assertEqual(self.path.read_bytes(), b'previous file')
        self.assert_no_stage()

    def test_cancel_during_render_waits_real_completion(self):
        entered, release = Event(), Event()
        def render(snapshot, cancelled):
            entered.set()
            release.wait(3)
            return DOCUMENT
        job = self.job(render=render)
        with patch.object(pdf.os, 'replace') as rename:
            job.start()
            try:
                self.assertTrue(entered.wait(3))
                self.assertTrue(job.cancel())
                self.assertIsNone(job.collect())
            finally:
                release.set()
            self.assertTrue(self.result(job).cancelled)
            rename.assert_not_called()
        self.assert_no_stage()

    def test_cancel_ready_cleans_stage_without_touching_target(self):
        job = self.job()
        with patch.object(pdf.os, 'replace') as rename:
            job.start()
            self.ready(job)
            self.assertEqual(len(list(self.path.parent.glob('.hydrobox-export-*'))), 1)
            self.assertTrue(job.cancel())
            self.assertFalse(job.admit())
            self.assertTrue(self.result(job).cancelled)
            rename.assert_not_called()
        self.assertEqual(self.path.read_bytes(), b'previous file')
        self.assert_no_stage()

    def test_admission_survives_cancel_before_syscall(self):
        entered, release = Event(), Event()
        class Delayed(pdf.PDFExportJob):
            def _await_admission(self):
                code = super()._await_admission()
                entered.set()
                release.wait(3)
                return code
        job = self.job(cls=Delayed)
        job.start()
        try:
            self.ready(job)
            self.assertTrue(job.admit())
            self.assertTrue(entered.wait(3))
            self.assertFalse(job.cancel())
            self.assertFalse(job.state.cancel_requested)
            self.assertIsNone(job.collect())
            self.assertEqual(self.path.read_bytes(), b'previous file')
        finally:
            release.set()
        self.assertTrue(self.result(job).saved)

    def test_ready_timeout_rejects_late_admission(self):
        job = self.job(ready_timeout=.03)
        with patch.object(pdf.os, 'replace') as rename:
            job.start()
            result = self.result(job)
            self.assertEqual(result.code, 'PDF_READY_TIMEOUT')
            self.assertFalse(result.cancelled)
            self.assertFalse(job.admit())
            rename.assert_not_called()
        self.assert_no_stage()

    def test_deadline_is_checked_even_before_waiting_worker_wakes(self):
        job = self.job()
        job.start()
        self.ready(job)
        with job._condition, patch.object(pdf, 'monotonic', return_value=job._deadline + 1):
            self.assertFalse(job.admit())
        job.cancel()
        self.assertTrue(self.result(job).cancelled)

    def test_admitted_blocked_replace_has_no_timeout_and_qt_stays_responsive(self):
        from PyQt5.QtCore import QTimer
        from PyQt5.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        entered, release = Event(), Event()
        real_replace = os.replace
        def save(stage, destination):
            entered.set()
            release.wait(4)
            real_replace(stage, destination)
        job = self.job(ready_timeout=.1)
        ticks = []
        timer = QTimer()
        timer.setInterval(5)
        timer.timeout.connect(lambda: ticks.append(1))
        with patch.object(pdf.os, 'replace', side_effect=save):
            job.start()
            try:
                self.ready(job)
                self.assertTrue(job.admit())
                self.assertTrue(entered.wait(3))
                timer.start()
                deadline = time.monotonic() + .18
                while time.monotonic() < deadline:
                    app.processEvents()
                    self.assertFalse(job.cancel())
                    self.assertFalse(job.admit())
                    self.assertIsNone(job.collect())
                    self.assertEqual(job.state.phase, 'replacing')
                    Event().wait(.002)
                self.assertGreaterEqual(len(ticks), 3)
            finally:
                timer.stop()
                release.set()
            self.assertTrue(self.result(job).saved)

    def test_collect_waits_thread_exit_not_just_finished_result(self):
        entered, release = Event(), Event()
        class Tail(pdf.PDFExportJob):
            def _run(self):
                super()._run()
                entered.set()
                release.wait(3)
        job = self.job(cls=Tail)
        job.cancel()
        job.start()
        try:
            self.assertTrue(entered.wait(3))
            self.assertEqual(job.state.phase, 'finished')
            self.assertIsNone(job.collect())
        finally:
            release.set()
        self.assertEqual(self.result(job).code, 'PDF_CANCELLED')

    def test_start_failure_drops_private_request_and_does_not_join_unstarted_thread(self):
        request = self.request()
        reference = weakref.ref(request)
        job = self.job(request=request)
        del request
        with patch.object(job._thread, 'start', side_effect=OSError('private path')), patch.object(job._thread, 'join') as join:
            self.assertFalse(job.start())
            self.assertIsNone(reference())
            result = self.result(job)
            self.assertEqual((result.code, result.exception_type), ('PDF_START_FAILED', 'OSError'))
            self.assertNotIn('private', repr(result))
            join.assert_not_called()
        with self.assertRaises(RuntimeError):
            job.start()

    def test_late_start_failure_keeps_actually_running_thread(self):
        job = self.job()
        start = job._thread.start
        def late_failure():
            start()
            raise OSError('after thread birth')
        with patch.object(job._thread, 'start', side_effect=late_failure):
            self.assertTrue(job.start())
        self.ready(job)
        self.assertIsNone(job.collect())
        job.cancel()
        self.assertTrue(self.result(job).cancelled)

    def test_request_and_document_released_before_ready_without_gc(self):
        enabled = gc.isenabled()
        gc.disable()
        self.addCleanup(gc.enable if enabled else gc.disable)
        released = Event()
        class Document(bytes):
            def __del__(self):
                released.set()
        request = self.request(rows=(object(),))
        reference = weakref.ref(request)
        job = self.job(request=request, render=lambda *_: Document(DOCUMENT))
        del request
        job.start()
        self.ready(job)
        self.assertIsNone(reference())
        self.assertTrue(released.is_set())
        job.cancel()
        self.result(job)

    def test_render_failures_and_abort_are_bounded_without_raw_exception(self):
        Error = type('Private path! ' + 'x' * 100, (RuntimeError,), {})
        for error in (ValueError('private data'), Error('private'), SystemExit('private')):
            with self.subTest(error=type(error).__name__):
                def fail(*_):
                    raise error
                job = self.job(render=fail)
                job.start()
                result = self.result(job)
                self.assertIn(result.code, ('PDF_PREPARE_FAILED', 'PDF_ABORTED'))
                self.assertLessEqual(len(result.exception_type), 64)
                self.assertNotIn('private data', repr(result))
                self.assertNotIn('!', result.exception_type)
                self.assertIsNone(job._request)
                self.assertIsNone(job._render)
        self.assert_no_stage()

    def test_incomplete_document_and_create_failure_do_not_replace(self):
        for document in (None, b'%PDF-no footer', b'bad\n%%EOF'):
            job = self.job(render=lambda *_: document)
            job.start()
            self.assertEqual(self.result(job).code, 'PDF_PREPARE_FAILED')
        with patch.object(staging.tempfile, 'NamedTemporaryFile', side_effect=OSError('private')):
            job = self.job()
            job.start()
            self.assertEqual(self.result(job).code, 'PDF_PREPARE_FAILED')
        self.assertEqual(self.path.read_bytes(), b'previous file')
        self.assert_no_stage()

    def test_write_short_write_and_close_failure_cleanup_owned_stage(self):
        factory = staging.tempfile.NamedTemporaryFile
        for failure in ('write', 'short', 'close'):
            with self.subTest(failure=failure):
                class Stream:
                    def __init__(self, **kwargs):
                        self.real = factory(**kwargs)
                        self.name = self.real.name
                    def __enter__(self):
                        return self
                    def write(self, data):
                        if failure == 'write':
                            raise OSError('private')
                        if failure == 'short':
                            return 0
                        return self.real.write(data)
                    def __exit__(self, *_):
                        self.real.close()
                        if failure == 'close':
                            raise OSError('private')
                with patch.object(staging.tempfile, 'NamedTemporaryFile', Stream):
                    job = self.job()
                    job.start()
                    self.assertEqual(self.result(job).code, 'PDF_PREPARE_FAILED')
                self.assert_no_stage()
                self.assertEqual(self.path.read_bytes(), b'previous file')

    def test_cancel_while_write_is_blocked_waits_then_cleans_without_admission(self):
        factory = staging.tempfile.NamedTemporaryFile
        entered, release = Event(), Event()
        class Stream:
            def __init__(self, **kwargs):
                self.real = factory(**kwargs)
                self.name = self.real.name
            def __enter__(self):
                return self
            def write(self, data):
                entered.set()
                release.wait(3)
                return self.real.write(data)
            def __exit__(self, *_):
                self.real.close()
        with patch.object(staging.tempfile, 'NamedTemporaryFile', Stream), patch.object(pdf.os, 'replace') as rename:
            job = self.job()
            job.start()
            try:
                self.assertTrue(entered.wait(3))
                self.assertTrue(job.cancel())
                self.assertIsNone(job.collect())
            finally:
                release.set()
            self.assertTrue(self.result(job).cancelled)
            rename.assert_not_called()
        self.assert_no_stage()

    def test_replace_failure_or_unknown_result_never_retries_or_rolls_back(self):
        real_replace = os.replace
        for already_replaced in (False, True):
            with self.subTest(already_replaced=already_replaced):
                self.path.write_bytes(b'previous file')
                def fail(stage, destination):
                    if already_replaced:
                        real_replace(stage, destination)
                    raise OSError('private target path')
                with patch.object(pdf.os, 'replace', side_effect=fail) as rename:
                    job = self.job()
                    job.start()
                    self.ready(job)
                    job.admit()
                    result = self.result(job)
                    self.assertEqual(result.code, 'PDF_SAVE_UNCONFIRMED')
                    self.assertFalse(result.saved or result.cancelled)
                    self.assertEqual(rename.call_count, 1)
                self.assertEqual(self.path.read_bytes(), DOCUMENT if already_replaced else b'previous file')
                self.assert_no_stage()

    def test_cleanup_failure_is_separate_and_never_deletes_destination(self):
        deleted = []
        def fail(path, **kwargs):
            deleted.append(path)
            raise PermissionError('private')
        job = self.job()
        job.start()
        self.ready(job)
        with patch.object(Path, 'unlink', fail):
            job.cancel()
            result = self.result(job)
        self.assertTrue(result.cancelled)
        self.assertTrue(result.cleanup_failed)
        self.assertEqual(result.cleanup_exception_type, 'PermissionError')
        self.assertEqual(len(deleted), 1)
        self.assertNotEqual(deleted[0], self.path)
        self.assertTrue(deleted[0].name.startswith('.hydrobox-export-'))
        self.assertEqual(self.path.read_bytes(), b'previous file')

    def test_partial_write_and_cleanup_failures_are_both_retained(self):
        factory = staging.tempfile.NamedTemporaryFile
        class Broken:
            def __init__(self, **kwargs):
                self.real = factory(**kwargs)
                self.name = self.real.name
            def __enter__(self):
                return self
            def write(self, data):
                raise OSError('private write')
            def __exit__(self, *_):
                self.real.close()
        with patch.object(staging.tempfile, 'NamedTemporaryFile', Broken), patch.object(
                Path, 'unlink', side_effect=PermissionError('private unlink')) as unlink:
            job = self.job()
            job.start()
            result = self.result(job)
            self.assertEqual((result.code, result.exception_type), ('PDF_PREPARE_FAILED', 'OSError'))
            self.assertEqual((result.cleanup_failed, result.cleanup_exception_type), (True, 'PermissionError'))
            self.assertEqual(unlink.call_count, 1)
        self.assertEqual(self.path.read_bytes(), b'previous file')

    def test_worker_abort_after_admission_is_unconfirmed_without_retry(self):
        job = self.job()
        with patch.object(pdf.os, 'replace', side_effect=SystemExit('private')) as rename:
            job.start()
            self.ready(job)
            job.admit()
            result = self.result(job)
            self.assertEqual((result.saved, result.cancelled, result.code), (False, False, 'PDF_ABORTED'))
            self.assertEqual(result.exception_type, 'SystemExit')
            self.assertEqual(rename.call_count, 1)
        self.assert_no_stage()

    def test_cancel_admit_race_has_one_winner(self):
        from threading import Barrier, Thread
        for _ in range(16):
            job = self.job()
            job.start()
            self.ready(job)
            barrier, outcomes = Barrier(3), {}
            def attempt(name, operation):
                barrier.wait(3)
                outcomes[name] = operation()
            cancel = Thread(target=attempt, args=('cancel', job.cancel))
            admit = Thread(target=attempt, args=('admit', job.admit))
            cancel.start()
            admit.start()
            barrier.wait(3)
            cancel.join(3)
            admit.join(3)
            self.assertFalse(cancel.is_alive() or admit.is_alive())
            self.assertNotEqual(outcomes['cancel'], outcomes['admit'])
            result = self.result(job)
            self.assertEqual(result.saved, outcomes['admit'])
            self.assertEqual(result.cancelled, outcomes['cancel'])
        self.assert_no_stage()

    def test_blocked_close_and_unlink_leave_qt_alive_and_job_retained(self):
        from PyQt5.QtCore import QTimer
        from PyQt5.QtWidgets import QApplication
        app = QApplication.instance() or QApplication([])
        factory, unlink = staging.tempfile.NamedTemporaryFile, Path.unlink
        for phase in ('close', 'unlink'):
            with self.subTest(phase=phase):
                entered, release = Event(), Event()
                class Stream:
                    def __init__(self, **kwargs):
                        self.real = factory(**kwargs)
                        self.name = self.real.name
                    def __enter__(self):
                        return self
                    def write(self, data):
                        return self.real.write(data)
                    def __exit__(self, *_):
                        if phase == 'close':
                            entered.set()
                            release.wait(4)
                        self.real.close()
                def blocked_unlink(path, **kwargs):
                    if phase == 'unlink':
                        entered.set()
                        release.wait(4)
                    unlink(path, **kwargs)
                ticks = []
                timer = QTimer()
                timer.setInterval(5)
                timer.timeout.connect(lambda: ticks.append(1))
                with patch.object(staging.tempfile, 'NamedTemporaryFile', Stream), patch.object(Path, 'unlink', blocked_unlink):
                    job = self.job()
                    job.start()
                    try:
                        if phase == 'unlink':
                            self.ready(job)
                            job.cancel()
                        self.assertTrue(entered.wait(3))
                        timer.start()
                        deadline = time.monotonic() + .06
                        while time.monotonic() < deadline:
                            app.processEvents()
                            self.assertIsNone(job.collect())
                            self.assertFalse(job.admit())
                            Event().wait(.002)
                        self.assertGreaterEqual(len(ticks), 3)
                        job.cancel()
                    finally:
                        timer.stop()
                        release.set()
                    self.assertTrue(self.result(job).cancelled)
                self.assert_no_stage()

    def test_successful_replace_does_not_unlink_consumed_stage_or_destination(self):
        job = self.job()
        job.start()
        self.ready(job)
        with patch.object(Path, 'unlink', side_effect=AssertionError('unnecessary unlink')) as unlink:
            job.admit()
            self.assertTrue(self.result(job).saved)
            unlink.assert_not_called()

    def test_blocked_cleanup_retains_job_until_return(self):
        entered, release = Event(), Event()
        unlink = Path.unlink
        def blocked(path, **kwargs):
            entered.set()
            release.wait(3)
            unlink(path, **kwargs)
        job = self.job()
        job.start()
        self.ready(job)
        with patch.object(Path, 'unlink', blocked):
            try:
                job.cancel()
                self.assertTrue(entered.wait(3))
                self.assertIsNone(job.collect())
                self.assertFalse(job.admit())
            finally:
                release.set()
            self.assertTrue(self.result(job).cancelled)
        self.assert_no_stage()

    def test_import_does_not_load_qt_models_or_db(self):
        code = ('import sys; import views.history_pdf_job; '
                'assert not any(n.startswith(("PyQt5", "models.", "mysql", "mariadb")) '
                'for n in sys.modules)')
        completed = subprocess.run([sys.executable, '-c', code], capture_output=True, timeout=10)
        self.assertEqual(completed.returncode, 0, completed.stderr.decode(errors='replace'))

    def test_renderer_compatible_real_child_document_saved_once(self):
        from views.history_pdf_export import compute_history_pdf
        job = self.job(request=self.request(values=(1, 2, 3, 4, 5, 6)), render=compute_history_pdf)
        job.start()
        self.until(lambda: job.state.phase in ('ready', 'finished'), timeout=40)
        self.assertEqual(job.state.phase, 'ready', job.collect())
        job.admit()
        self.assertTrue(self.result(job).saved)
        document = self.path.read_bytes()
        self.assertTrue(document.startswith(b'%PDF-'))
        self.assertTrue(document.rstrip().endswith(b'%%EOF'))
        self.assert_no_stage()

    def test_result_log_uses_worker_thread_and_bounded_metadata_only(self):
        calls = []
        def log(*args, **kwargs):
            calls.append((get_ident(), kwargs))
        job = self.job()
        with patch.object(pdf, 'log_event', side_effect=log):
            job.start()
            self.ready(job)
            job.admit()
            self.assertTrue(self.result(job).saved)
        self.assertEqual(len(calls), 1)
        self.assertNotEqual(calls[0][0], get_ident())
        self.assertEqual(calls[0][1]['outcome'], 'saved')
        self.assertNotIn(str(self.path), repr(calls))

    def test_log_error_or_abort_cannot_erase_saved_result_or_strand_collection(self):
        for failure in (OSError('private log'), SystemExit('private log')):
            with self.subTest(failure=type(failure).__name__), patch.object(pdf, 'log_event', side_effect=failure) as log:
                job = self.job()
                job.start()
                self.ready(job)
                job.admit()
                result = self.result(job)
                self.assertTrue(result.saved)
                self.assertEqual(result.code, 'PDF_SAVED')
                self.assertTrue(result.diagnostic_failed)
                self.assertEqual(log.call_count, 1)
                self.assertEqual(self.path.read_bytes(), DOCUMENT)
