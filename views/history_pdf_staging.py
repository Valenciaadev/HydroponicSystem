"""Worker-owned staging; Qt may claim a ready file only for a current request."""
import logging
import tempfile
from pathlib import Path
from threading import Event, Lock
from time import monotonic

from config.logging_config import log_event


LOGGER = logging.getLogger('hydrobox.history_pdf_staging')
PDF_WRITE_CHUNK_BYTES = 1024 * 1024


class PDFStageReceipt:
    def __init__(self, cancelled):
        self.cancelled = cancelled
        self._lock = Lock()
        self._done = Event()
        self._state = 'writing'
        self._path = None

    def publish(self, path):
        with self._lock:
            if self.cancelled.is_set():
                return False
            self._path = path
            self._state = 'ready'
            return True

    def claim(self):
        with self._lock:
            if self._state != 'ready' or self.cancelled.is_set():
                return None
            self._state = 'claimed'
            return self._path

    def acknowledge(self):
        with self._lock:
            self._state = 'done'
            self._done.set()

    def wait_for_acknowledgement(self):
        deadline = monotonic() + 120
        while not self._done.wait(0.1):
            with self._lock:
                # Once Qt claims the file, do not unlink under its os.replace.
                if self._state == 'claimed':
                    continue
                if self.cancelled.is_set():
                    self._state = 'retired'
                    return
                if monotonic() >= deadline:
                    self._state = 'retired'
                    raise TimeoutError('Report stage delivery timeout')

    def retire(self):
        with self._lock:
            self._state = 'retired'
            self._path = None


def _remove_pdf_stage(stage):
    if stage is not None:
        try:
            stage.unlink(missing_ok=True)
        except OSError as error:
            log_event(LOGGER, logging.WARNING, 'desktop.history.pdf.cleanup.failed',
                      component='history', operation='export_pdf_cleanup',
                      exception_type=type(error).__name__, outcome='failed')


def _write_pdf_stage(document, parent_directory, receipt, *, remove_stage=None):
    """Return only a closed file; failed/partial writes retain cleanup ownership."""
    stage = None
    ready = False
    try:
        if receipt.cancelled.is_set():
            return
        if not isinstance(document, bytes) or not document.startswith(b'%PDF-') or not document.rstrip().endswith(b'%%EOF'):
            raise ValueError('Incomplete report')
        with tempfile.NamedTemporaryFile(prefix='.hydrobox-export-', suffix='.pdf',
                                         dir=parent_directory, delete=False) as stream:
            stage = Path(stream.name)
            data = memoryview(document)
            for start in range(0, len(data), PDF_WRITE_CHUNK_BYTES):
                if receipt.cancelled.is_set():
                    return
                chunk = data[start:start + PDF_WRITE_CHUNK_BYTES]
                if stream.write(chunk) != len(chunk):
                    raise OSError('Incomplete report write')
        ready = True
        return stage
    finally:
        if not ready:
            receipt.retire()
            (_remove_pdf_stage if remove_stage is None else remove_stage)(stage)


def _deliver_pdf_stage(stage, receipt, offer):
    """Retain file ownership, not document buffers, across queued delivery."""
    try:
        if stage is None:
            return
        if not receipt.publish(stage):
            return
        offer(receipt)  # Signal bridge only; never a bound QWidget in this worker.
        receipt.wait_for_acknowledgement()
    finally:
        receipt.retire()
        _remove_pdf_stage(stage)


def stage_history_pdf(document, parent_directory, receipt, offer):
    """Compatibility entrypoint for callers that already own a PDF document."""
    stage = _write_pdf_stage(document, parent_directory, receipt)
    del document
    _deliver_pdf_stage(stage, receipt, offer)


def prepare_history_pdf(snapshot, parent_directory, receipt, offer, render):
    # The renderer result and all write memoryviews leave scope when this call
    # returns, before Qt is offered the file. No document local spans its ACK.
    stage = _write_pdf_stage(render(snapshot, receipt.cancelled), parent_directory, receipt)
    _deliver_pdf_stage(stage, receipt, offer)
