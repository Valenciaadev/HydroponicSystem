"""Isolated PDF filesystem job; no Qt objects, DB resources or delivery callbacks.

DEC-084: cancel before admission; once admitted, attempt replacement exactly
once. The future process coordinator must retain this job until collect(), not
until cancel() or the finished phase. This module does not install that owner.
"""
import os
import re
import logging
from dataclasses import dataclass, replace
from pathlib import Path
from threading import Condition, Event, Thread
from time import monotonic

from views.history_pdf_staging import PDFStageReceipt, _write_pdf_stage
from config.logging_config import log_event


FILTERS = frozenset(('Todo', 'Mes anterior', 'Último trimestre',
                     'Último semestre', 'Último año'))
LOGGER = logging.getLogger('hydrobox.history_pdf_job')


def _error_type(error):
    return re.sub(r'[^A-Za-z0-9_]', '_', type(error).__name__)[:64] or 'Error'


@dataclass(frozen=True)
class PDFExportRequest:
    rows: tuple
    filter_name: str
    values: tuple
    labels: tuple
    year: int
    destination: str

    def __post_init__(self):
        # Shallow capture of the existing frozen containers, not a Qt row scan.
        if any(type(value) is not tuple for value in (self.rows, self.values, self.labels)):
            raise TypeError('Frozen PDF containers required')
        if type(self.filter_name) is not str or self.filter_name not in FILTERS:
            raise ValueError('Invalid PDF filter')
        if type(self.year) is not int or not 1 <= self.year <= 9999:
            raise ValueError('Invalid PDF year')
        if (type(self.destination) is not str or '\x00' in self.destination
                or not Path(self.destination).is_absolute()):
            raise ValueError('Absolute PDF destination required')

    def snapshot(self):
        # Called only by the worker. Destination never goes to the renderer.
        return dict(rows=self.rows, filter=self.filter_name, values=self.values,
                    labels=self.labels, year=self.year)


@dataclass(frozen=True)
class PDFExportResult:
    saved: bool
    cancelled: bool
    code: str
    exception_type: str = ''
    cleanup_failed: bool = False
    cleanup_exception_type: str = ''
    diagnostic_failed: bool = False


@dataclass(frozen=True)
class PDFExportState:
    phase: str
    admitted: bool
    cancel_requested: bool


class PDFExportJob:
    def __init__(self, request, render, *, ready_timeout=120):
        if type(request) is not PDFExportRequest or not callable(render):
            raise TypeError('Frozen request and pure renderer required')
        if (type(ready_timeout) not in (int, float)
                or not 0 < ready_timeout <= 120):
            raise ValueError('Invalid PDF ready timeout')
        self._request, self._render = request, render
        self._ready_timeout = ready_timeout
        self._condition = Condition()
        self._cancelled = Event()
        self._phase = 'new'
        self._admitted = False
        self._deadline = None
        self._started = False
        self._starting = False
        self._result = None
        self._cleanup_error = ''
        self._thread = Thread(target=self._run, name='hydrobox-pdf-export', daemon=False)

    @property
    def state(self):
        with self._condition:
            return PDFExportState(self._phase, self._admitted, self._cancelled.is_set())

    def start(self):
        with self._condition:
            if self._phase != 'new':
                raise RuntimeError('PDF job already started')
            self._phase, self._starting = 'preparing', True
        try:
            self._thread.start()
        except BaseException as error:
            with self._condition:
                # Do not abandon an actually born thread if a launcher fails late.
                self._started = self._thread.ident is not None
                if not self._started:
                    self._request = self._render = None
                    self._result = PDFExportResult(False, False, 'PDF_START_FAILED', _error_type(error))
                    self._phase = 'finished'
                self._starting = False
            return self._started
        with self._condition:
            self._started, self._starting = True, False
        return True

    def cancel(self):
        with self._condition:
            if self._admitted or self._phase == 'finished' or self._cancelled.is_set():
                return False
            self._cancelled.set()
            self._condition.notify_all()
            return True

    def admit(self):
        with self._condition:
            if (self._phase != 'ready' or self._cancelled.is_set()
                    or monotonic() >= self._deadline):
                return False
            self._admitted, self._phase = True, 'admitted'
            self._condition.notify_all()
            return True

    def collect(self):
        with self._condition:
            if self._starting or self._result is None or self._thread.is_alive():
                return None
            if self._started:
                self._thread.join(0)
            return self._result  # Retained, immutable, idempotently observable.

    def _await_admission(self):
        with self._condition:
            if self._cancelled.is_set():
                return 'PDF_CANCELLED'
            self._phase = 'ready'
            self._deadline = monotonic() + self._ready_timeout
            while not self._admitted and not self._cancelled.is_set():
                remaining = self._deadline - monotonic()
                if remaining <= 0:
                    return 'PDF_READY_TIMEOUT'
                self._condition.wait(remaining)
            if not self._admitted:
                return 'PDF_CANCELLED'
            self._phase = 'replacing'
            return ''

    def _remove_stage(self, stage):
        if stage is not None:
            try:
                stage.unlink(missing_ok=True)
            except BaseException as error:
                # Only this request's private stage; never delete the destination.
                self._cleanup_error = _error_type(error)

    def _prepare(self):
        try:
            request = self._request
            destination = Path(request.destination)
            receipt = PDFStageReceipt(self._cancelled)
            stage = _write_pdf_stage(self._render(request.snapshot(), self._cancelled),
                                     destination.parent, receipt, remove_stage=self._remove_stage)
            return stage, destination
        finally:
            # No request/rows/rendered bytes survive the ready handshake.
            self._request = self._render = None

    def _record_result(self, result):
        # Logging handlers can perform filesystem I/O too. Keep that off Qt,
        # outside the state lock, and before final collection/join.
        try:
            log_event(LOGGER, logging.INFO if result.saved else logging.WARNING,
                      'desktop.history.pdf.result', component='history', operation='export_pdf',
                      error_code=result.code, exception_type=result.exception_type,
                      cleanup_exception_type=result.cleanup_exception_type,
                      outcome='saved' if result.saved else 'cancelled' if result.cancelled else 'unconfirmed')
        except BaseException:
            return replace(result, diagnostic_failed=True)  # Known save stays saved.
        return result

    def _run(self):
        stage = None
        saved, cancelled = False, False
        code, error_type = 'PDF_ABORTED', ''
        try:
            if self._cancelled.is_set():
                code = 'PDF_CANCELLED'
            else:
                stage, destination = self._prepare()
                code = self._await_admission() if stage is not None else 'PDF_CANCELLED'
                if not code:
                    # No lock, Event check, retry or timeout after permission.
                    os.replace(stage, destination)
                    saved, stage, code = True, None, 'PDF_SAVED'
            cancelled = code == 'PDF_CANCELLED'
        except Exception as error:
            cancelled = self._cancelled.is_set() and not self._admitted
            code = 'PDF_CANCELLED' if cancelled else (
                'PDF_SAVE_UNCONFIRMED' if self._admitted else 'PDF_PREPARE_FAILED')
            error_type = _error_type(error)
        except BaseException as error:
            code = 'PDF_ABORTED'
            error_type = _error_type(error)  # Unknown outcome, never auto-retry.
        finally:
            self._request = self._render = None
            self._remove_stage(stage)
            result = self._record_result(PDFExportResult(saved, cancelled, code, error_type,
                                                        bool(self._cleanup_error), self._cleanup_error))
            with self._condition:
                self._result = result
                self._phase = 'finished'
