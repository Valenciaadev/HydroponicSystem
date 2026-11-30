"""Explicit real-backend acceptance; never auto-start services in unit suites.

HYDROBOX_API_WEB_INTEGRATION=1 requires Docker, Web vendor, PHP and optional
test cryptography. Only an owned tmpfs Core and in-memory auth DB are used.
"""
from contextlib import ExitStack
from http.cookiejar import CookieJar
import os
import re
import ssl
from time import monotonic
import unittest
from unittest.mock import patch
from urllib.parse import urlencode
from urllib.request import HTTPCookieProcessor, HTTPSHandler, ProxyHandler, build_opener

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from config.api import APIConfig
from services.api_camera_playback import APICameraPlayback
from services.api_smart_rules import APISmartRules
from views.api_application import APIAuthenticationWindow, create_api_session
from views.background import BackgroundCall
from tests import test_camera_controller as cameras


@unittest.skipUnless(os.environ.get('HYDROBOX_API_WEB_INTEGRATION') == '1',
                     'Explicit disposable Desktop/Laravel/Core integration only')
class APIWebIntegrationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        from tests.support.api_web_fixture import WebFixture
        self.web = WebFixture()
        self.addCleanup(self.web.close)
        self.web.start()
        self.stack = ExitStack()
        self.addCleanup(self.stack.close)
        self.stack.enter_context(patch.dict(os.environ, {'SSL_CERT_FILE': self.web.ca}))
        self.stack.enter_context(patch.object(QApplication, 'quit'))
        self.stack.enter_context(patch('views.home_view.HomeView.showFullScreen'))
        self.forbidden = []
        for target in ('main.AuthenticationWindow', 'main.ApplicationControlRuntime', 'main.AlertTickController',
                       'main.request_safe_off', 'views.home_view.ProfileService',
                       'views.summary_view.get_crops', 'views.summary_view.get_sensors_data',
                       'views.history_view.get_all_measurements', 'views.crop_management_view.get_crops',
                       'views.sensor_view.MeasurementRepository', 'views.actuator_view.ActuatorCommandService',
                       'views.user_management_view.USER_REPOSITORY.list_users'):
            self.forbidden.append(self.stack.enter_context(patch(target, side_effect=AssertionError('Core fallback forbidden'))))
        self.config = APIConfig(self.web.origin + '/api/v1', 'university-lab')
        self.root = APIAuthenticationWindow(self.config, relay_origin=self.web.origin)
        self.addCleanup(self.close_root)
        self.root.show()
        self.wait(lambda: self.root.phase == 'login')

    def wait(self, predicate):
        deadline = monotonic() + 12
        while not predicate() and monotonic() < deadline:
            QTest.qWait(10)
        if not predicate():
            home = getattr(self.root, 'home', None)
            busy = [(type(call.parent()).__name__, call.running)
                    for call in home.findChildren(BackgroundCall)] if home is not None else []
            self.fail(repr({'phase': self.root.phase, 'calls': self.web.requests[-16:],
                            'busy': busy, 'fixture_errors': self.web.errors}))

    def login(self, role='admin'):
        form = self.root.login_dialog
        form.email.setText(role + '@example.test')
        form.password.setText('synthetic-only-password')
        form.submit.click()
        self.wait(lambda: self.root.phase == 'active')
        self.wait(lambda: not self.root.home.api_work_pending)
        return self.root.home

    def work(self, operation):
        result, errors = [], []
        call = BackgroundCall(self.root)
        call.start(operation, result.append, errors.append)
        self.wait(lambda: not call.running)
        self.assertEqual(errors, [])
        self.assertEqual(len(result), 1)
        call.deleteLater()
        return result[0]

    def tearDown(self):
        self.close_root()
        self.assertEqual(self.web.errors, [])
        for forbidden in self.forbidden:
            forbidden.assert_not_called()

    def close_root(self):
        self.web.command_release.set()
        if getattr(self, 'root', None) is not None and not sip.isdeleted(self.root):
            self.root.request_exit()
            self.wait(lambda: self.root.closed or self.root.phase == 'exit_unconfirmed')
            if not self.root.closed:
                self.fail('Real backend did not confirm this UI logout')
            self.root.deleteLater()
            QCoreApplication.sendPostedEvents(self.root, QEvent.DeferredDelete)
        self.app.processEvents()

    def test_admin_all_pages_profile_and_user_creation_share_real_api_identity(self):
        home = self.login()
        self.assertTrue(home.is_admin)
        for index, name, state in ((0, 'summary_widget', '_range_status'),
                (1, 'actuator_widget', None), (2, 'sensor_widget', None),
                (3, 'history_widget', '_load_status'), (4, 'user_management_widget', '_load_status'),
                (5, 'crop_management_widget', '_catalog_status'), (6, 'automation_widget', '_read_status'),
                (7, 'smart_rule_widget', '_read_status')):
            home.change_view(index)
            self.wait(lambda: not home.api_work_pending)
            if state:
                self.assertEqual(getattr(getattr(home, name), state), 'ready', name)
        accounts = self.root.ports.accounts
        self.assertTrue(accounts.request_profile())
        self.wait(lambda: not accounts.busy)
        profile = accounts.outcome.current
        self.assertTrue(accounts.request_update_profile(profile.user_uuid, profile.version,
                                                       {'first_name': 'Elena', 'phone': '+52 5512345678'}))
        self.wait(lambda: not accounts.busy)
        self.assertEqual(accounts.outcome.result.write_status, 'confirmed')
        self.assertEqual(accounts.outcome.current.first_name, 'Elena')
        self.assertTrue(accounts.request_create({'first_name': 'Ana', 'email': 'created@example.test',
            'role_key': 'operator', 'password': 'synthetic-new-password',
            'password_confirmation': 'synthetic-new-password'}))
        self.wait(lambda: not accounts.busy)
        self.assertEqual(accounts.outcome.result.write_status, 'confirmed')
        self.assertEqual(accounts.outcome.result.registered.email, 'created@example.test')
        self.assertIn('created@example.test', [item.email for item in accounts.outcome.current.items])
        paths = self.web.requests
        self.assertEqual(sum(path.endswith('/auth/token') for _, path, _ in paths), 1)
        self.assertTrue(all(status < 400 for _, _, status in paths), paths)

    def test_operator_has_real_read_access_without_administration_or_manual_write(self):
        home = self.login('operator')
        self.assertFalse(home.is_admin)
        self.assertFalse(hasattr(home, 'user_management_widget'))
        home.change_view(2)
        self.wait(lambda: not home.api_work_pending)
        self.assertFalse(self.root.ports.control.can_submit('command:write'))
        self.assertFalse(self.root.ports.accounts.request_accounts())
        self.assertFalse(any(method != 'GET' and '/sites/' in path for method, path, _ in self.web.requests))
        self.assertTrue(all(status < 400 for _, _, status in self.web.requests), self.web.requests)

    def test_web_session_and_desktop_read_the_same_smart_rule_over_https(self):
        path = '/scada/reglas-inteligentes'
        expected_name = 'Ventilación de prueba 28.1234'

        def web_client():
            return build_opener(ProxyHandler({}), HTTPCookieProcessor(CookieJar()),
                                HTTPSHandler(context=ssl.create_default_context()))

        def open_web(client, route, data=None):
            with client.open(self.web.origin + route, data=data, timeout=8) as response:
                return response.geturl(), response.read().decode('utf-8')

        client = web_client()
        destination, login_page = open_web(client, path)
        self.assertTrue(destination.endswith('/login'))
        token = re.search(r'name="_token" value="([^"]+)"', login_page)
        self.assertIsNotNone(token)
        destination, html = open_web(client, '/login', urlencode({
            '_token': token[1], 'email': 'operator@example.test',
            'password': 'synthetic-only-password',
        }).encode('ascii'))
        self.assertTrue(destination.endswith(path), destination)
        self.assertIn(expected_name, html)
        self.assertIn('≥ 28.1234 °C', html)
        self.assertIn('Pausada', html)

        home = self.login('operator')
        home.change_view(7)
        self.wait(lambda: not home.api_work_pending)
        self.assertEqual(home.smart_rule_widget._read_status, 'ready')
        self.assertTrue(home.smart_rule_widget.create_button.isHidden())
        self.assertEqual([row['name'] for row in home.smart_rule_widget.rules], [expected_name])
        session = self.root.session
        rules = self.work(lambda: APISmartRules(session).rules(expected_generation=session.generation))
        rule, = rules.items
        self.assertEqual(rule.name, expected_name)
        self.assertEqual(str(rule.threshold), '28.1234')
        self.assertFalse(rule.is_enabled)
        self.assertFalse(self.root.ports.control.can_submit('command:write'))
        self.assertTrue(open_web(web_client(), path)[0].endswith('/login'))
        self.assertEqual(self.web.exchange({'operation': 'snapshot'})['commands'], [])

    def test_logout_waits_real_registered_write_readback_and_never_adds_six_off(self):
        self.login()
        count = len(self.web.exchange({'operation': 'snapshot'})['commands'])
        self.web.command_release.clear()
        owner = self.root.ports.control
        self.assertTrue(owner.request_set_state('fan', 1, expires_at=owner.manual_expiry()))
        self.wait(self.web.command_started.is_set)
        self.root.request_logout()
        QTest.qWait(100)
        self.assertEqual(self.root.phase, 'draining')
        self.assertIsNotNone(self.root.session.principal)
        self.web.command_release.set()
        self.wait(lambda: self.root.phase == 'login')
        commands = self.web.exchange({'operation': 'snapshot'})['commands']
        self.assertEqual(len(commands), count + 1)
        self.assertEqual(commands[-1]['status_key'], 'pending')
        self.assertEqual(commands[-1]['target_state'], 1)
        paths = self.web.requests
        posts = [i for i, (method, path, _) in enumerate(paths) if method == 'POST' and path.endswith('/commands')]
        reads = [i for i, (method, path, _) in enumerate(paths) if method == 'GET' and '/commands/' in path]
        logout = [i for i, (_, path, _) in enumerate(paths) if path.endswith('/auth/logout')]
        self.assertEqual((len(posts), len(reads), len(logout)), (1, 1, 1))
        self.assertLess(posts[0], reads[0])
        self.assertLess(reads[0], logout[0])

    def test_lost_response_does_not_repeat_write_or_claim_physical_ack(self):
        self.login()
        self.web.drop_command_response = True
        owner = self.root.ports.control
        self.assertTrue(owner.request_set_state('fan', 1, expires_at=owner.manual_expiry()))
        self.wait(lambda: not owner.busy)
        self.assertEqual(owner.result.write_status, 'unconfirmed')
        self.assertTrue(owner.result.reconciled)
        self.assertEqual(owner.result.current.status_key, 'pending')
        self.assertIsNone(owner.result.current.physical_evidence.reported_state)
        self.assertEqual(sum(method == 'POST' and path.endswith('/commands')
                             for method, path, _ in self.web.requests), 1)

    def test_other_same_account_viewer_survives_desktop_logout(self):
        home = self.login('operator')
        def other_viewer():
            other = create_api_session(self.config)
            other.sign_in('operator@example.test', 'synthetic-only-password')
            playback = APICameraPlayback(other, self.web.origin)
            grant = playback.open_camera(expected_generation=playback.generation,
                                         expected_session_generation=other.generation)
            return other, playback, grant
        other, playback, grant = self.work(other_viewer)
        camera = home.summary_widget.camera_controller
        camera._receiver_factory = cameras.Receiver
        with patch('views.camera_controller.importlib.util.find_spec', return_value=object()):
            self.assertTrue(camera.connect_camera())
        self.wait(lambda: not camera.busy)
        self.assertIsNotNone(camera.receiver)
        own = camera.session._ticket.grant.session_uuid
        self.root.request_logout()
        self.wait(lambda: self.root.phase == 'login')
        grants = {row['session_uuid']: row['status_key'] for row in self.web.exchange({'operation': 'snapshot'})['grants']}
        self.assertEqual(grants[own], 'closed')
        self.assertEqual(grants[grant.session_uuid], 'requested')
        self.assertEqual(self.work(other.refresh_identity).role_key, 'operator')
        self.assertTrue(self.work(lambda: playback.cleanup(playback.invalidate())))
        self.assertTrue(self.work(lambda: other.cleanup(other.invalidate())))

    def test_password_change_requires_normal_login_with_new_credentials(self):
        self.login('operator')
        accounts = self.root.ports.accounts
        self.assertTrue(accounts.request_profile())
        self.wait(lambda: not accounts.busy)
        profile = accounts.outcome.current
        self.assertTrue(accounts.request_change_password(profile.user_uuid, profile.version,
            {'current_password': 'synthetic-only-password', 'password': 'synthetic-replaced-password',
             'password_confirmation': 'synthetic-replaced-password'}))
        self.wait(lambda: self.root.phase == 'login')
        self.assertIsNone(self.root.home)
        form = self.root.login_dialog
        form.email.setText('operator@example.test')
        form.password.setText('synthetic-only-password')
        form.submit.click()
        self.wait(lambda: not self.root.login_controller.busy)
        self.assertEqual(self.root.phase, 'login')
        self.assertIsNone(self.root.session.principal)
        form.password.setText('synthetic-replaced-password')
        form.submit.click()
        self.wait(lambda: self.root.phase == 'active')
        self.assertFalse(self.root.home.is_admin)

    def test_recovery_button_targets_the_real_existing_guest_web_page(self):
        from urllib.request import urlopen
        form = self.root.login_dialog
        with patch('views.api_login_dialog.QDesktopServices.openUrl', return_value=True) as opening:
            form.recover_button.click()
        url = opening.call_args.args[0].toString()
        self.assertEqual(url, self.web.origin + '/forgot-password')
        def read_page():
            with urlopen(url, timeout=8) as response:
                return response.status, response.read().decode('utf-8')
        status, body = self.work(read_page)
        self.assertEqual(status, 200)
        self.assertIn('/forgot-password', body)
        self.assertIsNone(self.root.session.principal)
