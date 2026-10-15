"""Worker-owned renderer input: exact JSON, bounded writes and file lifetime."""
import json
import subprocess
import tempfile
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from threading import Event
from unittest.mock import Mock, patch

from views import history_pdf_export as pdf


DOCUMENT = b'%PDF-synthetic\n%%EOF\n'
TEMPORARY_FILE = tempfile.TemporaryFile


class InputStream:
    def __init__(self, stream, *, fail=None, cancelled=None):
        self.stream = stream
        self.fail = fail
        self.cancelled = cancelled
        self.writes = []

    def __getattr__(self, name):
        return getattr(self.stream, name)

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return self.stream.__exit__(*args)

    def write(self, data):
        self.writes.append(len(data))
        if self.fail == 'write':
            raise OSError('synthetic private disk failure')
        if self.fail == 'short':
            return self.stream.write(data[:-1])
        result = self.stream.write(data)
        if self.cancelled is not None and data == b']}':
            self.cancelled.set()
        return result

    def flush(self):
        if self.fail == 'flush':
            raise OSError('synthetic private flush failure')
        return self.stream.flush()

    def seek(self, *args):
        if self.fail == 'seek':
            raise OSError('synthetic private seek failure')
        return self.stream.seek(*args)


class HistoryPDFInputStreamTests(unittest.TestCase):
    def snapshot(self, count=1200):
        return {'filter': 'Todo', 'values': (6.2, 350, 20, 10, 22, 65),
                'labels': (), 'year': 2026,
                'rows': tuple((Decimal('6.200'), None, i, 0, 'áñ🌱', 65,
                               datetime(2026, 10, 15, 12)) for i in range(count))}

    def process(self):
        process = Mock(returncode=0)
        process.poll.return_value = 0
        process.communicate.return_value = DOCUMENT, b'private diagnostic'
        return process

    def factory(self, streams, **options):
        def create(**kwargs):
            stream = InputStream(TEMPORARY_FILE(**kwargs), **options)
            streams.append(stream)
            return stream
        return create

    def test_real_export_bypasses_complete_bytes_serializer_and_preserves_json(self):
        for count in (0, 1, 511, 512, 513, 1200):
            with self.subTest(count=count):
                snapshot = self.snapshot(count)
                expected = pdf.serialize_history_pdf(snapshot, Event())
                streams, payloads = [], []
                process = self.process()
                def start(*args, **kwargs):
                    stream = kwargs['stdin']
                    self.assertIs(stream, streams[0])
                    self.assertFalse(stream.closed)
                    self.assertEqual(stream.tell(), 0)
                    payloads.append(stream.read())
                    return process
                with patch.object(pdf.tempfile, 'TemporaryFile', self.factory(streams)), \
                        patch.object(pdf, 'serialize_history_pdf', side_effect=AssertionError('Full JSON bytes')), \
                        patch.object(pdf.subprocess, 'Popen', side_effect=start):
                    self.assertEqual(pdf.compute_history_pdf(snapshot, Event()), DOCUMENT)
                self.assertEqual(payloads, [expected])
                self.assertEqual(len(json.loads(payloads[0])['rows']), count)
                self.assertTrue(streams[0].closed)
                for call in process.communicate.call_args_list:
                    self.assertNotIn('input', call.kwargs)
                    self.assertEqual(call.args, ())

    def test_large_input_uses_bounded_writes_not_a_full_json_payload(self):
        streams = []
        with patch.object(pdf.tempfile, 'TemporaryFile', self.factory(streams)), \
                patch.object(pdf.subprocess, 'Popen', return_value=self.process()):
            pdf.compute_history_pdf(self.snapshot(20000), Event())
        self.assertTrue(streams[0].closed)
        self.assertGreater(len(streams[0].writes), 39)
        self.assertLess(max(streams[0].writes), 65000)
        self.assertGreater(sum(streams[0].writes), 1000000)

    def test_monthly_metadata_keeps_all_labels_aggregates_and_ordered_rows(self):
        source = self.snapshot(513)
        source.update(filter='Último año', values=(source['values'],) * 12,
                      labels=tuple(f'Periodo {i}' for i in range(12)))
        expected = pdf.serialize_history_pdf(source, Event())
        payloads = []
        def spawn(*args, **kwargs):
            payloads.append(kwargs['stdin'].read())
            return self.process()
        with patch.object(pdf.subprocess, 'Popen', side_effect=spawn):
            pdf.compute_history_pdf(source, Event())
        self.assertEqual(payloads, [expected])
        self.assertEqual(json.loads(payloads[0])['labels'], list(source['labels']))

    def test_open_failure_never_starts_renderer(self):
        with patch.object(pdf.tempfile, 'TemporaryFile', side_effect=OSError('private')), \
                patch.object(pdf.subprocess, 'Popen') as start, self.assertRaises(OSError):
            pdf.compute_history_pdf(self.snapshot(), Event())
        start.assert_not_called()

    def test_disk_and_short_write_failures_close_input_before_any_child(self):
        for failure in ('write', 'short', 'flush', 'seek'):
            streams = []
            with self.subTest(failure=failure), \
                    patch.object(pdf.tempfile, 'TemporaryFile', self.factory(streams, fail=failure)), \
                    patch.object(pdf.subprocess, 'Popen') as start, self.assertRaises(OSError):
                pdf.compute_history_pdf(self.snapshot(), Event())
            start.assert_not_called()
            self.assertTrue(streams[0].closed)

    def test_invalid_later_batch_closes_partially_written_input(self):
        streams = []
        source = self.snapshot(513)
        source['rows'] = source['rows'][:512] + ((object(),) * 7,)
        with patch.object(pdf.tempfile, 'TemporaryFile', self.factory(streams)), \
                patch.object(pdf.subprocess, 'Popen') as start, self.assertRaises(ValueError):
            pdf.compute_history_pdf(source, Event())
        start.assert_not_called()
        self.assertTrue(streams[0].closed)
        self.assertGreater(sum(streams[0].writes), 1000)

    def test_cancel_after_final_write_closes_input_without_starting_child(self):
        streams, cancelled = [], Event()
        with patch.object(pdf.tempfile, 'TemporaryFile', self.factory(streams, cancelled=cancelled)), \
                patch.object(pdf.subprocess, 'Popen') as start, self.assertRaises(RuntimeError):
            pdf.compute_history_pdf(self.snapshot(), cancelled)
        start.assert_not_called()
        self.assertTrue(streams[0].closed)

    def test_process_start_failure_closes_input(self):
        streams = []
        with patch.object(pdf.tempfile, 'TemporaryFile', self.factory(streams)), \
                patch.object(pdf.subprocess, 'Popen', side_effect=OSError('private')), \
                self.assertRaises(OSError):
            pdf.compute_history_pdf(self.snapshot(), Event())
        self.assertTrue(streams[0].closed)

    def test_failed_or_incomplete_child_also_closes_input(self):
        for status, result in ((1, DOCUMENT), (0, b'partial')):
            streams, process = [], self.process()
            process.returncode = status
            process.poll.return_value = status
            process.communicate.return_value = result, b'private diagnostic'
            with self.subTest(status=status), \
                    patch.object(pdf.tempfile, 'TemporaryFile', self.factory(streams)), \
                    patch.object(pdf.subprocess, 'Popen', return_value=process), \
                    self.assertRaises((RuntimeError, ValueError)) as caught:
                pdf.compute_history_pdf(self.snapshot(), Event())
            self.assertTrue(streams[0].closed)
            self.assertNotIn('private diagnostic', str(caught.exception))

    def test_cancel_and_timeout_drain_child_before_closing_its_input(self):
        for outcome in ('cancel', 'timeout'):
            streams, cancelled = [], Event()
            process = self.process()
            process.poll.return_value = None
            def communicate(**kwargs):
                self.assertFalse(streams[0].closed)
                self.assertNotIn('input', kwargs)
                if kwargs:
                    cancelled.set()
                    raise subprocess.TimeoutExpired('renderer', .1)
                return b'', b''
            process.communicate.side_effect = communicate
            clock = [0, 121] if outcome == 'timeout' else [0, 1]
            with self.subTest(outcome=outcome), \
                    patch.object(pdf.tempfile, 'TemporaryFile', self.factory(streams)), \
                    patch.object(pdf.subprocess, 'Popen', return_value=process), \
                    patch.object(pdf, 'monotonic', side_effect=clock), \
                    self.assertRaises(TimeoutError if outcome == 'timeout' else RuntimeError):
                pdf.compute_history_pdf(self.snapshot(), cancelled)
            process.kill.assert_called_once_with()
            self.assertTrue(streams[0].closed)

    def test_real_child_reads_temp_file_and_close_removes_it(self):
        streams = []
        with tempfile.TemporaryDirectory(prefix='hydrobox-input-test-') as directory:
            def create(**kwargs):
                stream = TEMPORARY_FILE(dir=directory, **kwargs)
                streams.append(stream)
                return stream
            with patch.object(pdf.tempfile, 'TemporaryFile', side_effect=create):
                result = pdf.compute_history_pdf(self.snapshot(24), Event())
            self.assertTrue(result.startswith(b'%PDF-'))
            self.assertTrue(result.rstrip().endswith(b'%%EOF'))
            self.assertIn(b'/Count 3', result)
            self.assertTrue(streams[0].closed)
            self.assertEqual(list(Path(directory).iterdir()), [])
