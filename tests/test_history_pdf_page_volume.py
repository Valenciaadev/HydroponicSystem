"""Report table pages copy only their own rows; pagination stays unchanged."""
import io
import unittest
from unittest.mock import Mock, patch

from views import history_pdf_renderer as renderer


HEADERS = ["pH", "ORP (mV)", "Agua (°C)", "Nivel (cm)", "Aire (°C)",
           "Humedad (%)", "Fecha y hora"]
ROWS_PER_PAGE = 23  # Existing landscape-letter margins/row-height calculation.


class PageRows(list):
    def __radd__(self, other):
        raise AssertionError("Full-period header copy")

    def __iter__(self):
        raise AssertionError("Full-period iteration")


class HistoryPDFPageVolumeTests(unittest.TestCase):
    def write(self, rows, table_factory=None):
        document = Mock()
        document.getPageNumber.return_value = 1
        tables = []
        def table(data, **kwargs):
            tables.append(data)
            result = Mock()
            result.wrap.return_value = (680, 40)
            return result
        with patch.object(renderer.canvas, "Canvas", return_value=document), \
                patch.object(renderer, "ImageReader", side_effect=lambda value: value), \
                patch.object(renderer, "Table", side_effect=table_factory or table):
            renderer.write_pdf_document(io.BytesIO(), rows, "Todo", [None] * 3,
                                        "unused-logo.png", 2026)
        return document, tables

    def test_all_boundaries_keep_every_row_order_header_footer_and_page_count(self):
        for count in (0, 1, 22, 23, 24, 46, 47, 513):
            with self.subTest(count=count):
                original = [[index] * 7 for index in range(count)]
                rows = PageRows(original)
                document, tables = self.write(rows)
                pages = (count + ROWS_PER_PAGE - 1) // ROWS_PER_PAGE
                self.assertEqual(len(tables), pages)
                self.assertEqual([row for page in tables for row in page[1:]], original)
                for page in tables:
                    self.assertEqual(page[0], HEADERS)
                    self.assertLessEqual(len(page) - 1, ROWS_PER_PAGE)
                self.assertEqual(document.showPage.call_count, max(1, pages))
                self.assertEqual(document.drawCentredString.call_count, 1 + pages)
                self.assertEqual(document.drawRightString.call_count, 1 + pages)
                document.save.assert_called_once_with()

    def test_page_slices_do_not_mutate_or_rebuild_the_source_rows(self):
        original = [[index] * 7 for index in range(47)]
        rows = PageRows(original)
        _, tables = self.write(rows)
        for index, row in enumerate(row for page in tables for row in page[1:]):
            self.assertIs(row, original[index])
            self.assertEqual(row, [index] * 7)
        self.assertEqual(len(rows), 47)

    def test_large_period_requests_only_page_slices_not_a_full_copy(self):
        slices = []
        class Rows:
            def __len__(self):
                return 80000
            def __iter__(self):
                raise AssertionError("Full scan")
            def __radd__(self, other):
                raise AssertionError("Full copy")
            def __getitem__(self, key):
                slices.append(key)
                return [[index] * 7 for index in range(key.start, min(key.stop, len(self)))]
        _, tables = self.write(Rows())
        self.assertEqual(len(slices), 3479)
        self.assertTrue(all(key.stop - key.start == ROWS_PER_PAGE for key in slices))
        self.assertEqual(sum(len(page) - 1 for page in tables), 80000)
        self.assertEqual((slices[0].start, slices[-1].stop), (0, 80017))

    def test_table_failure_is_not_saved_as_a_complete_document(self):
        document = Mock()
        with patch.object(renderer.canvas, "Canvas", return_value=document), \
                patch.object(renderer, "ImageReader", side_effect=lambda value: value), \
                patch.object(renderer, "Table", side_effect=RuntimeError("synthetic")), \
                self.assertRaises(RuntimeError):
            renderer.write_pdf_document(io.BytesIO(), PageRows([[1] * 7]), "Todo",
                                        [None] * 3, "unused-logo.png", 2026)
        document.save.assert_not_called()

    def test_real_renderer_keeps_graph_page_and_boundary_table_pages(self):
        row = [6.2, 300, 20, 10, 22, 65, "2026-10-12 06:00:00"]
        for count, pages in ((0, 1), (23, 2), (24, 3), (46, 3), (47, 4)):
            with self.subTest(count=count):
                document = renderer.render_pdf({"rows": [row] * count,
                    "filter": "Todo", "values": row[:6], "labels": [], "year": 2026})
                self.assertTrue(document.startswith(b"%PDF-"))
                self.assertTrue(document.rstrip().endswith(b"%%EOF"))
                self.assertIn(f"/Count {pages}".encode(), document)


if __name__ == "__main__":
    unittest.main()
