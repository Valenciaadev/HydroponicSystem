"""UI ownership for isolated PDF computation and an atomic local commit."""
import io
import json
import os
import subprocess
import sys
import tempfile
import logging
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from threading import Event
from time import monotonic
from PyQt5.QtCore import QObject, Qt, pyqtSignal

from views.background import BackgroundCall
from config.logging_config import log_event
from views.history_pdf_staging import PDFStageReceipt, prepare_history_pdf
from views.history_pdf_runtime import HistoryPDFRuntime


LOGGER = logging.getLogger("hydrobox.history_pdf")
PDF_JSON_ROW_BATCH_SIZE = 512


def _plain_cell(value):
    if value is None or isinstance(value, (str, int, float)):
        return value
    if isinstance(value, datetime):
        return str(value)
    if isinstance(value, Decimal):
        return str(value)
    raise ValueError("Unsupported report cell")


def write_history_pdf_json(snapshot, cancelled, stream):
    """Write the unchanged child protocol, retaining at most 512 encoded rows."""
    if cancelled.is_set():
        raise RuntimeError("Report rendering cancelled")
    values = snapshot["values"]
    numeric = lambda value: None if value is None else float(value)
    normalized = ([numeric(v) for v in values] if snapshot["filter"] == "Todo"
                  else [[numeric(v) for v in row] for row in values])
    metadata = {"filter": snapshot["filter"], "values": normalized,
                "labels": list(snapshot["labels"]), "year": snapshot["year"]}
    rows = snapshot['rows']

    def write(data):
        if stream.write(data) != len(data):
            raise OSError("Incomplete report request write")

    # One JSON object on stdin, not JSON Lines; no rows dropped or reordered.
    write(json.dumps(metadata, ensure_ascii=False, allow_nan=False).encode('utf-8')[:-1])
    write(b', "rows": [')
    for start in range(0, len(rows), PDF_JSON_ROW_BATCH_SIZE):
        if cancelled.is_set():
            raise RuntimeError("Report rendering cancelled")
        batch = [[_plain_cell(value) for value in row]
                 for row in rows[start:start + PDF_JSON_ROW_BATCH_SIZE]]
        encoded = json.dumps(batch, ensure_ascii=False, allow_nan=False).encode('utf-8')
        if cancelled.is_set():
            raise RuntimeError("Report rendering cancelled")
        if start:
            write(b', ')
        write(encoded[1:-1])
        del batch, encoded
    write(b']}')
    if cancelled.is_set():
        raise RuntimeError("Report rendering cancelled")


def serialize_history_pdf(snapshot, cancelled):
    """Compatibility helper for callers explicitly requesting complete bytes."""
    with io.BytesIO() as buffer:
        write_history_pdf_json(snapshot, cancelled, buffer)
        return buffer.getvalue()


