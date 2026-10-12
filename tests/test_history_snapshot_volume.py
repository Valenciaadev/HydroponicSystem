"""Bound report preparation copies without truncating data or changing SQL."""
import json
import tempfile
import unittest
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from threading import Event, get_ident
from unittest.mock import Mock, patch

from tests import test_history_read_responsiveness as fixtures
from views.history_reads import read_history_snapshot
from views import history_pdf_export as pdf


class FrozenHistorySnapshotTests(unittest.TestCase):
    def test_worker_freezes_rows_aggregates_labels_without_aliasing_adapter_lists(self):
        rows = [list(fixtures.ROW)]
        values = [list(fixtures.AVERAGES)]
        labels = ['Periodo único']
        snapshot = read_history_snapshot('Mes anterior', Mock(return_value=rows),
            Mock(return_value=values), Mock(return_value=labels), None)
        rows[0][0] = 99
        rows.append(list(fixtures.ROW))
        values[0][0] = 99
        labels[0] = 'changed'
        self.assertEqual(snapshot['rows'], (fixtures.ROW,))
        self.assertEqual(snapshot['values'], (fixtures.AVERAGES,))
        self.assertEqual(snapshot['labels'], ('Periodo único',))

    def test_empty_snapshot_is_frozen_and_does_not_query_aggregates(self):
        aggregate = Mock()
        snapshot = read_history_snapshot('Todo', Mock(return_value=[]), aggregate, Mock(), None)
        aggregate.assert_not_called()
        self.assertEqual((snapshot['rows'], snapshot['values'], snapshot['labels']), ((), (), ()))

    def test_all_five_filters_keep_every_row_order_and_existing_port_arguments(self):
        rows = [fixtures.ROW, (None, 300, 18, 0, 22, 60, datetime(2026, 10, 1))]
        for name, months, count in (('Todo', None, 0), ('Mes anterior', None, 4),
                ('Último trimestre', 3, 3), ('Último semestre', 6, 6), ('Último año', 12, 12)):
            with self.subTest(name=name):
                values = fixtures.AVERAGES if not count else [fixtures.AVERAGES] * count
                aggregate = Mock(return_value=values)
                labels = Mock(return_value=[str(i) for i in range(count)])
                snapshot = read_history_snapshot(name, Mock(return_value=rows), aggregate, labels, months)
                self.assertEqual(snapshot['rows'], tuple(rows))
                self.assertIsInstance(snapshot['values'], tuple)
                self.assertIsInstance(snapshot['labels'], tuple)
                if months:
                    aggregate.assert_called_once_with(months, strict=True)
                    labels.assert_called_once_with(months=months)
                else:
                    aggregate.assert_called_once_with(strict=True)
                    if count:
                        labels.assert_called_once_with(weeks=True)
                    else:
                        labels.assert_not_called()

    def test_existing_decimal_none_and_datetime_cells_are_not_reinterpreted(self):
        row = (Decimal('6.200'), None, Decimal('20.0'), 0, 22, 65, fixtures.ROW[-1])
        snapshot = read_history_snapshot('Todo', Mock(return_value=[row]),
            Mock(return_value=fixtures.AVERAGES), Mock(), None)
        self.assertEqual(snapshot['rows'][0], row)
        self.assertIs(snapshot['rows'][0][-1], row[-1])


