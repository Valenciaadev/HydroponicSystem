"""Read-only renderer isolation, stale export rejection and atomic commit."""
import json
import os
import subprocess
import tempfile
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from threading import Event, get_ident
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QTimer
from PyQt5.QtWidgets import QApplication
from tests import test_history_read_responsiveness as history_fixtures
from views import history_pdf_export as pdf


DOCUMENT = b"%PDF-synthetic\n%%EOF\n"
PRIVATE = "SQL private@example.invalid; password=synthetic; /private/report.pdf"
ROW = history_fixtures.ROW


class HistoryPDFResponsivenessTests(unittest.TestCase):
    setUpClass = classmethod(lambda cls: setattr(cls, "app", QApplication.instance() or QApplication([])))
    setUp = history_fixtures.HistoryReadResponsivenessTests.setUp
    tearDown = history_fixtures.HistoryReadResponsivenessTests.tearDown
    wait = history_fixtures.HistoryReadResponsivenessTests.wait
    view = history_fixtures.HistoryReadResponsivenessTests.view

    def export(self, view, target, operation):
        view._choose_pdf_destination = Mock(return_value=str(target))
        self.stack.enter_context(patch.object(pdf, "compute_history_pdf", side_effect=operation))
        view._show_pdf_error = Mock()
        view.generate_pdf()

    def delayed(self, *, fail=False):
        entered, release = Event(), Event()
        self.releases.append(release)
        threads, snapshots, cancellations = [], [], []
        def operation(snapshot, cancelled):
            snapshots.append(snapshot)
            threads.append(get_ident())
            cancellations.append(cancelled)
            entered.set()
            release.wait(4)
            if fail:
                raise RuntimeError(PRIVATE)
            return DOCUMENT
        return operation, entered, release, threads, snapshots, cancellations

    def test_delayed_export_keeps_qt_responsive_and_commits_only_after_complete(self):
        view = self.view()
        operation, entered, release, threads, snapshots, _ = self.delayed()
        with tempfile.TemporaryDirectory(prefix="hydrobox-pdf-test-") as directory:
            target = Path(directory) / "report.pdf"
            target.write_bytes(b"old")
            self.export(view, target, operation)
            self.assertTrue(entered.wait(1))
            self.assertEqual(target.read_bytes(), b"old")
            self.assertEqual(view.pdf_button.text(), "Exportando…")
            self.assertFalse(view.pdf_button.isEnabled())
            ticks = []
            QTimer.singleShot(0, lambda: ticks.append(not release.is_set()))
            self.wait(lambda: bool(ticks))
            self.assertEqual(ticks, [True])
            view.generate_pdf()
            view._choose_pdf_destination.assert_called_once_with()
            release.set()
            self.wait(lambda: not view._pdf_reader.running)
            self.assertEqual(target.read_bytes(), DOCUMENT)
            self.assertEqual(list(Path(directory).iterdir()), [target])
        self.assertNotEqual(threads, [get_ident()])
        self.assertEqual(snapshots[0]["rows"], (ROW,))
        self.assertNotIn("figures", snapshots[0])
        self.assertTrue(view.pdf_button.isEnabled())

    def test_error_preserves_target_and_excludes_private_message(self):
        view = self.view()
        log = self.stack.enter_context(patch.object(pdf, "log_event"))
        with tempfile.TemporaryDirectory(prefix="hydrobox-pdf-test-") as directory:
            target = Path(directory) / "report.pdf"
            target.write_bytes(b"old")
            self.export(view, target, Mock(side_effect=RuntimeError(PRIVATE)))
            self.wait(lambda: not view._pdf_reader.running)
            self.assertEqual(target.read_bytes(), b"old")
            self.assertEqual(list(Path(directory).iterdir()), [target])
        view._show_pdf_error.assert_called_once_with()
        self.assertNotIn(PRIVATE, str(log.call_args_list))
        self.assertTrue(view.pdf_button.isEnabled())

    def test_cancelled_export_finished_cannot_enable_incomplete_new_snapshot(self):
        view = self.view()
        operation, entered, release, _, _, _ = self.delayed()
        with tempfile.TemporaryDirectory(prefix="hydrobox-pdf-test-") as directory:
            target = Path(directory) / "report.pdf"
            self.export(view, target, operation)
            self.assertTrue(entered.wait(1))
            self.weeks.return_value = [(None,) * 6] * 4
            view.populate_table(force=True)
            self.wait(lambda: not view._reader.running)
            self.assertEqual(view._load_status, 'ready')
            self.assertFalse(view._can_export_history_snapshot())
            release.set()
            self.wait(lambda: not view._pdf_reader.running)
            self.assertFalse(view.pdf_button.isEnabled())
            self.assertFalse(target.exists())
            view._show_pdf_error.assert_not_called()

    def test_filter_refresh_hide_close_and_session_changes_never_commit_stale_export(self):
        for change in ("filter", "refresh", "hide", "close", "session", "provider"):
            with self.subTest(change=change), tempfile.TemporaryDirectory(prefix="hydrobox-pdf-test-") as directory:
                self.parent.current_id = 7
                view = self.view()
                operation, entered, release, _, _, cancelled = self.delayed()
                target = Path(directory) / "report.pdf"
                target.write_bytes(b"old")
                with patch.object(pdf, "compute_history_pdf", side_effect=operation):
                    view._choose_pdf_destination = Mock(return_value=str(target))
                    view._show_pdf_error = Mock()
                    view.generate_pdf()
                    self.assertTrue(entered.wait(1))
                    if change == "filter":
                        view.filter_combo.setCurrentText("Último año")
                    elif change == "refresh":
                        view.populate_table(force=True)
                    elif change == "session":
                        self.parent.current_id = 8
                    elif change == "provider":
                        self.parent.get_authenticated_user_id = Mock(side_effect=RuntimeError(PRIVATE))
                    else:
                        getattr(view, change)()
                    if change not in ("session", "provider"):
                        self.assertTrue(cancelled[0].is_set())
                    self.assertTrue(view._pdf_reader.running)
                    release.set()
                    self.wait(lambda: not view._pdf_reader.running and not view._reader.running)
                self.assertEqual(target.read_bytes(), b"old")
                self.assertEqual(list(Path(directory).iterdir()), [target])
                view._show_pdf_error.assert_not_called()
                self.parent.get_authenticated_user_id = lambda: self.parent.current_id
                view.close()

    def test_cancel_or_identity_change_in_chooser_does_not_start_worker(self):
        view = self.view()
        with patch.object(pdf, "compute_history_pdf") as render:
            view._choose_pdf_destination = Mock(return_value="")
            view.generate_pdf()
            render.assert_not_called()
            def choose():
                self.parent.current_id = 8
                return "unused.pdf"
            view._choose_pdf_destination = choose
            view.generate_pdf()
            render.assert_not_called()
        self.assertEqual(view.all_data, [])

    def test_nested_chooser_cannot_reenter_export(self):
        view = self.view()
        def choose():
            view.generate_pdf()
            return ""
        view._choose_pdf_destination = Mock(side_effect=choose)
        view.generate_pdf()
        view._choose_pdf_destination.assert_called_once_with()

    def test_chooser_failure_after_close_does_not_open_a_stale_error_dialog(self):
        view = self.view()
        def choose():
            view.close()
            raise RuntimeError(PRIVATE)
        view._choose_pdf_destination = choose
        view._show_pdf_error = Mock()
        view.generate_pdf()
        view._show_pdf_error.assert_not_called()

    def test_replace_failure_preserves_target_and_cleans_stage(self):
        view = self.view()
        with tempfile.TemporaryDirectory(prefix="hydrobox-pdf-test-") as directory:
            target = Path(directory) / "report.pdf"
            target.write_bytes(b"old")
            with patch.object(pdf.os, "replace", side_effect=PermissionError(PRIVATE)):
                self.export(view, target, Mock(return_value=DOCUMENT))
                self.wait(lambda: not view._pdf_reader.running)
            self.assertEqual(target.read_bytes(), b"old")
            self.assertEqual(list(Path(directory).iterdir()), [target])
        view._show_pdf_error.assert_called_once_with()

    def test_newer_export_survives_old_finished_signal_from_nested_dialog(self):
        view = self.view()
        request = object()
        view._pdf_reader.running = True
        view._pdf_export_request = request
        try:
            view._pdf_export_finished()
            self.assertIs(view._pdf_export_request, request)
        finally:
            view._pdf_reader.running = False
            view._pdf_export_request = None


