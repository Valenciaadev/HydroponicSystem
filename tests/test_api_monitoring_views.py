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
from tests.test_api_catalogs import ACTUATOR
from views import actuator_view as actuators
from views import actuator_info_dialog as actuator_info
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
            QCoreApplication.sendPostedEvents(view, QEvent.DeferredDelete)
        for controller in self.controllers:
            self.wait(lambda: not controller.busy)
            controller.deleteLater()
            QCoreApplication.sendPostedEvents(controller, QEvent.DeferredDelete)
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
        self.f.data['telemetry/summary']['latest'][0]['captured_at'] = '2026-09-01T18:00:00.123456Z'
        self.f.data['telemetry/summary']['latest'].append({
            'sensor_key': 'orp', 'event_uuid': contracts.KEY_UUID,
            'captured_at': '2026-09-01T00:00:00Z', 'value': 300})
        view = self.view('home')
        self.assertEqual(view.card_labels['Nivel pH del agua'][0].text(), '0.00')
        self.assertEqual(view.card_labels['Nivel pH del agua'][1].text(), '01/09/2026')
        self.assertEqual(view.card_labels['Nivel ORP'][1].text(), '31/08/2026')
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
        self.assertIsNone(view.camera_controller.session)

    def test_home_camera_port_reuses_monitoring_identity_and_enables_only_shared_controls(self):
        from services.api_camera_playback import APICameraPlayback
        playback = APICameraPlayback(self.f.session, 'https://relay.example.invalid')
        view = summary.SummaryView(self.parent, api_source=self.f.source, camera_playback=playback)
        self.views.append(view)
        self.controllers.append(view.camera_controller)
        self.assertTrue(view.camera_frame.isEnabled())
        self.assertIs(view.camera_controller.session.session, self.f.source.session)
        with patch.object(view.camera_controller, 'open_login') as login, \
                patch.object(summary.QDialog, 'exec_', return_value=summary.QDialog.Rejected):
            view.show_camera_fullscreen()
            login.assert_not_called()  # Viewing the dialog never collects credentials.
        self.assertIsNone(view.camera_controller._login)

    def test_home_rejects_camera_from_another_human_session_before_building_widgets(self):
        from services.api_camera_playback import APICameraPlayback
        other = contracts.MonitoringSourceTests()
        other.setUp()
        playback = APICameraPlayback(other.session, 'https://relay.example.invalid')
        with self.assertRaises(ValueError):
            summary.SummaryView(self.parent, api_source=self.f.source, camera_playback=playback)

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


