"""Home's API composition uses one identity and never reaches Core fallbacks."""
from contextlib import ExitStack
from copy import deepcopy
from dataclasses import replace
from threading import Event, get_ident
from time import monotonic
import unittest
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, QTimer
from PyQt5.QtGui import QCloseEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLabel, QWidget

from controllers.history_pdf_controller import HistoryPDFController
from controllers.control_controller import ControlController
from services.api_camera_playback import APICameraPlayback
from services.api_client import APIError
from tests.test_api_accounts import ACCOUNT
from tests.test_api_catalogs import ACTUATOR, NUTRIENT
from tests.test_api_control import row_for
from tests import test_api_monitoring_source as monitoring
from tests.test_api_monitoring_source import CYCLE, page
from views.api_home import HomeAPIPorts
from views.home_view import HomeView


class APIHomeViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.fixture = monitoring.MonitoringSourceTests()
        self.fixture.setUp()
        self.fixture.identity.update(role_key='administrator')
        self.fixture.identity['scopes'] += [
            'profile:write', 'user:read', 'user:write', 'cycle:write',
            'command:read', 'command:write', 'dosing:read', 'dosing:write',
            'automation:read', 'automation:write', 'alert:read', 'alert:acknowledge', 'camera:read',
        ]
        self.fixture.session.invalidate()
        self.fixture.session.sign_in('api@example.invalid', 'synthetic-password')
        self.fixture.transport.request.reset_mock()
        self.parent = QWidget()
        self.parent.session_token = object()
        self.parent.get_authenticated_session_token = lambda: self.parent.session_token
        self.parent.get_authenticated_user_id = Mock(side_effect=AssertionError('Core actor forbidden'))
        self.parent.control_controller = None
        self.parent.request_exit, self.parent.request_logout = Mock(), Mock()
        self.parent.clear_authenticated_user = Mock(side_effect=AssertionError('Core logout forbidden'))
        self.parent.switch_to_user_selection = Mock(side_effect=AssertionError('Core selector forbidden'))
        self.parent.history_pdf_controller = HistoryPDFController(
            self.parent.get_authenticated_session_token, lambda *_: b'%PDF-synthetic\n%%EOF\n', parent=self.parent)
        self.homes, self.ports, self.releases, self.threads = [], [], [], []
        self.hook = None
        self.commands = {}
        self.profile = {**ACCOUNT, 'user_uuid': self.fixture.session.principal.principal_uuid}
        self.original_reply = self.fixture.reply
        self.fixture.transport.request.side_effect = self.reply
        self.stack = ExitStack()
        self.stack.enter_context(patch.object(HomeView, 'showFullScreen'))
        for name in ('create_bar_graph', 'create_line_graph'):
            self.stack.enter_context(patch('views.summary_view.' + name, side_effect=lambda **_: QLabel('Graph')))
        self.forbidden = []
        for target in (
            'views.home_view.ProfileService', 'views.actuator_view.ActuatorRepository',
            'views.actuator_view.ActuatorCommandService', 'views.sensor_view.MeasurementRepository',
            'views.automation_view.AutomationService', 'views.smart_rule_view.SmartRuleService',
            'views.alert_view.AlertService', 'views.crop_management_view.get_crops',
            'views.crop_management_view.get_sensors_data', 'views.crop_management_view.update_crop_selection',
            'views.summary_view.get_crops', 'views.summary_view.get_sensors_data',
            'views.user_management_view.USER_REPOSITORY.list_users',
            'views.history_view.get_all_measurements', 'views.history_view.get_measurements_by_month',
        ):
            self.forbidden.append(self.stack.enter_context(patch(target, side_effect=AssertionError('Core I/O forbidden'))))

    def reply(self, method, url, **kwargs):
        self.threads.append(get_ident())
        if self.hook is not None:
            self.hook(method, url)
        if url.endswith('/profile'):
            if method == 'PATCH':
                self.profile = {**self.profile, **kwargs['payload'], 'version': self.profile['version'] + 1}
            return {**self.profile, 'role_key': self.fixture.identity['role_key']}
        if '/commands' in url:
            if method == 'POST':
                row = row_for('commands', kwargs['payload'])
                self.commands[row['command_uuid']] = row
                return row
            return deepcopy(self.commands[url.rsplit('/', 1)[-1]])
        if url.endswith(('/users', '/automations', '/smart-rules', '/measurements', '/alerts')):
            return page([])
        if url.endswith('/catalogs/actuators'):
            return [deepcopy(ACTUATOR)]
        if url.endswith('/catalogs/nutrients'):
            return [deepcopy(NUTRIENT)]
        if url.endswith('/crop-selection'):
            selected = {**CYCLE, 'crop_key': kwargs['payload']['crop_key']}
            self.fixture.data['cycles'] = page([selected])
            return selected
        return self.original_reply(method, url, **kwargs)

    def wait(self, predicate):
        deadline = monotonic() + 5
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def composition(self, *, camera=False):
        playback = APICameraPlayback(self.fixture.session, 'https://relay.example.invalid') if camera else None
        ports = HomeAPIPorts.create(self.fixture.session, camera=playback)
        self.ports.append(ports)
        return ports

    def home(self, *, show=True, ports=None, is_admin=False):
        home = HomeView(self.parent, is_admin=is_admin, api_ports=ports or self.composition())
        self.homes.append(home)
        if show:
            home.resize(1200, 800)
            home.show()
            self.wait(lambda: not home.api_work_pending)
        return home

    def tearDown(self):
        for release in self.releases:
            release.set()
        for home in self.homes:
            if not sip.isdeleted(home):
                home.detach_api_views()
                self.wait(lambda: not home.api_work_pending)
        self.parent.history_pdf_controller.request_exit()
        self.wait(lambda: self.parent.history_pdf_controller.state.closed)
        cameras = []
        for home in self.homes:
            if not sip.isdeleted(home):
                cameras.append(home.summary_widget.camera_controller)
                home.retire_control_view()
                QCoreApplication.sendPostedEvents(home, QEvent.DeferredDelete)
        for controller in [item for ports in self.ports for item in ports.controllers] + cameras:
            if not sip.isdeleted(controller):
                controller.deleteLater()
                QCoreApplication.sendPostedEvents(controller, QEvent.DeferredDelete)
        self.parent.deleteLater()
        QCoreApplication.sendPostedEvents(self.parent, QEvent.DeferredDelete)
        for forbidden in self.forbidden:
            forbidden.assert_not_called()
        self.parent.get_authenticated_user_id.assert_not_called()
        self.parent.clear_authenticated_user.assert_not_called()
        self.parent.switch_to_user_selection.assert_not_called()
        self.stack.close()

    def test_composition_is_inert_and_all_pages_share_one_api_session(self):
        ports = self.composition(camera=True)
        self.fixture.transport.request.assert_not_called()
        home = self.home(show=False, ports=ports)
        self.assertTrue(home.is_admin)  # Server, not the default local boolean.
        for name in ('summary_widget', 'sensor_widget', 'history_widget', 'actuator_widget', 'crop_management_widget'):
            self.assertIs(getattr(home, name)._api_source, ports.monitoring)
        self.assertIs(home.user_management_widget._api_controller, ports.accounts)
        self.assertIs(home.automation_widget._api_controller, ports.automation_writer)
        self.assertIs(home.smart_rule_widget._api_controller, ports.smart_rule_writer)
        self.assertIs(home.alert_widget._api_controller, ports.alert_writer)
        self.assertIs(home.summary_widget.camera_controller.session, ports.camera)
        self.assertTrue(all(controller.parent() is self.app for controller in ports.controllers))

    def test_all_admin_pages_load_on_entry_in_workers_without_core_or_another_login(self):
        home = self.home()
        for index, name, status in ((0, 'summary_widget', '_range_status'),
                                   (1, 'actuator_widget', None),
                                   (2, 'sensor_widget', None), (3, 'history_widget', '_load_status'),
                                   (4, 'user_management_widget', '_load_status'),
                                   (5, 'crop_management_widget', '_catalog_status'),
                                   (6, 'automation_widget', '_read_status'),
                                   (7, 'smart_rule_widget', '_read_status')):
            home.change_view(index)
            self.app.processEvents()
            self.wait(lambda: not home.api_work_pending)
            widget = getattr(home, name)
            if status is not None:
                self.assertEqual(getattr(widget, status), 'ready', name)
            elif index == 1:
                self.assertIsNotNone(widget._api_catalog)
                self.assertTrue(widget._api_read_ready)
            else:
                self.assertTrue(widget._catalog_ready)
        self.assertTrue(self.threads)
        self.assertTrue(all(thread != get_ident() for thread in self.threads))
        self.assertFalse(any('/auth/token' in call.args[1] for call in self.fixture.transport.request.call_args_list))
        self.assertIsNotNone(self.fixture.session.principal)

    def test_operator_cannot_promote_home_with_local_admin_flag(self):
        self.fixture.identity['role_key'] = 'operator'
        self.fixture.session._principal = replace(self.fixture.session.principal, role_key='operator')
        home = self.home(is_admin=True)
        self.assertFalse(home.is_admin)
        self.assertEqual(home.stacked_layout.count(), 6)
        self.assertFalse(hasattr(home, 'user_management_widget'))
        self.assertFalse(home.actuator_widget.can_control)
        self.assertFalse(home.actuator_widget.allow_dose_management)
        home.change_view(6)
        self.assertIs(home.stacked_layout.currentWidget(), home.automation_widget)
        self.assertTrue(home.btn_automation.isChecked())
        self.assertTrue(home.automation_widget.create_button.isHidden())
        self.assertIsNone(home.automation_widget._api_controller)
        home.change_view(7)
        self.assertIs(home.stacked_layout.currentWidget(), home.smart_rule_widget)
        self.assertTrue(home.btn_smart_rules.isChecked())
        self.assertTrue(home.smart_rule_widget.create_button.isHidden())
        self.assertIsNone(home.smart_rule_widget._api_controller)
        home.change_view(4)
        self.assertIs(home.stacked_layout.currentWidget(), home.smart_rule_widget)

    def test_mixed_identity_or_missing_root_is_rejected_before_any_widget(self):
        ports = self.composition()
        other = monitoring.MonitoringSourceTests()
        other.setUp()
        bad = replace(ports, monitoring=other.source)
        for values in (bad, object(), replace(ports, automation_writer=ports.smart_rule_writer),
                       replace(ports, camera=object())):
            before = set(self.app.allWidgets())
            with self.assertRaises(ValueError):
                HomeView(self.parent, api_ports=values)
            self.assertEqual(set(self.app.allWidgets()), before)
        owner = self.parent.history_pdf_controller
        self.parent.history_pdf_controller = None
        try:
            before = set(self.app.allWidgets())
            with self.assertRaises(ValueError):
                HomeView(self.parent, api_ports=ports)
            self.assertEqual(set(self.app.allWidgets()), before)
        finally:
            self.parent.history_pdf_controller = owner
        self.parent.control_controller = Mock(spec=ControlController)
        try:
            before = set(self.app.allWidgets())
            with self.assertRaises(ValueError):
                HomeView(self.parent, api_ports=ports)
            self.assertEqual(set(self.app.allWidgets()), before)
        finally:
            self.parent.control_controller = None

    def test_logout_and_close_delegate_to_api_root_without_core_shutdown(self):
        home = self.home()
        dialog = Mock()
        home.confirm_logout(dialog)
        dialog.accept.assert_called_once()
        self.parent.request_logout.assert_called_once()
        event = QCloseEvent()
        home.closeEvent(event)
        self.assertFalse(event.isAccepted())
        self.parent.request_exit.assert_called_once()
        self.assertIsNotNone(self.fixture.session.principal)
        self.assertFalse(any(call.args[0] != 'GET' for call in self.fixture.transport.request.call_args_list))

    def test_settings_reuses_accounts_for_both_roles_and_relays_reauthentication(self):
        for role in ('administrator', 'operator'):
            self.fixture.identity['role_key'] = role
            self.fixture.session._principal = replace(self.fixture.session.principal, role_key=role)
            home = self.home()
            observed = []
            def inspect():
                dialog = home._settings_dialog
                observed.append(dialog._api_controller)
                dialog.authentication_required.emit()
                dialog.accept()
            QTimer.singleShot(0, inspect)
            home.open_settings()
            self.assertEqual(observed, [home._api_ports.accounts])
        self.assertEqual(self.parent.request_logout.call_count, 2)

    def test_notifications_reuse_alerts_port_and_stop_reads_when_modal_closes(self):
        home = self.home()
        observed = []
        def inspect():
            observed.append(home.alert_widget._api_source)
            home._notifications_dialog.accept()
        QTimer.singleShot(0, inspect)
        home.open_notifications()
        self.assertEqual(observed, [home._api_ports.alerts])
        self.wait(lambda: not home.api_work_pending)
        self.assertFalse(home.alert_widget._accept_reads)

    def test_old_home_cannot_open_forms_or_logout_a_subsequent_login(self):
        home = self.home()
        self.fixture.session.invalidate()
        self.fixture.session.sign_in('api@example.invalid', 'synthetic-password')
        self.fixture.transport.request.reset_mock()
        home.open_settings()
        home.open_notifications()
        home.change_view(4)
        home.confirm_logout(Mock())
        self.fixture.transport.request.assert_not_called()
        self.parent.request_logout.assert_not_called()
        self.assertEqual(home.stacked_layout.currentIndex(), 0)

    def test_shared_camera_and_mutation_owner_block_retirement_but_do_not_own_edge(self):
        home = self.home(ports=self.composition(camera=True))
        camera = home.summary_widget.camera_controller
        with patch.object(type(camera), 'busy', new_callable=lambda: property(lambda _: True)):
            self.assertTrue(home.api_work_pending)
            with self.assertRaises(RuntimeError):
                home.retire_control_view()
        controller = home._api_ports.control
        with patch.object(type(controller), 'busy', new_callable=lambda: property(lambda _: True)):
            self.assertTrue(home.api_work_pending)
        home.detach_api_views()
        self.wait(lambda: not home.api_work_pending)
        self.assertTrue(camera._closing)
        self.assertIsNotNone(self.fixture.session.principal)

    def test_idle_retirement_does_not_delete_application_owned_controllers(self):
        home = self.home()
        alerts = home.alert_widget
        home.detach_api_views()
        self.wait(lambda: not home.api_work_pending)
        home.retire_control_view()
        QCoreApplication.sendPostedEvents(home, QEvent.DeferredDelete)
        self.assertTrue(sip.isdeleted(home))
        self.assertTrue(sip.isdeleted(alerts))
        self.assertTrue(all(not sip.isdeleted(controller) for controller in self.ports[0].controllers))

    def test_root_cannot_retire_home_until_nested_settings_frame_has_unwound(self):
        home = self.home()
        blocked = []
        def nested(dialog):
            home.detach_api_views()
            blocked.append(home.api_work_pending)
            try:
                home.retire_control_view()
            except RuntimeError:
                blocked.append(True)
            return 0
        with patch('views.home_view.SettingsDialog.exec_', new=nested):
            home.open_settings()
        self.assertEqual(blocked, [True, True])
        self.assertFalse(home.api_work_pending)

    def test_settings_profile_save_reads_back_automatically_on_the_same_account_owner(self):
        home = self.home()
        saved, errors, stage = [], [], [0]
        timer = QTimer(home)
        timer.setInterval(5)
        deadline = monotonic() + 4
        def advance():
            dialog = home._settings_dialog
            try:
                if monotonic() > deadline:
                    raise AssertionError('Profile did not finish automatically')
                if stage[0] == 0 and dialog._account_ready:
                    dialog.profile_saved.connect(saved.append)
                    dialog.first_name.setText('Elena')
                    dialog.save_profile()
                    stage[0] = 1
                elif saved and not home._api_ports.accounts.busy:
                    timer.stop()
                    dialog.accept()
            except Exception as error:
                errors.append(error)
                timer.stop()
                dialog.reject()
        timer.timeout.connect(advance)
        timer.start()
        home.open_settings()
        self.assertEqual(errors, [])
        self.assertEqual(saved[0].first_name, 'Elena')
        patches = [call for call in self.fixture.transport.request.call_args_list if call.args[0] == 'PATCH']
        self.assertEqual(len(patches), 1)
        self.assertTrue(patches[0].args[1].endswith('/profile'))

    def test_detachment_waits_started_mutation_without_replay_or_human_logout(self):
        home = self.home()
        controller = home._api_ports.control
        entered, release = Event(), Event()
        self.releases.append(release)
        def hold(method, url):
            if method == 'POST' and url.endswith('/commands'):
                entered.set()
                if not release.wait(4):
                    raise APIError('unavailable')
        self.hook = hold
        self.assertTrue(controller.request_set_state('water_pump', 1, expires_at=controller.manual_expiry()))
        self.wait(entered.is_set)
        controller.close_admission()
        home.detach_api_views()
        self.assertTrue(home.api_work_pending)
        release.set()
        self.wait(lambda: not home.api_work_pending)
        posts = [call for call in self.fixture.transport.request.call_args_list if call.args[0] == 'POST']
        self.assertEqual(len(posts), 1)
        self.assertIsNotNone(self.fixture.session.principal)

    def test_detachment_retains_active_read_and_blocks_premature_widget_retirement(self):
        home = self.home()
        entered, release = Event(), Event()
        self.releases.append(release)
        def hold(method, url):
            if url.endswith('/telemetry/summary'):
                entered.set()
                if not release.wait(4):
                    raise APIError('unavailable')
        self.hook = hold
        home.summary_widget.freshness_timer.timeout.emit()
        self.wait(entered.is_set)
        home.detach_api_views()
        self.assertTrue(home.api_work_pending)
        with self.assertRaises(RuntimeError):
            home.retire_control_view()
        heartbeat = []
        QTimer.singleShot(0, lambda: heartbeat.append(True))
        self.wait(lambda: heartbeat)
        release.set()
        self.wait(lambda: not home.api_work_pending)
        self.assertIsNotNone(self.fixture.session.principal)

    def test_detachment_stops_even_never_shown_pages_and_pending_refresh_flags(self):
        home = self.home(show=False)
        home.summary_widget._range_pending = True
        home.crop_management_widget._catalog_again = True
        home.user_management_widget._load_again = True
        home.detach_api_views()
        self.wait(lambda: not home.api_work_pending)
        calls = self.fixture.transport.request.call_count
        QTest.qWait(30)
        self.assertEqual(self.fixture.transport.request.call_count, calls)
        self.assertFalse(home.summary_widget._range_accept)
        self.assertTrue(home.actuator_widget._control_expired)
        self.assertTrue(all(not page._accept_reads for page in home._api_pages()[2:]))
        self.assertTrue(all(not timer.isActive() for timer in home.findChildren(QTimer)))

    def test_api_crop_signal_rereads_home_instead_of_treating_key_as_core_id(self):
        home = self.home()
        source = home.summary_widget
        self.fixture.data['catalogs/crops/lettuce/sensor-ranges'][0]['min_value'] = 4
        home.crop_management_widget.api_crop_changed.emit('lettuce')
        self.wait(lambda: not home.api_work_pending)
        self.assertEqual(source.ideal_ranges['Nivel pH del agua'][0], 4)


if __name__ == '__main__':
    unittest.main()
