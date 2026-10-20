"""Optional API view wiring: Qt lifecycle, automatic reads and no Core fallback."""
from contextlib import ExitStack
from copy import deepcopy
from dataclasses import replace
import math
from threading import Event, get_ident
from time import monotonic
import unittest
from unittest.mock import Mock, patch

from PyQt5.QtCore import QCoreApplication, QEvent, Qt, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLabel, QPushButton, QWidget

from controllers.api_crop_selection_controller import APICropSelectionController
from models import database
from services.api_client import APIError
from tests import test_api_monitoring_source as contracts
from views import crop_management_view as crops
from views import sensor_view as sensors
from views import sensor_info_dialog as info
from views import summary_view as summary


class APIMonitoringViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.f = contracts.MonitoringSourceTests()
        self.f.setUp()
        self.f.identity['scopes'].append('cycle:write')
        self.f.identity['role_key'] = 'administrator'
        self.parent = QWidget()
        self.parent.get_authenticated_user_id = Mock(side_effect=AssertionError('Core actor forbidden'))
        self.parent.show()
        self.views, self.controllers, self.releases = [], [], []
        self.patches = ExitStack()
        self.forbidden = []
        for module, names in ((crops, ('get_crops', 'get_sensors_data', 'update_crop_selection')),
                              (sensors, ('get_sensors_catalog', 'MeasurementRepository')),
                              (info, ('get_sensor_info',)), (summary, ('get_crops', 'get_sensors_data')),
                              (database.MEASUREMENT_REPOSITORY, ('get_recent_snapshots', 'get_averages'))):
            for name in names:
                self.forbidden.append(self.patches.enter_context(patch.object(
                    module, name, side_effect=AssertionError('Core read/write forbidden'))))
        self.patches.enter_context(patch.object(summary, 'create_bar_graph', side_effect=lambda **kw: QLabel('Average graph')))
        self.patches.enter_context(patch.object(summary, 'create_line_graph', side_effect=lambda **kw: QLabel('Recent graph')))
        self.original_reply = self.f.reply
        self.threads, self.posts = [], []
        self.hook = None
        self.f.transport.request.side_effect = self.reply

    def reply(self, method, url, **kwargs):
        self.threads.append(get_ident())
        if self.hook is not None:
            self.hook(method, url)
        if url.endswith('/crop-selection'):
            self.assertEqual(method, 'POST')
            self.posts.append(kwargs)
            selected = {**contracts.CYCLE, 'crop_key': kwargs['payload']['crop_key']}
            self.f.data['cycles'] = contracts.page([selected])
            return selected
        return self.original_reply(method, url, **kwargs)

    def tearDown(self):
        for release in self.releases:
            release.set()
        for view in reversed(self.views):
            view.close()
            for name in ('_reader', '_status_reader', '_range_reader', '_selection_writer'):
                reader = getattr(view, name, None)
                if reader is not None:
                    self.wait(lambda: not reader.running)
            view.deleteLater()
        for controller in self.controllers:
            self.wait(lambda: not controller.busy)
            controller.deleteLater()
        self.parent.deleteLater()
        self.app.processEvents()
        for operation in self.forbidden:
            operation.assert_not_called()
        self.parent.get_authenticated_user_id.assert_not_called()
        self.patches.close()

    def wait(self, predicate, timeout=5):
        deadline = monotonic() + timeout
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def view(self, kind):
        cls = {'home': summary.SummaryView, 'sensors': sensors.SensorView, 'crops': crops.CropManagementView}[kind]
        options = {}
        if kind == 'crops':
            controller = APICropSelectionController(self.f.session)
            self.controllers.append(controller)
            options['api_selection_controller'] = controller
        view = cls(self.parent, api_source=self.f.source, **options)
        self.views.append(view)
        view.resize(1100, 750)
        view.show()
        reader = getattr(view, {'home': '_range_reader', 'sensors': '_status_reader', 'crops': '_reader'}[kind])
        self.wait(lambda: not reader.running)
        return view

    def block(self, suffix):
        entered, release = Event(), Event()
        self.releases.append(release)
        def hook(method, url):
            if url.endswith(suffix):
                entered.set()
                if not release.wait(4):
                    raise APIError('unavailable')
        self.hook = hook
        return entered, release

    def test_three_api_views_use_background_network_and_no_core_actor_or_io(self):
        for kind in ('home', 'sensors', 'crops'):
            view = self.view(kind)
            self.assertEqual(getattr(view, '_range_status', getattr(view, '_catalog_status', 'ready')), 'ready')
        self.assertTrue(self.threads)
        self.assertTrue(all(thread != get_ident() for thread in self.threads))

    def test_sensor_values_keep_zero_absence_and_catalog_plain_text(self):
        self.f.data['catalogs/sensors'][0]['name'] = '<b>pH</b>'
        view = self.view('sensors')
        self.assertTrue(any(label.text() == '<b>pH</b>' and label.textFormat() == Qt.PlainText
                            for label in view.findChildren(QLabel)))
        self.assertIn('0', view._sensor_widgets['ph']['reading'].text())
        self.f.data['telemetry/summary']['latest'] = []
        view.refresh_freshness_async()
        self.wait(lambda: not view._status_reader.running)
        self.assertIn('Sin lectura', view._sensor_widgets['ph']['reading'].text())

    def test_empty_sensor_catalog_keeps_polling_and_recovers_without_manual_refresh(self):
        self.f.data['catalogs/sensors'] = []
        view = self.view('sensors')
        self.assertTrue(view._freshness_timer.isActive())
        self.f.data['catalogs/sensors'] = [deepcopy(contracts.SENSOR)]
        view._freshness_timer.timeout.emit()
        self.wait(lambda: not view._status_reader.running)
        self.assertIn('ph', view._sensor_widgets)

    def test_sensor_network_failure_recovers_on_existing_timer(self):
        self.f.data['telemetry/summary'] = {}
        view = self.view('sensors')
        self.assertTrue(view._retry_catalog)
        self.f.data['telemetry/summary'] = deepcopy(contracts.SUMMARY)
        view._freshness_timer.timeout.emit()
        self.wait(lambda: not view._status_reader.running)
        self.assertFalse(view._retry_catalog)
        self.assertIn('ph', view._sensor_widgets)

    def test_sensor_modal_uses_api_and_parent_timer_recovers_metadata_error(self):
        view = self.view('sensors')
        dialog = info.SensorInfoDialog(view, 'ph', api_source=self.f.source)
        self.views.append(dialog)
        view._active_dialog = dialog
        dialog.show()
        self.wait(lambda: not dialog._reader.running)
        self.assertEqual(dialog.key_input.input_field.text(), 'ph')
        dialog._sensor_unavailable(APIError('unavailable'))
        view._freshness_timer.timeout.emit()
        self.wait(lambda: not dialog._reader.running and not view._status_reader.running)
        self.assertEqual(dialog._metadata_status, 'ready')

    def test_api_sensor_compatibility_entrypoints_never_read_core(self):
        view = self.view('sensors')
        for operation in (view.populate_sensors, view.refresh_freshness):
            operation()
            self.wait(lambda: not view._status_reader.running)
        dialog = info.SensorInfoDialog(view, 'ph', api_source=self.f.source)
        self.views.append(dialog)
        self.wait(lambda: not dialog._reader.running)
        dialog.load_sensor_data()
        self.wait(lambda: not dialog._reader.running)

    def test_sensor_late_response_is_discarded_on_logout(self):
        view = self.view('sensors')
        entered, release = self.block('/telemetry/summary')
        view.refresh_freshness_async()
        self.wait(entered.is_set)
        self.f.session.invalidate()
        release.set()
        self.wait(lambda: not view._status_reader.running)
        self.assertFalse(view._sensor_widgets)

    def test_sensor_hidden_view_does_not_poll(self):
        view = self.view('sensors')
        view.hide()
        self.f.transport.request.reset_mock()
        view._freshness_timer.timeout.emit()
        self.f.transport.request.assert_not_called()

    def test_home_values_have_per_sensor_capture_times_and_gauge_zero(self):
        self.f.data['telemetry/summary']['latest'].append({
            'sensor_key': 'orp', 'event_uuid': contracts.KEY_UUID,
            'captured_at': '2026-09-01T00:00:00Z', 'value': 300})
        view = self.view('home')
        self.assertIn('0.00 pH', view.card_labels['Nivel pH del agua'][0].text())
        self.assertEqual(view.card_labels['Nivel ORP'][1].text(), '2026-09-01T00:00:00Z')
        self.assertNotEqual(view.card_labels['Nivel ORP'][1].text(), view.card_labels['Nivel pH del agua'][1].text())
        self.assertTrue(view.gauges['PH Agua'].valid)
        self.assertFalse(view.gauges['Temp. Agua'].valid)

    def test_home_timer_updates_selection_values_and_graphs_automatically(self):
        view = self.view('home')
        self.f.data['telemetry/summary']['latest'][0]['value'] = 6
        self.f.data['catalogs/crops'][0]['name'] = 'Lechuga nueva'
        view.freshness_timer.timeout.emit()
        self.wait(lambda: not view._range_reader.running)
        self.assertIn('6.00', view.card_labels['Nivel pH del agua'][0].text())
        self.assertIn('Lechuga nueva', view.tooltips_dict['Nivel pH del agua'])

    def test_home_ignores_core_signal_and_blocks_second_camera_login(self):
        view = self.view('home')
        view.receive_sensor_data({'ph': 99, 'timestamp': 'private'})
        self.assertEqual(view.sensor_data['ph'], 0)
        with patch.object(view.camera_controller, 'open_login') as login:
            view.show_camera_fullscreen()
            login.assert_not_called()
        self.assertFalse(view.camera_frame.isEnabled())

    def test_home_failure_clears_old_values_and_timer_recovers(self):
        view = self.view('home')
        self.f.data['telemetry/summary'] = {}
        view.freshness_timer.timeout.emit()
        self.wait(lambda: not view._range_reader.running)
        self.assertEqual(view._range_status, 'error')
        self.assertEqual(view.card_labels['Nivel pH del agua'][0].text(), '—')
        self.assertIn('No se pudieron consultar', view._graph_panels[0].message_label.text())
        self.f.data['telemetry/summary'] = deepcopy(contracts.SUMMARY)
        view.freshness_timer.timeout.emit()
        self.wait(lambda: not view._range_reader.running)
        self.assertEqual(view._range_status, 'ready')

    def test_home_hide_clears_private_snapshot_and_no_further_network(self):
        view = self.view('home')
        view.hide()
        self.assertFalse(view._api_latest)
        self.f.transport.request.reset_mock()
        view.freshness_timer.timeout.emit()
        self.f.transport.request.assert_not_called()

    def test_home_site_change_drops_late_delivery(self):
        view = self.view('home')
        entered, release = self.block('/telemetry/summary')
        view.refresh_ranges_async()
        self.wait(entered.is_set)
        self.f.client.config = replace(contracts.CONFIG, site_key='other')
        release.set()
        self.wait(lambda: not view._range_reader.running)
        self.assertFalse(view._api_latest)
        self.assertFalse(view.ideal_ranges)

    def test_crops_use_key_badges_and_do_not_display_missing_ranges_as_zero(self):
        self.f.data['catalogs/crops/lettuce/sensor-ranges'] = []
        view = self.view('crops')
        self.assertIn('lettuce', view.details_frames)
        self.assertEqual(view._loaded_crops, [{'key': 'lettuce', 'name': 'Lechuga', 'selected': True}])
        self.assertIn('Sin rango configurado', [label.text() for label in view.findChildren(QLabel, 'range_values')])

    def test_crops_poll_reconciles_other_client_selection_preserving_expansion(self):
        view = self.view('crops')
        view.toggle_details('lettuce')
        self.f.data['cycles'] = contracts.page([])
        view._auto_refresh_timer.timeout.emit()
        self.wait(lambda: not view._reader.running)
        self.assertFalse(view._loaded_crops[0]['selected'])
        self.assertEqual(view.current_expanded, 'lettuce')

    def test_crops_error_recovers_automatically(self):
        view = self.view('crops')
        self.f.data['catalogs/crops/lettuce/sensor-ranges'] = [{}]
        view._auto_refresh_timer.timeout.emit()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(view._catalog_status, 'error')
        self.f.data['catalogs/crops/lettuce/sensor-ranges'] = [deepcopy(contracts.RANGE)]
        view._auto_refresh_timer.timeout.emit()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(view._catalog_status, 'ready')

    def test_crops_single_api_post_reconciles_and_emits_key_not_core_id(self):
        view = self.view('crops')
        events, core_events = [], []
        view.api_crop_changed.connect(events.append)
        view.crop_changed.connect(core_events.append)
        self.assertTrue(view.handle_crop_selection('lettuce'))
        self.wait(lambda: not view._api_selection.busy and not view._reader.running)
        self.assertEqual(len(self.posts), 1)
        self.assertEqual(events, ['lettuce'])
        self.assertEqual(core_events, [])

    def test_crops_busy_double_click_never_repeats_write(self):
        view = self.view('crops')
        entered, release = self.block('/crop-selection')
        self.assertTrue(view.handle_crop_selection('lettuce'))
        self.wait(entered.is_set)
        self.assertFalse(view.handle_crop_selection('lettuce'))
        self.assertFalse(view.select_crop_button.isEnabled())
        release.set()
        self.wait(lambda: not view._api_selection.busy and not view._reader.running)
        self.assertEqual(len(self.posts), 1)

    def test_crops_hidden_page_does_not_abort_or_replay_accepted_post(self):
        view = self.view('crops')
        entered, release = self.block('/crop-selection')
        view.handle_crop_selection('lettuce')
        self.wait(entered.is_set)
        view.hide()
        release.set()
        self.wait(lambda: not view._api_selection.busy)
        self.assertEqual(len(self.posts), 1)
        self.assertFalse(view.selection_notice.isVisible())
        self.assertIsNotNone(self.f.session.principal)

    def test_numeric_crop_id_cannot_reach_core_from_api_compatibility_entrypoint(self):
        view = self.view('crops')
        self.assertFalse(view.finalize_db_update(7))
        self.assertEqual(self.posts, [])

    def test_charts_accept_supplied_api_data_without_db_and_missing_average_is_not_zero(self):
        canvas = database.create_bar_graph(averages={'ph': 0})
        self.assertEqual(canvas.figure.axes[0].patches[0].get_height(), 0)
        self.assertTrue(math.isnan(canvas.figure.axes[0].patches[1].get_height()))
        self.assertEqual(len(canvas.figure.axes[0].texts), 1)
        canvas.deleteLater()
        widget = database.create_line_graph(rows=[])
        self.assertIsInstance(widget, QLabel)
        widget.deleteLater()

    def test_home_waiting_for_api_keeps_qt_responsive_and_timer_never_overlaps_reads(self):
        view = self.view('home')
        entered, release = self.block('/telemetry/summary')
        view.freshness_timer.timeout.emit()
        self.wait(entered.is_set)
        calls = len(self.f.resource_calls())
        pulse = []
        QTimer.singleShot(0, lambda: pulse.append(True))
        self.wait(lambda: pulse)
        for _ in range(5):
            view.freshness_timer.timeout.emit()
        self.assertEqual(len(self.f.resource_calls()), calls)
        release.set()
        self.wait(lambda: not view._range_reader.running)

    def test_home_does_not_recreate_identical_graphs_but_still_requeries_api(self):
        view = self.view('home')
        old_panels = view._graph_panels
        self.f.transport.request.reset_mock()
        view.freshness_timer.timeout.emit()
        self.wait(lambda: not view._range_reader.running)
        self.assertEqual(view._graph_panels, old_panels)
        self.assertTrue(self.f.resource_calls())

    def test_home_empty_latest_clears_prior_measurements_and_gauges(self):
        view = self.view('home')
        self.f.data['telemetry/summary']['latest'] = []
        view.freshness_timer.timeout.emit()
        self.wait(lambda: not view._range_reader.running)
        self.assertFalse(view.gauges['PH Agua'].valid)
        self.assertEqual(view.card_labels['Nivel pH del agua'][0].text(), '—')

    def test_crops_selector_reads_api_and_uses_key_based_buttons(self):
        view = self.view('crops')
        def execute(dialog):
            self.wait(lambda: not dialog._crop_reader.running)
            buttons = [button for button in dialog.findChildren(QPushButton) if button.text() == 'Lechuga']
            self.assertEqual(len(buttons), 1)
            return 0
        with patch.object(crops.QDialog, 'exec_', execute):
            view.show_crop_selection_dialog()

    def test_crops_without_api_writer_are_read_only_not_a_core_fallback(self):
        view = crops.CropManagementView(self.parent, api_source=self.f.source)
        self.views.append(view)
        view.show()
        self.wait(lambda: not view._reader.running)
        self.assertFalse(view.select_crop_button.isEnabled())
        self.assertFalse(view.handle_crop_selection('lettuce'))
        self.assertEqual(self.posts, [])

    def test_crops_operator_cannot_write_even_if_handler_called_directly(self):
        self.f.identity['role_key'] = 'operator'
        view = self.view('crops')
        self.assertFalse(view.select_crop_button.isEnabled())
        view.handle_crop_selection('lettuce')
        self.wait(lambda: not view._api_selection.busy)
        self.assertEqual(self.posts, [])

    def test_destroyed_crop_page_cannot_abort_or_replay_process_owned_write(self):
        view = self.view('crops')
        controller = view._api_selection
        entered, release = self.block('/crop-selection')
        view.handle_crop_selection('lettuce')
        self.wait(entered.is_set)
        view.close()
        self.views.remove(view)
        view.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        release.set()
        self.wait(lambda: not controller.busy)
        self.assertEqual(len(self.posts), 1)
        self.assertIsNotNone(self.f.session.principal)

    def test_uncertain_crop_post_is_not_retried_or_reported_as_confirmed(self):
        view = self.view('crops')
        original = self.reply
        def lost_response(method, url, **kwargs):
            if url.endswith('/crop-selection'):
                self.posts.append(kwargs)
                raise APIError('unavailable')
            return original(method, url, **kwargs)
        self.f.transport.request.side_effect = lost_response
        view.handle_crop_selection('lettuce')
        self.wait(lambda: not view._api_selection.busy and not view._reader.running)
        self.assertEqual(len(self.posts), 1)
        self.assertIn('No se pudo confirmar', view.selection_notice.text())
        self.assertEqual(view._catalog_status, 'ready')

    def test_sensor_modal_rejects_late_metadata_from_previous_session(self):
        view = self.view('sensors')
        entered, release = self.block('/catalogs/sensors')
        dialog = info.SensorInfoDialog(view, 'ph', api_source=self.f.source)
        self.views.append(dialog)
        dialog.show()
        self.wait(entered.is_set)
        self.f.session.invalidate()
        release.set()
        self.wait(lambda: not dialog._reader.running)
        self.assertEqual(dialog.name_input.input_field.text(), '')

    def test_queued_view_reads_capture_generation_and_not_a_qwidget(self):
        for kind, reader_name, method_name in (
                ('home', '_range_reader', 'refresh_ranges_async'),
                ('sensors', '_status_reader', 'refresh_sensors_async'),
                ('crops', '_reader', 'load_crops_async')):
            view = self.view(kind)
            with patch.object(getattr(view, reader_name), 'start', return_value=True) as start:
                getattr(view, method_name)()
            operation = start.call_args.args[0]
            captured = [cell.cell_contents for cell in operation.__closure__]
            self.assertFalse(any(isinstance(value, QWidget) for value in captured))
            ticket = self.f.session.invalidate()
            self.f.transport.request.reset_mock()
            with self.assertRaises(APIError):
                operation()
            self.f.transport.request.assert_not_called()
            self.f.session.sign_in('api@example.invalid', 'synthetic-password')
            view.close()

    def test_api_selection_signal_refreshes_home_from_server_on_same_session(self):
        home, crop_view = self.view('home'), self.view('crops')
        crop_view.api_crop_changed.connect(home.on_api_crop_changed)
        self.f.data['catalogs/crops/lettuce/sensor-ranges'] = [{**contracts.RANGE, 'min_value': 4}]
        crop_view.handle_crop_selection('lettuce')
        self.wait(lambda: not crop_view._api_selection.busy and not crop_view._reader.running and not home._range_reader.running)
        self.assertEqual(home.ideal_ranges['Nivel pH del agua'], (4, 6.5))

    def test_home_retries_failed_graph_render_with_unchanged_api_data(self):
        view = self.view('home')
        failed = QLabel('Render error')
        failed.setProperty('presentationFailed', True)
        view._api_graph_data = None
        with patch.object(summary, 'create_bar_graph', side_effect=[failed, QLabel('Graph recovered')]) as builder:
            view.freshness_timer.timeout.emit()
            self.wait(lambda: not view._range_reader.running)
            self.assertIn('reintentará automáticamente', view._graph_panels[0].message_label.text())
            view.freshness_timer.timeout.emit()
            self.wait(lambda: not view._range_reader.running)
            self.assertEqual(builder.call_count, 2)
        self.assertNotEqual(view._api_graph_data, ('render-error',))


if __name__ == '__main__':
    unittest.main()