class APIActuatorViewTests(unittest.TestCase):
    setUpClass = classmethod(APIMonitoringViewTests.setUpClass.__func__)
    wait = APIMonitoringViewTests.wait
    block = APIMonitoringViewTests.block

    def setUp(self):
        self.f = contracts.MonitoringSourceTests()
        self.f.setUp()
        self.f.data['catalogs/actuators'] = [deepcopy(ACTUATOR)]
        self.parent = QWidget()
        self.parent.show()
        self.parent.get_authenticated_user_id = Mock(side_effect=AssertionError('Core actor forbidden'))
        self.parent.edge_available = Mock(side_effect=AssertionError('Core gateway forbidden'))
        self.parent.edge_status = Mock(side_effect=AssertionError('Core gateway forbidden'))
        self.parent.control_controller = Mock()
        self.views, self.releases, self.threads = [], [], []
        self.patches = ExitStack()
        self.forbidden = [self.patches.enter_context(patch.object(module, name,
                          side_effect=AssertionError('Core I/O forbidden')))
                          for module, name in ((actuators, 'ActuatorRepository'),
                                               (actuators, 'ActuatorCommandService'),
                                               (actuator_info, 'ActuatorRepository'))]
        self.hook = None
        original = self.f.reply
        def reply(method, url, **kwargs):
            self.threads.append(get_ident())
            if self.hook is not None:
                self.hook(method, url)
            return original(method, url, **kwargs)
        self.f.transport.request.side_effect = reply

    def tearDown(self):
        for release in self.releases:
            release.set()
        for view in reversed(self.views):
            view.close()
            for name in ('_reader', '_status_reader', '_catalog_reader'):
                reader = getattr(view, name, None)
                if reader is not None:
                    self.wait(lambda: not reader.running)
            view.deleteLater()
        self.parent.deleteLater()
        self.app.processEvents()
        for operation in self.forbidden:
            operation.assert_not_called()
        self.parent.get_authenticated_user_id.assert_not_called()
        self.parent.edge_available.assert_not_called()
        self.parent.edge_status.assert_not_called()
        self.parent.control_controller.assert_not_called()
        self.patches.close()

    def view(self):
        view = actuators.ActuatorView(self.parent, api_source=self.f.source,
                                       can_control=True, allow_dose_management=True)
        self.views.append(view)
        view.show()
        self.wait(lambda: not view._status_reader.running)
        return view

    def dialog(self, parent=None):
        dialog = actuator_info.ActuatorInfoDialog(parent or self.parent, 'water_pump', api_source=self.f.source)
        self.views.append(dialog)
        dialog.show()
        self.wait(lambda: not dialog._reader.running)
        return dialog

    def tick(self, view):
        view._operational_refresh_timer.timeout.emit()
        self.wait(lambda: not view._status_reader.running)

    def test_reads_are_off_qt_and_share_authenticated_catalog_only(self):
        self.view()
        self.dialog()
        self.assertTrue(self.threads)
        self.assertTrue(all(thread != get_ident() for thread in self.threads))
        calls = self.f.resource_calls()
        self.assertEqual(len(calls), 2)
        self.assertTrue(all(call.args[0] == 'GET' and call.args[1].endswith('/catalogs/actuators')
                            for call in calls))

    def test_optional_branch_is_read_only_even_with_core_controller_and_direct_signals(self):
        view = self.view()
        self.assertFalse(view.can_control)
        self.assertFalse(view.allow_dose_management)
        self.assertIsNone(view.control_controller)
        button = view._toggle_buttons['water_pump']
        self.assertFalse(button.isEnabled())
        button.clicked.emit(False)
        with patch.object(actuators, 'ActuatorManagementDialog') as dose:
            view.open_dose_management('flora_grow_pump')
        dose.assert_not_called()
        self.assertTrue(all(call.args[0] == 'GET' for call in self.f.transport.request.call_args_list))

    def test_desired_reported_unknown_and_no_command_ack_are_distinct(self):
        view = self.view()
        widgets = view._actuator_widgets['water_pump']
        self.assertIn('sin confirmar', widgets['state'].text())
        self.assertIn('Encendido', widgets['state'].toolTip())
        self.assertIn('Desconocida', widgets['availability'].text())
        self.assertTrue(widgets['command'].isHidden())
        self.assertEqual(view.edge_status_banner.property('operationalState'), 'unknown')
        dialog = self.dialog(view)
        self.assertEqual(dialog.desired_state_input.input_field.text(), 'Encendido')
        self.assertEqual(dialog.reported_state_input.input_field.text(), 'Sin confirmar')
        self.assertEqual(dialog.safe_state_input.input_field.text(), 'Apagado')
        self.assertEqual(dialog.type_input.input_field.text(), 'Bomba')

    def test_existing_timer_updates_state_without_rebuilding_unchanged_catalog(self):
        view = self.view()
        button = view._toggle_buttons['water_pump']
        row = self.f.data['catalogs/actuators'][0]
        row['state'].update(desired_state=0, reported_state=1, availability_key='offline')
        self.tick(view)
        self.assertIs(button, view._toggle_buttons['water_pump'])
        self.assertFalse(button.isChecked())
        widgets = view._actuator_widgets['water_pump']
        self.assertIn('Equipo encendido', widgets['state'].text())
        self.assertIn('Fuera de línea', widgets['availability'].text())

    def test_empty_and_inactive_catalog_recovers_on_timer(self):
        self.f.data['catalogs/actuators'][0]['is_active'] = False
        view = self.view()
        self.assertFalse(view._actuator_widgets)
        self.f.data['catalogs/actuators'][0]['is_active'] = True
        self.tick(view)
        self.assertIn('water_pump', view._actuator_widgets)
        self.f.data['catalogs/actuators'] = []
        self.tick(view)
        self.assertFalse(view._actuator_widgets)

    def test_failure_clears_old_evidence_and_recovers_without_manual_refresh(self):
        view = self.view()
        self.f.data['catalogs/actuators'] = [{}]
        self.tick(view)
        self.assertFalse(view._actuator_widgets)
        self.assertEqual(view.edge_status_banner.state_label.text(), 'Estado no disponible')
        self.f.data['catalogs/actuators'] = [deepcopy(ACTUATOR)]
        self.tick(view)
        self.assertIn('water_pump', view._actuator_widgets)

    def test_name_is_plain_text_and_changed_catalog_replaces_old_buttons(self):
        view = self.view()
        button = view._toggle_buttons['water_pump']
        self.f.data['catalogs/actuators'][0]['name'] = '<img src="https://private.invalid">'
        self.tick(view)
        self.assertIsNot(button, view._toggle_buttons['water_pump'])
        self.assertTrue(any(label.text().startswith('<img') and label.textFormat() == Qt.PlainText
                            for label in view.findChildren(QLabel)))

    def test_hidden_view_never_polls_and_show_resumes_automatically(self):
        view = self.view()
        view.hide()
        self.f.transport.request.reset_mock()
        self.tick(view)
        self.f.transport.request.assert_not_called()
        self.assertFalse(view._actuator_widgets)
        view.show()
        self.wait(lambda: not view._status_reader.running)
        self.assertIn('water_pump', view._actuator_widgets)

    def test_late_response_is_discarded_on_logout_or_site_change(self):
        for changed in ('logout', 'site'):
            with self.subTest(changed=changed):
                if changed == 'site':
                    # Fresh session after the previous explicit invalidation.
                    self.f.session.sign_in('api@example.invalid', 'synthetic-password')
                view = self.view()
                entered, release = self.block('/catalogs/actuators')
                view.refresh_operational_status_async()
                self.wait(entered.is_set)
                if changed == 'logout':
                    self.f.session.invalidate()
                else:
                    self.f.client.config = replace(self.f.client.config, site_key='other-site')
                release.set()
                self.wait(lambda: not view._status_reader.running)
                self.assertFalse(view._actuator_widgets)
                self.hook = None
                view.hide()

    def test_no_overlapping_poll_and_hiding_discards_running_read(self):
        view = self.view()
        entered, release = self.block('/catalogs/actuators')
        view.refresh_operational_status_async()
        self.wait(entered.is_set)
        self.f.transport.request.reset_mock()
        view.refresh_operational_status_async()
        view.hide()
        release.set()
        self.wait(lambda: not view._status_reader.running)
        self.assertFalse(view._actuator_widgets)
        self.assertFalse(self.f.resource_calls())

    def test_compatibility_entrypoints_remain_api_only(self):
        view = self.view()
        for operation in (view.populate_actuators, view.refresh_operational_status):
            operation()
            self.wait(lambda: not view._status_reader.running)
        dialog = self.dialog(view)
        dialog.load_actuator_data()
        self.wait(lambda: not dialog._reader.running)
        self.assertEqual(dialog.key_input.input_field.text(), 'water_pump')

    def test_modal_error_recovers_and_live_state_updates_on_parent_timer(self):
        view = self.view()
        dialog = self.dialog(view)
        view._active_dialog = dialog
        dialog._actuator_unavailable(APIError('unavailable'))
        self.f.data['catalogs/actuators'][0]['state']['reported_state'] = 0
        self.tick(view)
        self.wait(lambda: not dialog._reader.running)
        self.assertEqual(dialog.reported_state_input.input_field.text(), 'Apagado')

    def test_transient_catalog_failure_keeps_modal_open_for_automatic_recovery(self):
        view = self.view()
        dialog = self.dialog(view)
        view._active_dialog = dialog
        self.f.data['catalogs/actuators'] = [{}]
        self.tick(view)
        self.wait(lambda: not dialog._reader.running)
        self.assertTrue(dialog.isVisible())
        self.assertEqual(dialog.name_input.input_field.text(), '')
        self.f.data['catalogs/actuators'] = [deepcopy(ACTUATOR)]
        self.tick(view)
        self.wait(lambda: not dialog._reader.running)
        self.assertTrue(dialog.isVisible())
        self.assertEqual(dialog.key_input.input_field.text(), 'water_pump')

    def test_modal_late_response_is_discarded_when_key_or_session_changes(self):
        for changed in ('key', 'session'):
            with self.subTest(changed=changed):
                dialog = self.dialog()
                entered, release = self.block('/catalogs/actuators')
                dialog.load_actuator_data_async()
                self.wait(entered.is_set)
                if changed == 'key':
                    dialog.actuator_key = 'fan'
                else:
                    self.f.session.invalidate()
                release.set()
                self.wait(lambda: not dialog._reader.running)
                self.assertEqual(dialog.key_input.input_field.text(), '')
                self.hook = None

    def test_hidden_modal_discards_running_read_and_never_restarts_itself(self):
        dialog = self.dialog()
        entered, release = self.block('/catalogs/actuators')
        dialog.load_actuator_data_async()
        self.wait(entered.is_set)
        dialog.reject()
        release.set()
        self.wait(lambda: not dialog._reader.running)
        self.assertFalse(dialog.load_actuator_data_async())
        self.assertEqual(dialog.name_input.input_field.text(), '')

    def test_modal_factory_receives_same_source(self):
        view = self.view()
        observed = []
        def opened(dialog):
            observed.append(dialog._api_source)
            return 0
        with patch.object(actuator_info.ActuatorInfoDialog, 'exec_', opened):
            view.show_actuator_info('water_pump')
        self.assertEqual(observed, [self.f.source])

    def test_idle_session_change_clears_page_and_closes_metadata_on_existing_timer(self):
        view = self.view()
        dialog = self.dialog(view)
        view._active_dialog = dialog
        self.f.session.invalidate()
        view._edge_refresh_timer.timeout.emit()
        self.assertFalse(view._actuator_widgets)
        self.assertFalse(dialog.isVisible())
        self.assertEqual(dialog.name_input.input_field.text(), '')

    def test_closed_page_cannot_restart_network(self):
        view = self.view()
        view.close()
        self.f.transport.request.reset_mock()
        view.show()
        self.tick(view)
        self.f.transport.request.assert_not_called()

    def test_revoked_catalog_scope_clears_data_without_fallback_or_write(self):
        view = self.view()
        self.f.identity['scopes'].remove('catalog:read')
        self.f.transport.request.reset_mock()
        self.tick(view)
        self.assertFalse(view._actuator_widgets)
        self.assertFalse(self.f.resource_calls())
        self.assertTrue(all(call.args[0] == 'GET' for call in self.f.transport.request.call_args_list))

    def test_absent_modal_is_not_a_zero_or_reported_off(self):
        self.f.data['catalogs/actuators'] = []
        dialog = self.dialog()
        self.assertEqual(dialog.name_input.input_field.placeholderText(), 'Actuador no disponible')
        self.assertEqual(dialog.reported_state_input.input_field.text(), '')
        self.assertEqual(dialog.safe_state_input.input_field.text(), '')

    def test_presentation_failure_is_bounded_and_retried_on_next_tick(self):
        view = self.view()
        self.f.data['catalogs/actuators'][0]['name'] = 'Nuevo nombre'
        with patch.object(view, 'add_actuator_card', side_effect=RuntimeError('private detail')):
            self.tick(view)
        self.assertFalse(view._actuator_widgets)
        self.assertTrue(any(label.text() == 'No se pudo cargar el catálogo' for label in view.findChildren(QLabel)))
        self.assertFalse(any('private detail' in label.text() for label in view.findChildren(QLabel)))
        self.tick(view)
        self.assertIn('water_pump', view._actuator_widgets)


if __name__ == '__main__':
    unittest.main()