def compute_history_pdf(snapshot, cancelled):
    """Run a pure renderer with the application's interpreter/vendor, no Qt."""
    # Preserve only interpreter/font/temp/runtime paths. Never pass Core/API env.
    allowed = ("PATH", "PYTHONPATH", "SYSTEMROOT", "WINDIR", "TEMP", "TMP",
               "HOME", "USERPROFILE", "APPDATA", "LOCALAPPDATA", "LANG", "LC_ALL")
    environment = {key: os.environ[key] for key in allowed if key in os.environ}
    environment["MPLBACKEND"] = "Agg"
    if cancelled.is_set():
        raise RuntimeError("Report rendering cancelled")
    # This worker owns the file until the child has exited and been drained.
    # Passing its handle avoids a complete JSON bytes buffer in the parent;
    # the child still reads exactly the same single JSON object on stdin.
    with tempfile.TemporaryFile(mode="w+b", prefix=".hydrobox-report-input-") as stream:
        write_history_pdf_json(snapshot, cancelled, stream)
        stream.flush()
        stream.seek(0)
        if cancelled.is_set():
            raise RuntimeError("Report rendering cancelled")
        process = subprocess.Popen(
            [sys.executable, "-m", "views.history_pdf_renderer"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, stdin=stream,
            cwd=Path(__file__).resolve().parents[1], env=environment,
            creationflags=subprocess.CREATE_NO_WINDOW if os.name == "nt" else 0,
        )
        deadline = monotonic() + 120
        try:
            while True:
                if cancelled.is_set():
                    raise RuntimeError("Report rendering cancelled")
                if monotonic() >= deadline:
                    raise TimeoutError("Report renderer timeout")
                try:
                    result, _private_diagnostic = process.communicate(timeout=0.1)
                    break
                except subprocess.TimeoutExpired:
                    pass
            if process.returncode != 0:
                raise RuntimeError("Report renderer failed")
        finally:
            if process.poll() is None:
                process.kill()
            process.communicate()
    if not result.startswith(b"%PDF-") or not result.rstrip().endswith(b"%%EOF"):
        raise ValueError("Incomplete report")
    return result


def commit_history_pdf(document, destination):
    """Sync compatibility helper; Home uses worker-owned staging instead."""
    stage = None
    try:
        with tempfile.NamedTemporaryFile(prefix=".hydrobox-export-", suffix=".pdf",
                                         dir=destination.parent, delete=False) as stream:
            stage = Path(stream.name)
            stream.write(document)
        os.replace(stage, destination)
        stage = None
    finally:
        if stage is not None:
            try:
                stage.unlink(missing_ok=True)
            except OSError as error:
                log_event(LOGGER, logging.WARNING, "desktop.history.pdf.cleanup.failed",
                          component="history", operation="export_pdf_cleanup",
                          exception_type=type(error).__name__, outcome="failed")


class _PDFStageSignals(QObject):
    ready = pyqtSignal(object)


class HistoryPDFLifecycle(HistoryPDFRuntime):
    def _init_pdf_export(self, defer_load=False):
        if self._init_process_pdf(defer_load):
            return
        self._pdf_reader = BackgroundCall(self)
        self._pdf_reader.finished.connect(self._pdf_export_finished)
        self._pdf_export_request = None
        self._pdf_exporting = False
        self._pdf_dialog_open = False
        self._pdf_cancelled = None
        self._pdf_receipt = None
        self._pdf_destroy_cancel = None
        self._pdf_stage_signals = _PDFStageSignals(self)
        self._pdf_stage_signals.ready.connect(self._commit_pdf_stage, Qt.QueuedConnection)

    def _invalidate_pdf_export(self):
        if self._pdf_process is not None:
            self._invalidate_process_pdf()
            return
        self._pdf_export_request = None
        self._pdf_reader.cancel_delivery()
        if self._pdf_cancelled is not None:
            self._pdf_cancelled.set()
        # Keep the busy slot: rendering can still run in the child process.
        self._pdf_exporting = self._pdf_reader.running

    def export_pdf_async(self):
        if self._pdf_process is not None:
            self._export_process_pdf()
            return
        if self._pdf_reader.running or self._pdf_exporting or self._pdf_dialog_open:
            return
        if not self._can_export_history_snapshot() or not self.pdf_button.isEnabled():
            self._history_expired()
            return
        self._pdf_dialog_open = True
        try:
            owner, generation = self._read_owner, self._read_generation
            destination = self._choose_pdf_destination()
            if not destination:
                return
            if not self._history_context_current(owner, generation) or not self._can_export_history_snapshot():
                self._history_expired()
                return
            original = self._history_snapshot
            # READ freezes these containers in its worker; capture references
            # after the chooser without scanning/copying the full period on Qt.
            snapshot = {"rows": original["rows"],
                        "filter": original["filter"], "labels": original["labels"],
                        "values": original["values"],
                        "year": datetime.now().year}
            request = (owner, generation, snapshot["filter"], Path(destination))
            self._pdf_export_request = request
            cancelled = self._pdf_cancelled = Event()
            receipt = self._pdf_receipt = PDFStageReceipt(cancelled)
            # This plain Event callback remains safe during QObject destruction.
            self._pdf_destroy_cancel = lambda _owner=None: cancelled.set()
            self.destroyed.connect(self._pdf_destroy_cancel)
            self._pdf_exporting = True
            self.pdf_button.setText("Exportando…")
            self.pdf_button.setEnabled(False)
            operation, render = prepare_history_pdf, compute_history_pdf
            parent_directory, offer = request[3].parent, self._pdf_stage_signals.ready.emit
            self._pdf_reader.start(lambda: operation(snapshot, parent_directory, receipt, offer, render),
                None,
                lambda error: self._pdf_export_failed(error, request))
        except Exception as error:
            self._pdf_export_failed(error, self._pdf_export_request)
            if not self._pdf_reader.running:
                self._pdf_export_finished()
        finally:
            self._pdf_dialog_open = False

    def _pdf_request_current(self, request):
        return (request is not None and request is self._pdf_export_request
                and self._history_context_current(request[0], request[1])
                and self.current_filter == request[2]
                and self._can_export_history_snapshot())

    def _commit_pdf_stage(self, receipt):
        request = self._pdf_export_request
        try:
            if receipt is not self._pdf_receipt or not self._pdf_request_current(request):
                return
            stage = receipt.claim()
            if stage is None:
                return
            # Payload writes/close/unlink are worker-owned. Only the final
            # same-filesystem rename stays here, after the current-session guard.
            os.replace(stage, request[3])
            log_event(LOGGER, logging.INFO, "desktop.history.pdf.saved",
                      component="history", operation="export_pdf", outcome="saved")
        except Exception as error:
            self._pdf_export_failed(error, request)
        finally:
            receipt.acknowledge()

    def _pdf_export_failed(self, error, request):
        if not self._accept_reads:
            return
        try:
            if request is not None and not self._pdf_request_current(request):
                return
        except Exception:
            return
        log_event(LOGGER, logging.ERROR, "desktop.history.pdf.failed",
                  component="history", operation="export_pdf",
                  exception_type=type(error).__name__, outcome="unconfirmed")
        self._show_pdf_error()

    def _pdf_export_finished(self):
        if self._pdf_reader.running:
            return  # A nested dialog may have started a newer explicit export.
        self._pdf_exporting = False
        self._pdf_export_request = None
        self._pdf_cancelled = None
        self._pdf_receipt = None
        if self._pdf_destroy_cancel is not None:
            self.destroyed.disconnect(self._pdf_destroy_cancel)
            self._pdf_destroy_cancel = None
        if not self._accept_reads:
            return
        self.pdf_button.setText("Exportar PDF")
        self.pdf_button.setEnabled(bool(self.all_data) and self._can_export_history_snapshot())
