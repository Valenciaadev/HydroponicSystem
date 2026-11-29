"""The real Home shell with local identity, synthetic readings and one viewer."""
from time import monotonic
import unittest
from unittest.mock import patch

from PyQt5.QtCore import QCoreApplication, QEvent, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog, QPushButton

from config.local_read import LocalReadConfig
from controllers.local_read_controller import LocalReadController
from services.local_policy_client import POLICY_SCOPE, _page
from services.local_read_client import CONTROL_SCOPE, LocalCommand, LocalReadError, _snapshot
from tests.test_local_camera_ui import Client as CameraClient, Receiver, RGB
from tests.test_local_policy_client import GOLDEN, smart
from tests.test_local_read_client import PASSWORD, NOW, snapshot
from views.api_application import APIAuthenticationWindow
from views.home_view import HomeView
from views.local_read_dialog import LocalReadDialog
from views.settings_dialog import SettingsDialog

CONFIG = LocalReadConfig('/run/hydrobox/read.sock', 1000, '/run/camera/preview.sock', 1001, policies_enabled=True)


class Client(CameraClient):
    def __init__(self):
        super().__init__()
        self.scopes += (CONTROL_SCOPE, POLICY_SCOPE)
        self.policy_calls, self.writes = [], []
        self.last_command = None
        self.policy_failure = None

    def snapshot(self):
        self.calls.append('snapshot')
        data = snapshot()
        ph = next(row for row in data['sensors'] if row['sensor_key'] == 'ph')
        ph.update(status='ok', value=0, evidence=dict(observed_at=NOW, age_ms=0, freshness='current', reason='verified'))
        return _snapshot(data)

    def policy_page(self, collection, *, after=None, revision=None):
        self.policy_calls.append((collection, after, revision))
        if self.policy_failure:
            raise LocalReadError(self.policy_failure)
        count = 9 if collection == 'automations' else 1
        definitions = [dict(GOLDEN[0], rule_uuid=f'00000000-0000-4000-8000-{n:012x}', name=f'Calendario {n}')
                       for n in range(1, count+1)] if collection == 'automations' else [smart()]
        entries = [dict(definition=d, received_at=NOW) for d in definitions if after is None or d['rule_uuid'] > after]
        next_after = entries[7]['definition']['rule_uuid'] if len(entries) > 8 else None
        return _page(dict(collection=collection, revision='a'*64, items=entries[:8], next_after=next_after),
                     collection, after, revision)

    def set_state(self, identifier, key, state):
        self.writes.append((identifier, key, state))
        self.last_command = LocalCommand(identifier, key, state, 'received')
        return self.last_command

    def command_status(self, identifier):
        return self.last_command


class LocalHomeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        # Any accidental API/legacy page construction must fail this test.
        self.guards = [patch('views.home_view.'+name, side_effect=AssertionError('legacy/API page was constructed'))
                       for name in ('SummaryView', 'SensorView', 'ActuatorView', 'HistoryView',
                                    'AutomationView', 'SmartRuleView', 'UserManagementView', 'CropManagementView')]
        for guard in self.guards:
            guard.start()
            self.addCleanup(guard.stop)
        self.client, self.receivers = Client(), []
        def receiver(*_):
            item = Receiver(monotonic)
            self.receivers.append(item)
            return item
        self.controller = LocalReadController(CONFIG, client_factory=lambda _: self.client, receiver_factory=receiver)
        self.dialog = LocalReadDialog(self.controller)
        self.dialog.show()
        self.addCleanup(self.cleanup)

    def until(self, predicate):
        deadline = monotonic()+4
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def login(self):
        self.dialog.password.setText(PASSWORD)
        self.dialog.submit.click()
        self.until(lambda: self.controller.snapshot is not None and self.dialog.local_home is not None)
        return self.dialog.local_home

    def cleanup(self):
        self.client.ticket_gate.set()
        for receiver in self.receivers:
            receiver.cleanup_gate.set()
        self.dialog.reject()
        self.until(lambda: not self.controller.busy)
        self.dialog.deleteLater()
        self.controller.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.app.processEvents()

    def test_same_home_navigation_has_only_five_local_views_and_real_zero_reading(self):
        home = self.login()
        self.assertIsInstance(home, HomeView)
        self.assertIsNone(home._api_ports)
        self.assertFalse(home.is_admin)
        self.assertTrue(home.btn_history.isHidden())
        self.assertTrue(home.btn_alerts.isHidden())
        self.assertFalse(hasattr(home, 'btn_users'))
        self.assertEqual(home.summary_widget.cards['ph'][0].text(), '0 pH')
        self.assertTrue(self.dialog.readings.isHidden())
        for button, index in ((home.btn_sensors, 2), (home.btn_actuators, 1),
                              (home.btn_automation, 6), (home.btn_smart_rules, 7), (home.btn_home, 0)):
            button.click()
            self.assertEqual(home.stacked_layout.currentIndex(), index)
            self.assertTrue(button.isChecked())
        home.change_view(4)
        self.assertEqual(home.stacked_layout.currentIndex(), 0)
        self.assertEqual(self.client.writes, [])

    def test_installed_policy_paging_reads_one_page_and_never_changes_definitions(self):
        home = self.login()
        home.btn_automation.click()
        page = home.automation_widget
        self.until(lambda: 'automations' in self.controller.policy_pages and not self.controller.operation_busy)
        self.assertEqual(len(self.controller.policy_pages['automations'].items), 8)
        page.next.click()
        self.until(lambda: len(self.controller.policy_pages['automations'].items) == 1 and not self.controller.operation_busy)
        self.assertTrue(page.previous.isEnabled())
        page.previous.click()
        self.until(lambda: len(self.controller.policy_pages['automations'].items) == 8 and not self.controller.operation_busy)
        self.assertFalse(page.previous.isEnabled())
        self.assertEqual(len(self.client.policy_calls), 3)
        self.assertEqual(self.client.writes, [])

    def test_policy_revision_change_clears_page_and_requires_explicit_refresh(self):
        home = self.login()
        home.btn_automation.click()
        self.until(lambda: 'automations' in self.controller.policy_pages and not self.controller.operation_busy)
        self.client.policy_failure = 'changed'
        home.automation_widget.next.click()
        self.until(lambda: 'automations' not in self.controller.policy_pages and not self.controller.operation_busy)
        count = len(self.client.policy_calls)
        QTest.qWait(80)
        self.assertEqual(len(self.client.policy_calls), count)
        self.assertEqual(self.controller.phase, 'active')
        self.client.policy_failure = None
        home.automation_widget.refresh.click()
        self.until(lambda: 'automations' in self.controller.policy_pages)

    def test_original_camera_widget_and_receiver_are_reused_across_navigation(self):
        home = self.login()
        self.until(lambda: self.controller.camera.receiver is not None and self.controller.camera.receiver.alive)
        original = self.controller.camera.receiver
        original.frames.put(RGB, valid_until=monotonic()+.6)
        self.until(lambda: self.dialog.camera_label.pixmap() is not None)
        self.assertTrue(home.isAncestorOf(self.dialog.camera_label))
        self.assertTrue(home.actuator_widget.isAncestorOf(self.dialog.control_area))
        home.btn_sensors.click()
        self.until(lambda: self.dialog.camera_label.pixmap() is None)
        home.btn_home.click()
        self.until(lambda: self.controller.camera.receiver is not None and self.controller.camera.receiver is not original)
        self.controller.camera.receiver.frames.put(RGB, valid_until=monotonic()+.6)
        self.until(lambda: self.dialog.camera_label.pixmap() is not None)
        self.assertEqual(self.client.calls.count('login'), 1)
        self.assertEqual(self.client.writes, [])

    def test_existing_manual_control_never_fabricates_reported_state(self):
        home = self.login()
        home.btn_actuators.click()
        self.until(lambda: not self.controller.operation_busy)
        self.dialog.turn_on.click()
        self.until(lambda: len(self.client.writes) == 1 and not self.controller.operation_busy)
        self.assertIn('esperando confirmación física', self.dialog.control_feedback.text())
        self.assertTrue(all(item.reported_state is None for item in self.controller.snapshot.actuators))

    def test_expiry_hides_home_and_new_local_login_cannot_inherit_pages(self):
        home = self.login()
        self.assertTrue(self.dialog.isFullScreen())
        self.assertEqual(self.dialog.windowType(), Qt.Window)
        self.assertTrue(self.dialog.back.isHidden())
        home.btn_automation.click()
        self.until(lambda: 'automations' in self.controller.policy_pages and not self.controller.operation_busy)
        previous_context = home._local_context
        self.controller._failed(LocalReadError('denied'))
        self.assertFalse(home.isVisible())
        self.assertTrue(self.dialog.login_area.isVisible())
        self.assertFalse(self.dialog.isFullScreen())
        self.assertEqual(self.dialog.windowType(), Qt.Dialog)
        self.assertEqual(self.dialog.windowModality(), Qt.WindowModal)
        self.assertTrue(self.dialog.back.isVisible())
        self.assertEqual(self.controller.policy_pages, {})
        self.until(lambda: not self.controller.busy and self.dialog.submit.isEnabled())
        self.client = Client()
        self.dialog.password.setText(PASSWORD)
        self.dialog.submit.click()
        self.until(lambda: self.controller.snapshot is not None and self.controller.phase == 'active')
        self.assertTrue(self.dialog.isFullScreen())
        self.assertTrue(self.dialog.back.isHidden())
        self.assertNotEqual(home._local_context, previous_context)
        self.assertEqual(home.stacked_layout.currentIndex(), 0)
        self.assertEqual(self.controller.policy_pages, {})

    def test_fullscreen_logout_returns_to_access_and_reopens_a_new_local_session(self):
        config = LocalReadConfig(CONFIG.socket_path, CONFIG.server_uid, policies_enabled=True)
        root = APIAuthenticationWindow(None, local_config=config, local_client_factory=lambda _: Client())
        def finish():
            with patch.object(QApplication, 'quit'):
                root.request_exit()
                self.until(lambda: root.closed)
            root.deleteLater()
        self.addCleanup(finish)
        root.show()
        self.until(lambda: root.phase == 'local_available')

        def enter():
            root.local_button.click()
            dialog = root.local_dialog
            self.assertFalse(dialog.isFullScreen())
            self.assertIs(dialog.parentWidget(), root)
            self.assertTrue(dialog.back.isVisible())
            dialog.password.setText(PASSWORD)
            dialog.submit.click()
            self.until(lambda: dialog.local_home is not None and dialog.isFullScreen())
            self.assertEqual(dialog.windowType(), Qt.Window)
            self.assertEqual(dialog.windowModality(), Qt.NonModal)
            self.assertIsNone(dialog.parentWidget())
            self.assertFalse(dialog.back.isVisible())
            return dialog

        first = enter()
        logout = next(button for button in first.local_home.findChildren(QPushButton)
                      if button.text().strip() == 'Cerrar sesión')
        def confirm(dialog):
            next(button for button in dialog.findChildren(QPushButton) if button.text().strip() == 'Aceptar').click()
            return QDialog.Accepted
        with patch.object(QDialog, 'exec_', confirm):
            logout.click()
        self.until(lambda: root.phase == 'local_available' and root.local_dialog is None)
        self.assertTrue(root.isVisible())
        self.assertFalse(root.isFullScreen())
        second = enter()
        self.assertIsNot(second, first)

    def test_stale_confirmation_cannot_close_a_different_local_session(self):
        home = self.login()
        confirmation = QDialog(home)
        confirmation._local_session_scope = ('stale-generation', 'stale-principal')
        home.confirm_logout(confirmation)
        self.assertEqual(self.controller.phase, 'active')
        confirmation._local_session_scope = home._local_context
        home.confirm_logout(confirmation)
        self.assertEqual(self.controller.phase, 'closed')
        self.assertEqual(self.client.writes, [])

    def test_mixed_api_local_or_unauthenticated_home_is_rejected_before_pages(self):
        home = self.login()
        with self.assertRaises(ValueError):
            HomeView(self.dialog, api_ports=object(), local_ports=home._local_ports)
        self.controller.close()
        with self.assertRaises(ValueError):
            HomeView(self.dialog, local_ports=home._local_ports)

    def test_local_preferences_offer_only_appearance_without_core_profile_service(self):
        home = self.login()
        seen = []
        def observe(dialog):
            seen.append([dialog.tabs.tabText(i) for i in range(dialog.tabs.count())])
            return 0
        with patch.object(SettingsDialog, 'exec_', observe), \
                patch('views.home_view.ProfileService', side_effect=AssertionError('no central account in recovery')):
            home.open_settings()
        self.assertEqual(seen, [['Apariencia']])
        self.assertEqual(self.controller.phase, 'active')