class HistoryJSONBatchTests(unittest.TestCase):
    def snapshot(self, count):
        row = (Decimal('6.200'), None, 20, 0, 'áñ🌱', 65, fixtures.ROW[-1])
        return {'rows': tuple(row for _ in range(count)), 'values': fixtures.AVERAGES,
                'labels': (), 'filter': 'Todo', 'year': 2026}

    def test_boundary_sizes_equal_original_json_semantics_without_losing_rows(self):
        for count in (0, 1, 511, 512, 513, 1200):
            with self.subTest(count=count):
                source = self.snapshot(count)
                expected = {'filter': source['filter'], 'values': list(map(float, source['values'])),
                    'labels': [], 'year': 2026,
                    'rows': [[pdf._plain_cell(v) for v in row] for row in source['rows']]}
                result = json.loads(pdf.serialize_history_pdf(source, Event()))
                self.assertEqual(result, expected)

    def test_multi_period_metadata_and_rows_preserve_order(self):
        source = self.snapshot(513)
        source.update(filter='Último año', values=(fixtures.AVERAGES,) * 12,
                      labels=tuple(f'Periodo {i}' for i in range(12)))
        result = json.loads(pdf.serialize_history_pdf(source, Event()))
        self.assertEqual(result['labels'], list(source['labels']))
        self.assertEqual(result['values'], [list(map(float, fixtures.AVERAGES))] * 12)
        self.assertEqual(len(result['rows']), 513)

    def test_only_bounded_slices_are_normalized_and_dumped(self):
        source = self.snapshot(2000)
        slices, dumps = [], []
        class Rows(tuple):
            def __iter__(self):
                raise AssertionError('Must not normalize the entire period')
            def __getitem__(self, key):
                slices.append(key.stop - key.start)
                return super().__getitem__(key)
        source['rows'] = Rows(source['rows'])
        original = pdf.json.dumps
        def dump(value, **kwargs):
            if isinstance(value, list):
                dumps.append(len(value))
            return original(value, **kwargs)
        with patch.object(pdf.json, 'dumps', side_effect=dump):
            result = pdf.serialize_history_pdf(source, Event())
        self.assertEqual(len(json.loads(result)['rows']), 2000)
        self.assertEqual(slices, [512] * 4)
        self.assertEqual(dumps, [512, 512, 512, 464])

    def test_cancel_during_normalization_never_starts_child(self):
        cancelled = Event()
        original = pdf._plain_cell
        def cell(value):
            cancelled.set()
            return original(value)
        with patch.object(pdf, '_plain_cell', side_effect=cell) as convert, \
                patch.object(pdf.subprocess, 'Popen') as start, self.assertRaises(RuntimeError):
            pdf.compute_history_pdf(self.snapshot(2000), cancelled)
        start.assert_not_called()
        self.assertLessEqual(convert.call_count, 512 * 7)

    def test_cancel_after_first_encoded_batch_skips_remaining_rows_and_child(self):
        cancelled = Event()
        original = pdf.json.dumps
        def dump(value, **kwargs):
            result = original(value, **kwargs)
            if isinstance(value, list):
                cancelled.set()
            return result
        with patch.object(pdf.json, 'dumps', side_effect=dump), \
                patch.object(pdf, '_plain_cell', wraps=pdf._plain_cell) as convert, \
                patch.object(pdf.subprocess, 'Popen') as start, self.assertRaises(RuntimeError):
            pdf.compute_history_pdf(self.snapshot(2000), cancelled)
        self.assertEqual(convert.call_count, 512 * 7)
        start.assert_not_called()

    def test_bad_cell_after_batch_boundary_never_starts_child_or_exposes_it(self):
        for bad in ([], {}, object(), float('nan'), float('inf')):
            with self.subTest(kind=type(bad).__name__):
                source = self.snapshot(513)
                source['rows'] = source['rows'][:512] + ((bad,) * 7,)
                with patch.object(pdf.subprocess, 'Popen') as start, self.assertRaises(ValueError):
                    pdf.compute_history_pdf(source, Event())
                start.assert_not_called()

    def test_real_child_accepts_multiple_batches_and_keeps_all_report_pages(self):
        source = self.snapshot(513)
        # 23 table rows/page in the unchanged landscape ReportLab template.
        result = pdf.compute_history_pdf(source, Event())
        self.assertTrue(result.startswith(b'%PDF-'))
        self.assertTrue(result.rstrip().endswith(b'%%EOF'))
        self.assertIn(b'/Count 24', result)


class HistoryPDFCaptureVolumeTests(unittest.TestCase):
    setUpClass = fixtures.HistoryReadResponsivenessTests.__dict__['setUpClass']
    setUp = fixtures.HistoryReadResponsivenessTests.setUp
    tearDown = fixtures.HistoryReadResponsivenessTests.tearDown
    wait = fixtures.HistoryReadResponsivenessTests.wait
    view = fixtures.HistoryReadResponsivenessTests.view

    def test_pdf_click_captures_frozen_references_without_iterating_rows_on_qt(self):
        view = self.view()
        class Rows(tuple):
            def __iter__(self):
                raise AssertionError('Full scan on Qt')
        view._history_snapshot['rows'] = Rows(view._history_snapshot['rows'])
        original = view._history_snapshot
        seen = []
        def compute(snapshot, cancelled):
            seen.append((snapshot, get_ident()))
            return b'%PDF-synthetic\n%%EOF\n'
        with tempfile.TemporaryDirectory(prefix='hydrobox-report-volume-') as directory:
            target = Path(directory) / 'report.pdf'
            view._choose_pdf_destination = Mock(return_value=str(target))
            view._show_pdf_error = Mock()
            with patch.object(pdf, 'compute_history_pdf', side_effect=compute):
                view.generate_pdf()
                self.wait(lambda: not view._pdf_reader.running)
            self.assertTrue(target.exists())
        self.assertIs(seen[0][0]['rows'], original['rows'])
        self.assertIs(seen[0][0]['values'], original['values'])
        self.assertIs(seen[0][0]['labels'], original['labels'])
        self.assertNotEqual(seen[0][1], get_ident())
        view._show_pdf_error.assert_not_called()

    def test_large_snapshot_keeps_only_one_row_container_for_table_and_pdf(self):
        self.queries['get_measurements_by_month'].return_value = [fixtures.ROW] * 20000
        view = self.view()
        self.assertIs(view.all_data, view._history_snapshot['rows'])
        self.assertIsInstance(view.all_data, tuple)
        self.assertEqual(len(view.all_data), 20000)
        self.assertEqual(view.table.rowCount(), 15)
        view.next_page()
        self.assertEqual(view.table.rowCount(), 15)
        self.queries['get_measurements_by_month'].assert_called_once_with(strict=True)

    def test_sync_compatibility_keeps_existing_list_result(self):
        view = self.view(show=False, defer=False)
        self.assertIsInstance(view.all_data, list)
        self.assertEqual(view.all_data, [fixtures.ROW])
