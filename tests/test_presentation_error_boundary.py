"""ERR-02: failed presentation reads never expose database diagnostics."""
import io
import os
import unittest
from contextlib import ExitStack, redirect_stderr, redirect_stdout
from datetime import datetime, timedelta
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
from views.sensor_view import SensorView
from views.sensor_info_dialog import SensorInfoDialog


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
                                       (database.MEASUREMENT_REPOSITORY, "stream_history_rows")):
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
        with patch.object(database.MEASUREMENT_REPOSITORY, "stream_history_rows", side_effect=RuntimeError(DIAGNOSTIC)), \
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

    def chart_rows(self):
        row = {key: 0 for key in database._MEASUREMENT_KEYS}
        row["water_temperature"] = None
        row["captured_at"] = datetime(2026, 10, 11, 12)
        older = dict(row, captured_at=row["captured_at"] - timedelta(minutes=1), ph=6.2)
        return [row, older]

    def assert_chart_failure(self, builder):
        output = io.StringIO()
        with self.assertLogs("hydrobox", level="ERROR") as logs, \
             redirect_stdout(output), redirect_stderr(output):
            widget = builder()
        self.addCleanup(widget.deleteLater)
        self.assertIsInstance(widget, QLabel)
        self.assertTrue(widget.property("presentationFailed"))
        panel = SummaryView._build_graph_panel(widget, "Mediciones")
        self.addCleanup(panel.deleteLater)
        self.assertIn("No se pudo cargar", panel.message_label.text())
        self.assertIn("Vuelve a abrir la aplicación", panel.message_label.text())
        self.assertNotIn("reciba mediciones", panel.message_label.text())
        self.assert_private_absent(widget.text(), panel.message_label.text(), logs.output, output.getvalue())

    def test_initial_chart_repository_errors_are_not_empty_or_private(self):
        for builder, method in ((database.create_bar_graph, "get_averages"),
                                (database.create_line_graph, "get_recent_snapshots")):
            with self.subTest(chart=builder.__name__), \
                 patch.object(database.MEASUREMENT_REPOSITORY, method, side_effect=RuntimeError(DIAGNOSTIC)):
                self.assert_chart_failure(builder)

    def test_initial_chart_bad_numeric_data_is_bounded(self):
        row = dict(self.chart_rows()[0], ph=DIAGNOSTIC)
        with patch.object(database.MEASUREMENT_REPOSITORY, "get_averages", return_value=row):
            self.assert_chart_failure(database.create_bar_graph)
        with patch.object(database.MEASUREMENT_REPOSITORY, "get_recent_snapshots", return_value=[row]):
            self.assert_chart_failure(database.create_line_graph)

    def test_initial_chart_bad_timestamp_is_bounded(self):
        row = dict(self.chart_rows()[0], captured_at=DIAGNOSTIC)
        with patch.object(database.MEASUREMENT_REPOSITORY, "get_recent_snapshots", return_value=[row]):
            self.assert_chart_failure(database.create_line_graph)

    def test_initial_chart_partial_plot_failures_are_bounded_without_global_figures(self):
        from matplotlib import pyplot
        managers = pyplot.get_fignums()
        for builder in (database.create_bar_graph, database.create_line_graph):
            with self.subTest(chart=builder.__name__), \
                 patch.object(database.MEASUREMENT_REPOSITORY, "get_averages", return_value=self.chart_rows()[0]), \
                 patch.object(database.MEASUREMENT_REPOSITORY, "get_recent_snapshots", return_value=self.chart_rows()), \
                 patch.object(database.Figure, "tight_layout", side_effect=RuntimeError(DIAGNOSTIC)):
                self.assert_chart_failure(builder)
            self.assertEqual(pyplot.get_fignums(), managers)

    def test_initial_canvas_render_failure_is_bounded_without_partial_widget(self):
        for builder in (database.create_bar_graph, database.create_line_graph):
            with self.subTest(chart=builder.__name__), \
                 patch.object(database.MEASUREMENT_REPOSITORY, "get_averages", return_value=self.chart_rows()[0]), \
                 patch.object(database.MEASUREMENT_REPOSITORY, "get_recent_snapshots", return_value=self.chart_rows()), \
                 patch.object(database.FigureCanvas, "draw", side_effect=RuntimeError(DIAGNOSTIC)), \
                 patch.object(database.FigureCanvas, "deleteLater") as dispose:
                self.assert_chart_failure(builder)
                dispose.assert_called_once()

    def test_initial_chart_empty_remains_normal_and_not_failure(self):
        for value in (None, {key: None for key in database._MEASUREMENT_KEYS}):
            with patch.object(database.MEASUREMENT_REPOSITORY, "get_averages", return_value=value), \
                 patch("models.database.log_event") as log:
                widget = database.create_bar_graph()
                self.addCleanup(widget.deleteLater)
                self.assertFalse(widget.property("presentationFailed"))
                log.assert_not_called()
        with patch.object(database.MEASUREMENT_REPOSITORY, "get_recent_snapshots", return_value=[]):
            widget = database.create_line_graph()
        self.addCleanup(widget.deleteLater)
        self.assertFalse(widget.property("presentationFailed"))
        panel = SummaryView._build_graph_panel(widget, "Mediciones")
        self.addCleanup(panel.deleteLater)
        self.assertIn("reciba mediciones", panel.message_label.text())

    def test_successful_initial_charts_keep_values_chronology_and_no_global_figures(self):
        from matplotlib import pyplot
        managers = pyplot.get_fignums()
        with patch.object(database.MEASUREMENT_REPOSITORY, "get_averages", return_value=self.chart_rows()[0]), \
             patch.object(database.MEASUREMENT_REPOSITORY, "get_recent_snapshots", return_value=self.chart_rows()) as read:
            bar = database.create_bar_graph()
            line = database.create_line_graph()
        self.addCleanup(bar.deleteLater)
        self.addCleanup(line.deleteLater)
        self.assertIsInstance(bar, database.FigureCanvas)
        self.assertIsInstance(line, database.FigureCanvas)
        self.assertEqual([patch.get_height() for patch in bar.figure.axes[0].patches], [0] * 6)
        self.assertEqual(list(line.figure.axes[0].lines[0].get_ydata()), [6.2, 0])
        self.assertEqual(list(line.figure.axes[0].lines[2].get_ydata()), [None, None])
        dates = [database._utc_naive_to_local(row["captured_at"]).strftime("%d/%m %H:%M")
                 for row in reversed(self.chart_rows())]
        self.assertEqual(list(line.figure.axes[0].lines[0].get_xdata()), dates)
        read.assert_called_once_with(limit=10)
        self.assertEqual(pyplot.get_fignums(), managers)

    def test_real_summary_chart_repository_failure_stays_visible(self):
        from views.ui_components import EmptyStateCard
        output = io.StringIO()
        with patch.object(database.MEASUREMENT_REPOSITORY, "get_averages", side_effect=RuntimeError(DIAGNOSTIC)), \
             patch.object(database.MEASUREMENT_REPOSITORY, "get_recent_snapshots", side_effect=RuntimeError(DIAGNOSTIC)), \
             patch("views.summary_view.get_crops", return_value=[]), \
             patch.object(SummaryView, "create_circular_gauge", side_effect=lambda title: QLabel(title)), \
             self.assertLogs("hydrobox", level="ERROR") as logs, redirect_stdout(output):
            view = SummaryView(None)
        self.addCleanup(view.deleteLater)
        messages = [card.message_label.text() for card in view.findChildren(EmptyStateCard)]
        self.assertEqual(len(messages), 2)
        self.assertTrue(all("No se pudo cargar" in message for message in messages))
        self.assertTrue(all("reciba mediciones" not in message for message in messages))
        self.assert_private_absent(messages, logs.output, output.getvalue())

    def sensor_row(self):
        return {"sensor_id": 1, "sensor_key": "ph", "name": "pH del agua",
                "unit_symbol": "pH", "description": "Información", "display_order": 1, "is_active": 1}

    def make_sensor_view(self):
        repository = Mock()
        repository.get_latest_readings.return_value = {}
        view = SensorView(None, measurement_repository=repository)
        self.addCleanup(view.deleteLater)
        return view

    def make_crop_view(self, crops=None):
        with patch("views.crop_management_view.get_crops", return_value=crops if crops is not None else [CROP]), \
             patch("views.crop_management_view.get_sensors_data", return_value=[]):
            view = CropManagementView(None)
        self.addCleanup(view.deleteLater)
        return view

    def test_sensor_adapters_keep_defaults_but_opt_in_to_safe_errors(self):
        output = io.StringIO()
        with patch.object(database.SENSOR_REPOSITORY, "list_sensors", side_effect=RuntimeError(DIAGNOSTIC)), \
             patch.object(database.SENSOR_REPOSITORY, "get_sensor_by_key", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs("hydrobox", level="ERROR") as logs, redirect_stdout(output):
            self.assertEqual(database.get_sensors_catalog(), [])
            self.assertIsNone(database.get_sensor_info("ph"))
            for reader, args in ((database.get_sensors_catalog, ()), (database.get_sensor_info, ("ph",))):
                with self.assertRaises(database.DesktopReadError) as caught:
                    reader(*args, strict=True)
                self.assertTrue(caught.exception.__suppress_context__)
                self.assert_private_absent(str(caught.exception))
        self.assert_private_absent(logs.output, output.getvalue())

    def test_real_sensor_catalog_failure_clears_stale_cards_and_recovers_without_duplicates(self):
        with patch.object(database.SENSOR_REPOSITORY, "list_sensors", return_value=[self.sensor_row()]):
            view = self.make_sensor_view()
        self.assertEqual(set(view._sensor_widgets), {"ph"})
        output = io.StringIO()
        with patch.object(database.SENSOR_REPOSITORY, "list_sensors", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs("hydrobox", level="ERROR") as logs, redirect_stdout(output):
            view.populate_sensors()
        self.assertEqual(view._sensor_widgets, {})
        self.assertEqual(view._sensor_units, {})
        state = view.sensor_list_layout.itemAt(0).widget()
        self.assertEqual(state.title_label.text(), "No se pudo cargar el catálogo")
        self.assert_private_absent(logs.output, output.getvalue(), state.message_label.text())
        with patch.object(database.SENSOR_REPOSITORY, "list_sensors", return_value=[]):
            view.populate_sensors()
        self.assertEqual(view.sensor_list_layout.itemAt(0).widget().title_label.text(), "No hay sensores disponibles")
        with patch.object(database.SENSOR_REPOSITORY, "list_sensors", return_value=[self.sensor_row()]):
            view.populate_sensors()
            view.populate_sensors()
        self.assertEqual(view.sensor_list_layout.count(), 1)
        self.assertEqual(set(view._sensor_widgets), {"ph"})

    def test_sensor_info_sync_failure_and_absence_are_distinct_and_clear_fields(self):
        output = io.StringIO()
        with patch.object(database.SENSOR_REPOSITORY, "get_sensor_by_key", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs("hydrobox", level="ERROR") as logs, redirect_stdout(output):
            dialog = SensorInfoDialog(None, "ph")
        self.addCleanup(dialog.deleteLater)
        self.assertEqual(dialog.name_input.input_field.placeholderText(), "No fue posible cargar los datos")
        self.assert_private_absent(logs.output, output.getvalue())
        with patch.object(database.SENSOR_REPOSITORY, "get_sensor_by_key", return_value=self.sensor_row()):
            dialog.load_sensor_data()
        self.assertEqual(dialog.name_input.input_field.text(), "pH del agua")
        self.assertEqual(dialog.status_input.input_field.text(), "Activo")
        with patch.object(database.SENSOR_REPOSITORY, "get_sensor_by_key", return_value=None):
            dialog.load_sensor_data()
        self.assertEqual(dialog.name_input.input_field.placeholderText(), "Sensor no disponible")
        for name in ("name_input", "key_input", "unit_input", "description_input", "status_input"):
            self.assertEqual(getattr(dialog, name).input_field.text(), "")

    def test_sensor_info_deferred_failure_uses_real_queued_delivery(self):
        import time
        from PyQt5.QtTest import QTest
        output = io.StringIO()
        with patch.object(database.SENSOR_REPOSITORY, "get_sensor_by_key", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs("hydrobox", level="ERROR") as logs, redirect_stdout(output):
            dialog = SensorInfoDialog(None, "ph", defer_load=True)
            self.addCleanup(dialog.deleteLater)
            deadline = time.monotonic() + 3
            while dialog._reader.running and time.monotonic() < deadline:
                QTest.qWait(10)
            self.assertFalse(dialog._reader.running)
        self.assertEqual(dialog.name_input.input_field.placeholderText(), "No fue posible cargar los datos")
        self.assert_private_absent(logs.output, output.getvalue())

    def test_sensor_info_partial_metadata_failure_clears_every_field(self):
        dialog = SensorInfoDialog(None)
        self.addCleanup(dialog.deleteLater)
        output = io.StringIO()
        with self.assertLogs("hydrobox", level="ERROR") as logs, redirect_stdout(output):
            dialog._apply_sensor_data({"name": "Nombre", "key": "ph", "unit": "pH", "description": object()})
        for name in ("name_input", "key_input", "unit_input", "description_input", "status_input"):
            self.assertEqual(getattr(dialog, name).input_field.text(), "")
        self.assertEqual(dialog.name_input.input_field.placeholderText(), "No fue posible cargar los datos")
        self.assert_private_absent(logs.output, output.getvalue())

    def test_sensor_info_window_failure_never_displays_private_exception(self):
        with patch.object(database.SENSOR_REPOSITORY, "list_sensors", return_value=[]):
            view = self.make_sensor_view()
        with patch("views.sensor_view.SensorInfoDialog", side_effect=RuntimeError(DIAGNOSTIC)), \
             patch("views.sensor_view.exec_message_box") as message, \
             self.assertLogs("hydrobox", level="ERROR") as logs:
            view.show_sensor_info("ph")
        self.assertIsNone(view._active_dialog)
        self.assertIn("Vuelve a intentarlo", message.call_args.args[2])
        self.assert_private_absent(logs.output, message.call_args)

    def test_crop_catalog_failure_is_not_empty_and_discards_stale_selection(self):
        view = self.make_crop_view()
        self.assertEqual(set(view.details_frames), {7})
        output = io.StringIO()
        with patch.object(database.CROP_REPOSITORY, "list_crops", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs("hydrobox", level="ERROR") as logs, redirect_stdout(output):
            view.load_crops()
            view.update_button_text()
        self.assertIsNone(view._loaded_crops)
        self.assertEqual(view.details_frames, {})
        self.assertEqual(view.arrow_buttons, {})
        self.assertEqual(view.select_crop_button.text(), "Cultivos no disponibles")
        self.assertEqual(view.crops_layout.itemAt(0).widget().title_label.text(), "No se pudo cargar el catálogo")
        self.assert_private_absent(logs.output, output.getvalue())
        with patch.object(database.CROP_REPOSITORY, "list_crops", return_value=[]):
            view.load_crops()
        self.assertEqual(view._loaded_crops, [])
        self.assertEqual(view.crops_layout.itemAt(0).widget().title_label.text(), "No hay cultivos disponibles")

    def test_crop_selector_failure_can_retry_without_mutation_or_duplicate_spacers(self):
        view = self.make_crop_view()
        with patch("views.crop_management_view.QDialog.exec_", return_value=0), \
             patch.object(database.CROP_REPOSITORY, "list_crops", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs("hydrobox", level="ERROR") as logs:
            view.show_crop_selection_dialog()
        self.addCleanup(view.dialog.deleteLater)
        self.assertEqual(view.scroll_layout_dialog.itemAt(0).widget().title_label.text(), "No se pudo cargar el catálogo")
        with patch("views.crop_management_view.get_crops", return_value=[CROP]), \
             patch("views.crop_management_view.update_crop_selection") as write:
            view.load_crop_buttons()
            view.load_crop_buttons()
        self.assertEqual(view.scroll_layout_dialog.count(), 2)
        write.assert_not_called()
        self.assert_private_absent(logs.output)

    def test_crop_button_text_uses_the_loaded_snapshot_without_extra_query(self):
        with patch("views.crop_management_view.get_crops", return_value=[CROP]) as read, \
             patch("views.crop_management_view.get_sensors_data", return_value=[]):
            view = CropManagementView(None)
            self.addCleanup(view.deleteLater)
            view.update_button_text()
            view.update_button_text()
        read.assert_called_once_with(strict=True)
        self.assertEqual(view.select_crop_button.text(), "Cambiar de cultivo")

    def test_crop_mutation_bool_contract_preserved_with_bounded_failure(self):
        output = io.StringIO()
        with patch.object(database.CROP_REPOSITORY, "select_crop", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs("hydrobox", level="ERROR") as logs, redirect_stdout(output):
            self.assertFalse(database.update_crop_selection(8))
        self.assert_private_absent(logs.output, output.getvalue())
        with patch.object(database.CROP_REPOSITORY, "select_crop", return_value={"crop_id": 8}) as write:
            self.assertTrue(database.update_crop_selection(8))
        write.assert_called_once_with(crop_id=8, source="desktop")

    def test_unconfirmed_crop_change_does_not_mark_selected_emit_or_retry(self):
        from PyQt5.QtTest import QSignalSpy
        crops = [CROP, {"id": 8, "name": "Espinaca", "selected": False}]
        view = self.make_crop_view(crops)
        spy = QSignalSpy(view.crop_changed)
        with patch("views.crop_management_view.QTimer.singleShot") as queue, \
             patch.object(view, "update_ui_for_selection") as optimistic:
            view.handle_crop_selection(8)
            view.handle_crop_selection(8)
        queue.assert_called_once()
        optimistic.assert_not_called()
        self.assertFalse(view.select_crop_button.isEnabled())
        self.assertEqual(view.select_crop_button.text(), "Guardando…")
        self.assertEqual(view._loaded_crops, crops)
        output = io.StringIO()
        with patch.object(database.CROP_REPOSITORY, "select_crop", side_effect=RuntimeError(DIAGNOSTIC)) as write, \
             patch("views.crop_management_view.get_crops", return_value=crops), \
             patch("views.crop_management_view.get_sensors_data", return_value=[]), \
             self.assertLogs("hydrobox", level="ERROR") as logs, redirect_stdout(output):
            queue.call_args.args[1]()
        write.assert_called_once()
        self.assertEqual(len(spy), 0)
        self.assertTrue(view.select_crop_button.isEnabled())
        self.assertFalse(view._selection_pending)
        self.assertIn("No se pudo confirmar", view.selection_notice.text())
        self.assert_private_absent(logs.output, output.getvalue(), view.selection_notice.text())

    def test_confirmed_crop_change_emits_only_after_write_and_reloads_selection(self):
        from PyQt5.QtTest import QSignalSpy
        view = self.make_crop_view()
        spy = QSignalSpy(view.crop_changed)
        selected = [{"id": 8, "name": "Espinaca", "selected": True}]
        def write(crop_id):
            self.assertEqual(crop_id, 8)
            self.assertEqual(len(spy), 0)
            return True
        with patch("views.crop_management_view.update_crop_selection", side_effect=write), \
             patch("views.crop_management_view.get_crops", return_value=selected), \
             patch("views.crop_management_view.get_sensors_data", return_value=[]):
            view.finalize_db_update(8)
        self.assertEqual(list(spy), [[8]])
        self.assertEqual(view._loaded_crops, selected)
        self.assertTrue(view.selection_notice.isHidden())
        self.assertTrue(view.select_crop_button.isEnabled())

    def test_confirmed_write_failed_refresh_does_not_claim_rollback(self):
        from PyQt5.QtTest import QSignalSpy
        view = self.make_crop_view()
        spy = QSignalSpy(view.crop_changed)
        with patch("views.crop_management_view.update_crop_selection", return_value=True), \
             patch.object(database.CROP_REPOSITORY, "list_crops", side_effect=RuntimeError(DIAGNOSTIC)), \
             self.assertLogs("hydrobox", level="ERROR") as logs:
            view.finalize_db_update(8)
        self.assertEqual(list(spy), [[8]])
        self.assertIsNone(view._loaded_crops)
        self.assertIn("se guardó", view.selection_notice.text())
        self.assertNotIn("revert", view.selection_notice.text())
        self.assertTrue(view.select_crop_button.isEnabled())
        self.assert_private_absent(logs.output, view.selection_notice.text())


if __name__ == "__main__":
    unittest.main()
