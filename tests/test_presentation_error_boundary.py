"""ERR-02: failed presentation reads never expose database diagnostics."""
import io
import os
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from types import SimpleNamespace
from unittest.mock import Mock, patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
os.environ.setdefault("HYDROBOX_MODE", "development")
os.environ.setdefault("HYDROBOX_CAMERA_ENABLED", "0")

from PyQt5.QtWidgets import QApplication, QLabel

from views.crop_management_view import CropManagementView
from views.history_view import HistoryView
from views.summary_view import SummaryView
from models import database


DIAGNOSTIC = "SELECT private_field; private@example.invalid; password=synthetic-private"
CROP = {"id": 7, "name": "Lechuga", "selected": 1}


class PresentationErrorBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def assert_private_absent(self, *values):
        text = " ".join(str(value) for value in values)
        for private in ("SELECT", "private@example.invalid", "synthetic-private"):
            self.assertNotIn(private, text)

    def summary_owner(self):
        owner = SimpleNamespace(
            ideal_ranges={"Nivel pH del agua": (5.5, 6.5)},
            tooltips_dict={"Nivel pH del agua": "Old crop limits", "Nivel del agua": "Water level info"},
            _get_selected_crop_from_db=Mock(return_value=(7, "Lechuga")),
            _build_tooltips_from_sensors_data=Mock(),
            _recompute_all_card_states=Mock(),
        )
        owner._clear_crop_ranges = lambda: SummaryView._clear_crop_ranges(owner)
        return owner

    def test_selected_crop_failure_has_bounded_log_and_no_diagnostic(self):
        output = io.StringIO()
        with patch("views.summary_view.get_crops", side_effect=RuntimeError(DIAGNOSTIC)), \
             patch("views.summary_view.log_event") as log, redirect_stdout(output), redirect_stderr(output):
            result = SummaryView._get_selected_crop_from_db(SimpleNamespace())
        self.assertEqual(result, (None, None))
        self.assert_private_absent(log.call_args_list, output.getvalue())
        self.assertEqual(log.call_args.kwargs["operation"], "selected_crop")
        self.assertEqual(log.call_args.kwargs["exception_type"], "RuntimeError")

    def test_crop_name_failure_invalidates_prior_limits_and_tooltips(self):
        owner = self.summary_owner()
        output = io.StringIO()
        with patch("views.summary_view.get_crops", side_effect=ValueError(DIAGNOSTIC)), \
             patch("views.summary_view.get_sensors_data") as ranges, \
             patch("views.summary_view.log_event") as log, redirect_stdout(output):
            SummaryView.refresh_ideal_ranges_from_db(owner, crop_id=7)
        self.assertEqual(owner.ideal_ranges, {})
        self.assertIn("no disponibles", owner.tooltips_dict["Nivel pH del agua"])
        self.assertEqual(owner.tooltips_dict["Nivel del agua"], "Water level info")
        owner._recompute_all_card_states.assert_called_once()
        ranges.assert_not_called()
        self.assert_private_absent(log.call_args_list, owner.tooltips_dict, output.getvalue())

    def test_ranges_failure_invalidates_prior_limits_without_fake_success(self):
        owner = self.summary_owner()
        output = io.StringIO()
        with patch("views.summary_view.get_sensors_data", side_effect=RuntimeError(DIAGNOSTIC)), \
             patch("views.summary_view.log_event") as log, redirect_stdout(output):
            SummaryView.refresh_ideal_ranges_from_db(owner)
        self.assertEqual(owner.ideal_ranges, {})
        owner._build_tooltips_from_sensors_data.assert_not_called()
        owner._recompute_all_card_states.assert_called_once()
        self.assertEqual(log.call_count, 1)
        self.assertEqual(log.call_args.kwargs["outcome"], "failed")
        self.assert_private_absent(log.call_args_list, owner.tooltips_dict, output.getvalue())

    def test_absent_selected_crop_also_clears_prior_limits(self):
        owner = self.summary_owner()
        owner._get_selected_crop_from_db.return_value = (None, None)
        SummaryView.refresh_ideal_ranges_from_db(owner)
        self.assertEqual(owner.ideal_ranges, {})
        owner._recompute_all_card_states.assert_called_once()

    def test_crop_range_error_is_readable_and_does_not_render_zero_ranges(self):
        output = io.StringIO()
        with patch("views.crop_management_view.get_crops", return_value=[CROP]), \
             patch("views.crop_management_view.get_sensors_data", side_effect=RuntimeError(DIAGNOSTIC)), \
             patch("views.crop_management_view.log_event") as log, redirect_stdout(output), redirect_stderr(output):
            view = CropManagementView(None)
        self.addCleanup(view.deleteLater)
        texts = [label.text() for label in view.details_frames[7].findChildren(QLabel)]
        self.assertTrue(any("No se pudieron cargar los rangos" in text for text in texts))
        self.assertEqual(view.details_frames[7].findChildren(QLabel, "range_values"), [])
        self.assert_private_absent(log.call_args_list, texts, output.getvalue())

    def history_owner(self):
        return SimpleNamespace(
            filter_combo=Mock(currentText=Mock(return_value="Todo")),
            current_filter=None, all_data=[("stale",)], current_page=5,
            show_page=Mock(), update_graphs=Mock(), show_error_message=Mock(),
            pdf_button=Mock(), empty_table_state=Mock(),
        )

    def test_history_load_failure_clears_stale_rows_and_can_retry_same_period(self):
        owner = self.history_owner()
        output = io.StringIO()
        with patch("views.history_view.get_all_measurements", side_effect=RuntimeError(DIAGNOSTIC)), \
             patch("views.history_view.log_event") as log, redirect_stdout(output):
            HistoryView.populate_table(owner)
        self.assertEqual(owner.all_data, [])
        self.assertEqual(owner.current_page, 0)
        self.assertIsNone(owner.current_filter)
        owner.show_page.assert_called_once()
        owner.pdf_button.setEnabled.assert_called_once_with(False)
        owner.update_graphs.assert_not_called()
        owner.empty_table_state.title_label.setText.assert_called_with("No se pudo cargar el historial")
        self.assert_private_absent(log.call_args_list, owner.show_error_message.call_args_list, output.getvalue())
        with patch("views.history_view.get_all_measurements", return_value=[("recovered",)]) as read:
            HistoryView.populate_table(owner)
        read.assert_called_once()
        self.assertEqual(owner.all_data, [("recovered",)])
        owner.pdf_button.setEnabled.assert_called_with(True)
        owner.update_graphs.assert_called_once_with([("recovered",)])

    def test_empty_history_after_failure_is_not_presented_as_an_error(self):
        owner = self.history_owner()
        with patch("views.history_view.get_all_measurements", return_value=[]), \
             patch("views.history_view.log_event") as log:
            HistoryView.populate_table(owner)
        log.assert_not_called()
        owner.empty_table_state.title_label.setText.assert_called_with("No hay mediciones en este periodo")
        self.assertIn("No hay datos", owner.show_error_message.call_args.args[0])

    def test_failed_graphs_hide_partial_plots_and_disable_pdf(self):
        owner = Mock()
        owner.filter_combo.currentText.return_value = "Todo"
        output = io.StringIO()
        with patch("views.history_view.get_all_averages", side_effect=RuntimeError(DIAGNOSTIC)), \
             patch("views.history_view.log_event") as log, redirect_stdout(output):
            HistoryView.update_graphs(owner, [("row",)])
        owner.show_error_message.assert_called_once()
        self.assertIn("No se pudieron actualizar", owner.show_error_message.call_args.args[0])
        owner.pdf_button.setEnabled.assert_called_once_with(False)
        self.assertIsNone(owner.current_filter)
        self.assert_private_absent(log.call_args_list, owner.show_error_message.call_args_list, output.getvalue())

    def test_disabled_pdf_cannot_export_partial_graphs_via_direct_call(self):
        owner = self.history_owner()
        owner.pdf_button.isEnabled.return_value = False
        with patch("views.history_view.QFileDialog.getSaveFileName") as dialog:
            HistoryView.generate_pdf(owner)
        dialog.assert_not_called()

    def test_real_history_widgets_recover_after_read_failure(self):
        with patch("views.history_view.get_all_measurements", return_value=[]), \
             patch("views.history_view.get_measurements_by_month", return_value=[]):
            view = HistoryView(None)
            view.filter_combo.setCurrentText("Todo")
        self.addCleanup(view.deleteLater)
        output = io.StringIO()
        with patch("views.history_view.get_all_measurements", side_effect=RuntimeError(DIAGNOSTIC)), \
             patch("views.history_view.log_event") as log, redirect_stdout(output):
            view.populate_table(force=True)
        self.assertEqual(view.table.rowCount(), 0)
        self.assertTrue(view.table.isHidden())
        self.assertTrue(view.graphics_container.isHidden())
        self.assertFalse(view.pdf_button.isEnabled())
        self.assertEqual(view.empty_table_state.title_label.text(), "No se pudo cargar el historial")
        self.assert_private_absent(log.call_args_list, view.graphics_empty_state.message_label.text(), output.getvalue())
        rows = [(6.2, 350, 20, 10, 22, 65, "2026-10-11 00:00:00")]
        with patch("views.history_view.get_all_measurements", return_value=rows), \
             patch("views.history_view.get_all_averages", return_value=(6.2, 350, 20, 10, 22, 65)):
            view.populate_table()
        self.assertEqual(view.table.rowCount(), 1)
        self.assertFalse(view.table.isHidden())
        self.assertFalse(view.graphics_container.isHidden())
        self.assertTrue(view.pdf_button.isEnabled())

    def test_real_adapters_keep_fallback_default_but_raise_safe_strict_errors(self):
        readers = ((database.get_crops, ()), (database.get_sensors_data, (7,)),
                   (database.get_all_averages, ()), (database.get_weekly_averages, (1,)),
                   (database.get_monthly_averages, (1,)), (database.get_all_measurements, ()),
                   (database.get_measurements_by_month, ()), (database.get_measurements_by_quarter, ()),
                   (database.get_measurements_by_semester, ()), (database.get_measurements_by_year, ()))
        output = io.StringIO()
        with ExitStack() as stack:
            for repository, method in ((database.CROP_REPOSITORY, "list_crops"),
                                       (database.SENSOR_REPOSITORY, "get_crop_ranges"),
                                       (database.MEASUREMENT_REPOSITORY, "get_averages"),
                                       (database.MEASUREMENT_REPOSITORY, "get_snapshots")):
                stack.enter_context(patch.object(repository, method, side_effect=RuntimeError(DIAGNOSTIC)))
            log = stack.enter_context(patch("models.database.log_event"))
            stack.enter_context(redirect_stdout(output))
            for reader, args in readers:
                with self.subTest(reader=reader.__name__):
                    self.assertEqual(reader(*args), [])
                    with self.assertRaises(database.DesktopReadError) as caught:
                        reader(*args, strict=True)
                    self.assert_private_absent(str(caught.exception))
                    self.assertTrue(caught.exception.__suppress_context__)
        self.assert_private_absent(log.call_args_list, output.getvalue())

    def test_history_repository_failure_reaches_ui_instead_of_becoming_empty(self):
        owner = self.history_owner()
        output = io.StringIO()
        with patch.object(database.MEASUREMENT_REPOSITORY, "get_snapshots", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs("hydrobox", level="ERROR") as logs, redirect_stdout(output):
            HistoryView.populate_table(owner)
        owner.empty_table_state.title_label.setText.assert_called_with("No se pudo cargar el historial")
        self.assertEqual(owner.all_data, [])
        self.assert_private_absent(logs.output, output.getvalue())

    def test_summary_repository_failure_reaches_ui_and_invalidates_ranges(self):
        owner = self.summary_owner()
        output = io.StringIO()
        with patch.object(database.SENSOR_REPOSITORY, "get_crop_ranges", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs("hydrobox", level="ERROR") as logs, redirect_stdout(output):
            SummaryView.refresh_ideal_ranges_from_db(owner)
        self.assertEqual(owner.ideal_ranges, {})
        owner._build_tooltips_from_sensors_data.assert_not_called()
        self.assert_private_absent(logs.output, owner.tooltips_dict, output.getvalue())

    def test_connection_and_utc_errors_never_log_private_connector_messages(self):
        import mysql.connector
        from models.db_connection import connect_v2_db
        from config.database import DatabaseSettings, DatabaseConfigurationError
        settings = DatabaseSettings(host="db.local", port=3306, user="test", password="unit-test-only")
        with patch("models.db_connection.read_database_settings", return_value=settings) as read, \
             patch("models.db_connection.mysql.connector.connect") as connect:
            read.side_effect = DatabaseConfigurationError(DIAGNOSTIC)
            with self.assertLogs("hydrobox", level="ERROR") as logs:
                self.assertIsNone(connect_v2_db())
            self.assert_private_absent(logs.output)
            read.side_effect = None
            connect.side_effect = mysql.connector.Error(DIAGNOSTIC)
            with self.assertLogs("hydrobox", level="ERROR") as logs:
                self.assertIsNone(connect_v2_db())
            self.assert_private_absent(logs.output)
            connect.side_effect = None
            connection = connect.return_value
            connection.cursor.return_value.execute.side_effect = mysql.connector.Error(DIAGNOSTIC)
            with self.assertLogs("hydrobox", level="ERROR") as logs:
                self.assertIsNone(connect_v2_db())
            self.assert_private_absent(logs.output)
            connection.close.assert_called_once()


if __name__ == "__main__":
    unittest.main()