class HistoryPDFProcessTests(unittest.TestCase):
    def snapshot(self):
        return {"filter": "Todo", "values": (6.2, 350, 20, 10, 22, 65),
                "labels": (), "rows": [(Decimal("6.200"), None, 20, 0, 22, 65, datetime(2026,10,12,12))],
                "year": 2026}

    def test_child_receives_only_json_cells_and_allowlisted_environment(self):
        process = Mock(returncode=0)
        process.communicate.return_value = (DOCUMENT, b"private-diagnostic")
        process.poll.return_value = 0
        inputs = []
        def spawn(*args, **kwargs):
            self.assertEqual(kwargs['stdin'].tell(), 0)
            inputs.append(kwargs['stdin'].read())
            return process
        with patch.dict(os.environ, {"HYDROBOX_DB_PASSWORD": "synthetic-private", "API_TOKEN": "synthetic-private"}), \
                patch.object(pdf.subprocess, "Popen", side_effect=spawn) as start:
            self.assertEqual(pdf.compute_history_pdf(self.snapshot(), Event()), DOCUMENT)
        command, = start.call_args.args
        self.assertNotIn("shell", start.call_args.kwargs)
        self.assertNotIn("HYDROBOX_DB_PASSWORD", start.call_args.kwargs["env"])
        self.assertNotIn("API_TOKEN", start.call_args.kwargs["env"])
        self.assertEqual(command[-1], "views.history_pdf_renderer")
        self.assertTrue(start.call_args.kwargs['stdin'].closed)
        self.assertNotIn('input', process.communicate.call_args_list[0].kwargs)
        payload = json.loads(inputs[0])
        self.assertEqual(payload["rows"][0][0], "6.200")
        self.assertEqual(payload["rows"][0][6], "2026-10-12 12:00:00")

    def test_cancel_before_render_never_starts_child(self):
        cancelled = Event()
        cancelled.set()
        with patch.object(pdf.subprocess, "Popen") as start, self.assertRaises(RuntimeError):
            pdf.compute_history_pdf(self.snapshot(), cancelled)
        start.assert_not_called()

    def test_cancel_during_child_drains_and_kills_only_that_process(self):
        cancelled = Event()
        process = Mock(returncode=None)
        process.poll.return_value = None
        def communicate(**kw):
            if kw:
                cancelled.set()
                raise subprocess.TimeoutExpired("renderer", .1)
            return b"", b""
        process.communicate.side_effect = communicate
        with patch.object(pdf.subprocess, "Popen", return_value=process), self.assertRaises(RuntimeError):
            pdf.compute_history_pdf(self.snapshot(), cancelled)
        process.kill.assert_called_once_with()
        self.assertEqual(process.communicate.call_count, 2)

    def test_failed_or_incomplete_child_is_not_saved_or_exposed(self):
        for status, output in ((1, DOCUMENT), (0, b"partial")):
            process = Mock(returncode=status)
            process.poll.return_value = status
            process.communicate.return_value = (output, PRIVATE.encode())
            with self.subTest(status=status), patch.object(pdf.subprocess, "Popen", return_value=process), \
                    self.assertRaises((RuntimeError, ValueError)) as caught:
                pdf.compute_history_pdf(self.snapshot(), Event())
            self.assertNotIn(PRIVATE, str(caught.exception))

    def test_timeout_kills_and_drains_its_child_without_retry(self):
        process = Mock(returncode=None)
        process.poll.return_value = None
        process.communicate.return_value = (b"", b"")
        with patch.object(pdf.subprocess, "Popen", return_value=process) as start, \
                patch.object(pdf, "monotonic", side_effect=[0, 121]), self.assertRaises(TimeoutError):
            pdf.compute_history_pdf(self.snapshot(), Event())
        start.assert_called_once()
        process.kill.assert_called_once_with()

    def test_nonfinite_or_nondata_cells_do_not_reach_child(self):
        for value in (float("nan"), object()):
            snapshot = self.snapshot()
            snapshot["rows"] = [(value,) * 7]
            with self.subTest(value=type(value)), patch.object(pdf.subprocess, "Popen") as start, \
                    self.assertRaises(ValueError):
                pdf.compute_history_pdf(snapshot, Event())
            start.assert_not_called()

    def test_real_child_builds_complete_pdf_without_qt_or_core_imports(self):
        result = pdf.compute_history_pdf(self.snapshot(), Event())
        self.assertTrue(result.startswith(b"%PDF-"))
        self.assertIn(b"/Count 2", result)
        self.assertTrue(result.rstrip().endswith(b"%%EOF"))
        module = Path(pdf.__file__).with_name("history_pdf_renderer.py").read_text(encoding="utf-8")
        self.assertNotIn("PyQt", module)
        self.assertNotIn("models.", module)
        self.assertNotIn("services.", module)
