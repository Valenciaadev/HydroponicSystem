"""Main online login/Home/drain, with synthetic API and forbidden Core I/O."""
from contextlib import ExitStack
from pathlib import Path
from threading import Event, get_ident
from time import monotonic
import unittest
import tempfile
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, QObject, QThreadPool, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from services.api_client import APIError
from tests import test_api_home_view as homes
from tests import test_camera_controller as cameras
from tests.test_camera_api import GRANT_DATA
from views.api_application import APIAuthenticationWindow
from views.background import BackgroundCall
from views.history_pdf_job import PDFExportRequest


class _RootShows(QObject):
    """Observe real top-level show events, including a one-poll flash."""
    def __init__(self, root):
        super().__init__(root)
        self.root, self.phases = root, []
        root.installEventFilter(self)

    def eventFilter(self, watched, event):
        if watched is self.root and event.type() == QEvent.Show:
            self.phases.append(self.root.phase)
        return False


class APIApplicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.fixture = homes.APIHomeViewTests()
        self.fixture.app = self.app
        self.fixture.setUp()
        self.session = self.fixture.fixture.session
        self.session.invalidate()
        self.transport = self.fixture.fixture.transport
        self.stack = ExitStack()
        self.quit = self.stack.enter_context(patch.object(QApplication, 'quit'))
        self.safe_off = self.stack.enter_context(patch('main.request_safe_off'))
        self.core = self.stack.enter_context(patch('main.ApplicationControlRuntime',
                                                   side_effect=AssertionError('Core runtime forbidden')))
        self.roots, self.gates, self.init_threads = [], [], []

    def wait(self, predicate):
        deadline = monotonic() + 5
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def factory(self, config):
        self.init_threads.append(get_ident())
        self.assertEqual(config, self.session.api.config)
        return self.session

    def root(self, **kwargs):
        root = APIAuthenticationWindow(self.session.api.config,
                                       session_factory=kwargs.pop('session_factory', self.factory), **kwargs)
        self.roots.append(root)
        root.show()
        return root

    def login(self, root=None):
        root = root or self.root()
        self.wait(lambda: root.phase == 'login')
        root.login_dialog.email.setText('api@example.invalid')
        root.login_dialog.password.setText('synthetic-password')
        QTest.mouseClick(root.login_dialog.submit, 1)
        self.wait(lambda: root.phase == 'active')
        self.wait(lambda: not root.home.api_work_pending)
        return root

    def tearDown(self):
        for gate in self.gates:
            gate.set()
        for root in self.roots:
            if not sip.isdeleted(root):
                root.request_exit()
                if root.phase == 'exit_unconfirmed':
                    root.request_exit()
                self.wait(lambda: root.closed)
                root.deleteLater()
                QCoreApplication.sendPostedEvents(root, QEvent.DeferredDelete)
        self.app.processEvents()
        self.safe_off.assert_not_called()
        self.core.assert_not_called()
        self.stack.close()
        self.fixture.tearDown()

    def test_one_login_home_and_pdf_scope_no_core_or_qt_network(self):
        main_thread = get_ident()
        root = self.login()
        self.assertTrue(root.home.is_admin)
        self.assertIs(root.ports.session, root.login_controller.session)
        self.assertIs(root.ports.session, self.session)
        self.assertIsNotNone(root.get_authenticated_session_token())
        self.assertFalse(hasattr(root, 'current_user'))
        self.assertFalse(hasattr(root, 'control_runtime'))
        calls = self.transport.request.call_args_list
        self.assertEqual(sum(c.args[1].endswith('/auth/token') for c in calls), 1)
        self.assertTrue(all(thread != main_thread for thread in self.init_threads + self.fixture.threads))

    def test_operator_uses_same_login_without_admin_pages(self):
        self.fixture.fixture.identity['role_key'] = 'operator'
        root = self.login()
        self.assertFalse(root.home.is_admin)
        self.assertFalse(hasattr(root.home, 'user_management_widget'))
        self.assertFalse(root.ports.control.can_submit('command:write'))

    def test_logout_waits_started_write_and_readback_before_one_remote_logout(self):
        root = self.login()
        started, release = Event(), Event()
        self.gates.append(release)
        def hook(method, url):
            if method == 'POST' and url.endswith('/commands'):
                started.set()
                release.wait(5)
        self.fixture.hook = hook
        owner = root.ports.control
        self.assertTrue(owner.request_set_state('water_pump', 1, expires_at=owner.manual_expiry()))
        self.wait(started.is_set)
        root.request_logout()
        self.assertEqual(root.phase, 'draining')
        self.assertIsNone(root.get_authenticated_session_token())
        self.assertIsNotNone(self.session.principal)
        QTest.qWait(70)
        self.assertIs(root.ports.control, owner)
        self.assertFalse(any(c.args[1].endswith('/auth/logout') for c in self.transport.request.call_args_list))
        release.set()
        self.wait(lambda: root.phase == 'login')
        calls = self.transport.request.call_args_list
        post = [i for i, c in enumerate(calls) if c.args[0] == 'POST' and c.args[1].endswith('/commands')]
        read = [i for i, c in enumerate(calls) if '/commands/' in c.args[1]]
        logout = [i for i, c in enumerate(calls) if c.args[1].endswith('/auth/logout')]
        self.assertEqual(len(post), 1)
        self.assertEqual(len(read), 1)
        self.assertEqual(len(logout), 1)
        self.assertLess(post[0], read[0])
        self.assertLess(read[0], logout[0])
        self.assertIsNone(root.home)

    def test_logout_discards_queued_write_and_waits_for_its_slot_delivery(self):
        root = self.login()
        jobs = []
        with patch.object(QThreadPool, 'start', side_effect=jobs.append):
            owner = root.ports.control
            self.assertTrue(owner.request_set_state('water_pump', 1, expires_at=owner.manual_expiry()))
            root.request_logout()
            self.assertEqual(root.phase, 'draining')
            self.assertTrue(owner.busy)
            self.assertFalse(owner.request_set_state('water_pump', 0, expires_at=owner.manual_expiry()))
            self.assertIsNone(jobs[0].operation)
        jobs[0].run()
        self.wait(lambda: root.phase == 'login')
        self.assertFalse(any(c.args[0] == 'POST' and '/commands' in c.args[1]
                             for c in self.transport.request.call_args_list))

    def test_fast_logout_never_shows_the_hidden_lifecycle_owner(self):
        root = self.login()
        shows = _RootShows(root)
        root.request_logout()
        self.wait(lambda: root.phase == 'login')
        self.assertEqual(shows.phases, [])
        self.assertFalse(root.isVisible())
        self.assertTrue(root.login_dialog.isVisible())
        self.assertIsNone(root.home)
        self.assertIsNone(self.session.principal)
        self.assertEqual(sum(c.args[1].endswith('/auth/logout')
                             for c in self.transport.request.call_args_list), 1)

    def test_slow_logout_shows_only_retirement_status_then_returns_to_login(self):
        from config.local_read import LocalReadConfig
        root = self.login(self.root(local_config=LocalReadConfig('/run/example/read.sock', 123)))
        shows = _RootShows(root)
        started, release = Event(), Event()
        self.gates.append(release)
        original = self.transport.request.side_effect
        def reply(method, url, **kwargs):
            if url.endswith('/auth/logout'):
                started.set()
                release.wait(5)
            return original(method, url, **kwargs)
        self.transport.request.side_effect = reply
        root.request_logout()
        self.wait(started.is_set)
        self.assertFalse(root.isVisible())
        self.wait(root.isVisible)
        self.assertTrue(set(shows.phases) <= {'draining', 'cleanup'})
        self.assertFalse(root.local_button.isVisible())
        self.assertFalse(root.retry.isVisible())
        self.assertIsNone(root.local_controller)
        self.assertIn('Cerrando sesión', root.status.text())
        release.set()
        self.wait(lambda: root.phase == 'login')
        self.assertFalse(root.isVisible())
        self.assertTrue(root.login_dialog.isVisible())
        QTest.qWait(400)
        self.assertFalse(root.isVisible())
        self.assertEqual(sum(c.args[1].endswith('/auth/logout')
                             for c in self.transport.request.call_args_list), 1)

    def test_new_login_gets_new_pdf_token_and_no_old_home_authority(self):
        root = self.login()
        old_home, old_token, old_ports = root.home, root.get_authenticated_session_token(), root.ports
        root.request_logout()
        self.wait(lambda: root.phase == 'login')
        self.login(root)
        self.assertIsNot(root.get_authenticated_session_token(), old_token)
        self.assertIsNot(root.ports, old_ports)
        self.assertIsNot(root.home, old_home)
        self.assertIs(root.ports.session, self.session)
        self.assertEqual(sum(c.args[1].endswith('/auth/token') for c in self.transport.request.call_args_list), 2)

    def test_modal_stack_unwind_is_part_of_retirement(self):
        root = self.login()
        home = root.home
        home._modal_depth += 1
        root.request_logout()
        QTest.qWait(70)
        self.assertIs(root.home, home)
        self.assertEqual(root.phase, 'draining')
        home._modal_depth -= 1
        self.wait(lambda: root.phase == 'login')

    def test_pdf_selector_reservation_blocks_retirement_until_released(self):
        root = self.login()
        pdf = root.history_pdf_controller
        context = pdf.bind_context(root.get_authenticated_session_token(), root.home, 1, 'Todo')
        lease = pdf.reserve(context)
        self.assertIsNotNone(lease)
        root.request_exit()
        QTest.qWait(70)
        self.assertFalse(root.closed)
        self.assertTrue(pdf.state.busy)
        pdf.release(lease)
        self.wait(lambda: root.closed)
        self.assertTrue(pdf.state.closed)

    def test_shared_camera_cleanup_precedes_human_logout_and_waits_media(self):
        root = self.login(self.root(relay_origin='https://relay.example.invalid'))
        camera = root.home.summary_widget.camera_controller
        self.assertTrue(camera.shared)
        self.assertIs(camera.session.session, self.session)
        started, release = Event(), Event()
        self.gates.append(release)
        joined_threads = []
        class Receiver(cameras.Receiver):
            def wait_stopped(self):
                joined_threads.append(get_ident())
                started.set()
                release.wait(5)
        camera._receiver_factory = Receiver
        original = self.transport.request.side_effect
        def reply(method, url, **kwargs):
            if method == 'POST' and url.endswith('/camera-sessions'):
                return dict(GRANT_DATA)
            if method == 'DELETE' and '/camera-sessions/' in url:
                return None
            return original(method, url, **kwargs)
        self.transport.request.side_effect = reply
        with patch('views.camera_controller.importlib.util.find_spec', return_value=object()):
            self.assertTrue(camera.connect_camera())
        self.wait(lambda: not camera.busy)
        receiver = camera.receiver
        self.assertTrue(receiver.started)
        root.request_exit()
        self.wait(started.is_set)
        QTest.qWait(70)
        self.assertFalse(root.closed)
        self.assertTrue(camera.busy)
        self.assertIsNotNone(self.session.principal)
        self.assertTrue(receiver.stopped)
        self.assertNotEqual(joined_threads, [get_ident()])
        release.set()
        self.wait(lambda: root.closed)
        self.assertIsNone(self.session.principal)
        calls = self.transport.request.call_args_list
        created = [i for i, c in enumerate(calls) if c.args[0] == 'POST' and c.args[1].endswith('/camera-sessions')]
        deleted = [i for i, c in enumerate(calls) if c.args[0] == 'DELETE']
        logged_out = [i for i, c in enumerate(calls) if c.args[1].endswith('/auth/logout')]
        self.assertEqual((len(created), len(deleted), len(logged_out)), (1, 1, 1))
        self.assertLess(created[0], deleted[0])
        self.assertLess(deleted[0], logged_out[0])

    def test_logout_during_pdf_render_waits_real_worker_and_cancels_unadmitted_file(self):
        root = self.login()
        entered, release = Event(), Event()
        self.gates.append(release)
        def render(*_):
            entered.set()
            release.wait(5)
            return b'%PDF-synthetic\n%%EOF\n'
        pdf = root.history_pdf_controller
        pdf._render = render  # Existing pure port, never a new coordinator.
        with tempfile.TemporaryDirectory(prefix='hydrobox-api-main-pdf-') as directory:
            path = Path(directory) / 'report.pdf'
            context = pdf.bind_context(root.get_authenticated_session_token(), root.home, 1, 'Todo')
            lease = pdf.reserve(context)
            pdf.submit(lease, context, PDFExportRequest((), 'Todo', (), (), 2026, str(path)))
            self.wait(entered.is_set)
            job = pdf._job
            root.request_logout()
            QTest.qWait(70)
            self.assertEqual(root.phase, 'draining')
            self.assertTrue(job._thread.is_alive())
            release.set()
            self.wait(lambda: root.phase == 'login')
            self.assertFalse(job._thread.is_alive())
            self.assertTrue(pdf.last_result.cancelled)
            self.assertFalse(path.exists())

    def test_exit_after_pdf_admission_waits_one_atomic_replace_and_preserves_file(self):
        import os
        root = self.login()
        entered, release = Event(), Event()
        self.gates.append(release)
        pdf = root.history_pdf_controller
        document = b'%PDF-synthetic\n%%EOF\n'
        pdf._render = lambda *_: document
        original_replace = os.replace
        def replace(source, destination):
            entered.set()
            release.wait(5)
            return original_replace(source, destination)
        with tempfile.TemporaryDirectory(prefix='hydrobox-api-main-admitted-') as directory:
            path = Path(directory) / 'report.pdf'
            context = pdf.bind_context(root.get_authenticated_session_token(), root.home, 1, 'Todo')
            lease = pdf.reserve(context)
            offered = []
            pdf.ready.connect(offered.append)
            with patch('views.history_pdf_job.os.replace', side_effect=replace) as replacing:
                pdf.submit(lease, context, PDFExportRequest((), 'Todo', (), (), 2026, str(path)))
                self.wait(lambda: offered)
                self.assertTrue(pdf.admit(lease, context))
                self.wait(entered.is_set)
                job = pdf._job
                root.request_exit()
                QTest.qWait(70)
                self.assertFalse(root.closed)
                release.set()
                self.wait(lambda: root.closed)
                replacing.assert_called_once()
            self.assertFalse(job._thread.is_alive())
            self.assertTrue(pdf.last_result.saved)
            self.assertEqual(path.read_bytes(), document)

    def test_expired_human_session_automatically_retires_home(self):
        root = self.login()
        self.session.clock = lambda: 10**12
        self.wait(lambda: root.phase == 'login')
        self.assertIsNone(root.home)
        self.assertIsNone(self.session.principal)

    def test_server_role_change_automatically_retires_admin_home(self):
        root = self.login()
        self.fixture.fixture.identity['role_key'] = 'operator'
        reader = BackgroundCall(root.home)
        reader.start(self.session.refresh_identity, lambda _: None, lambda _: None)
        self.wait(lambda: root.phase == 'login')
        self.assertIsNone(root.home)

    def test_replaced_generation_for_same_account_cannot_keep_old_home(self):
        root = self.login()
        self.session.invalidate()
        # A same-account login outside Main must not adopt the previous Home.
        self.session.sign_in('api@example.invalid', 'synthetic-password')
        self.wait(lambda: root.phase == 'login')
        self.assertIsNone(root.home)
        self.assertIsNone(root.get_authenticated_session_token())

    def test_external_quit_fallback_waits_started_read_without_off(self):
        import main
        root = self.login()
        started, release = Event(), Event()
        self.gates.append(release)
        reader = BackgroundCall(root.home)
        def work():
            started.set()
            release.wait(5)
        reader.start(work, lambda _: None, lambda _: None)
        self.wait(started.is_set)
        QTimer.singleShot(90, release.set)
        main._shutdown_safely(root)
        root.wait_for_shutdown()
        self.assertTrue(root.closed)
        self.assertFalse(reader.running)

    def test_exit_during_initialization_waits_owner_and_never_shows_login(self):
        started, release = Event(), Event()
        self.gates.append(release)
        def factory(config):
            started.set()
            release.wait(5)
            return self.factory(config)
        root = self.root(session_factory=factory)
        self.wait(started.is_set)
        root.request_exit()
        QTest.qWait(60)
        self.assertFalse(root.closed)
        release.set()
        self.wait(lambda: root.closed)
        self.assertIsNone(root.login_dialog)
        self.transport.request.assert_not_called()

    def test_late_login_on_exit_cannot_open_home_or_restore_identity(self):
        root = self.root()
        self.wait(lambda: root.phase == 'login')
        started, release = Event(), Event()
        self.gates.append(release)
        def hook(method, url):
            if url.endswith('/auth/token'):
                started.set()
                release.wait(5)
        self.fixture.hook = hook
        root.login_dialog.email.setText('api@example.invalid')
        root.login_dialog.password.setText('synthetic-password')
        root.login_dialog._submit()
        self.wait(started.is_set)
        root.request_exit()
        self.assertFalse(root.closed)
        release.set()
        self.wait(lambda: root.closed)
        self.assertIsNone(root.home)
        self.assertIsNone(self.session.principal)
        self.assertEqual(sum(c.args[1].endswith('/auth/logout') for c in self.transport.request.call_args_list), 1)

    def test_initialization_failure_has_no_local_fallback_and_can_retry(self):
        factory = Mock(side_effect=[RuntimeError('not presented'), self.session])
        root = self.root(session_factory=factory)
        self.wait(lambda: root.phase == 'initialization_failed')
        self.assertIsNone(root.login_dialog)
        self.assertNotIn('not presented', root.status.text())
        root.retry.click()
        self.wait(lambda: root.phase == 'login')

    def test_remote_logout_failure_is_visible_without_retry(self):
        root = self.login()
        def hook(method, url):
            if url.endswith('/auth/logout'):
                raise APIError('unavailable')
        self.fixture.hook = hook
        root.request_logout()
        self.wait(lambda: root.phase == 'login')
        self.assertFalse(root.cleanup_confirmed)
        self.assertIn('no fue confirmado', root.login_dialog.feedback.text())
        self.assertEqual(sum(c.args[1].endswith('/auth/logout') for c in self.transport.request.call_args_list), 1)

    def test_exit_with_unconfirmed_logout_keeps_notice_until_explicit_close(self):
        root = self.login()
        def hook(method, url):
            if url.endswith('/auth/logout'):
                raise APIError('unavailable')
        self.fixture.hook = hook
        root.request_exit()
        self.wait(lambda: root.phase == 'exit_unconfirmed')
        self.assertFalse(root.closed)
        self.assertTrue(root.isVisible())
        self.assertIn('no confirmado', root.status.text())
        root.exit_button.click()
        self.assertTrue(root.closed)
        self.assertEqual(sum(c.args[1].endswith('/auth/logout') for c in self.transport.request.call_args_list), 1)

    def test_reentrant_exit_during_home_construction_cannot_show_new_home(self):
        def factory(root, **kwargs):
            home = homes.HomeView(root, **kwargs)
            root.request_exit()
            return home
        root = self.root(home_factory=factory)
        self.wait(lambda: root.phase == 'login')
        root.login_dialog.email.setText('api@example.invalid')
        root.login_dialog.password.setText('synthetic-password')
        root.login_dialog._submit()
        self.wait(lambda: root.closed)
        self.assertIsNone(root.home)

    def test_main_development_does_not_skip_api_login_and_releases_lock_only_after_drain(self):
        import main
        root = self.root()
        lock = Mock()
        lock.acquire.return_value = True
        lock.release.side_effect = lambda: self.assertTrue(root.closed)
        with patch.object(main, 'DEVELOPMENT_MODE', True), \
                patch.object(main, 'apply_application_theme'), \
                patch.object(main.signal, 'signal'), patch.object(main.atexit, 'register'), \
                patch.object(self.app, 'exec_', return_value=17):
            result = main.run_desktop_application([], application_factory=lambda _: self.app,
                window_factory=lambda: root, instance_lock_factory=lambda: lock,
                logging_configurator=Mock())
        self.assertEqual(result, 17)
        lock.release.assert_called_once()
        self.transport.request.assert_not_called()


class APIBootstrapSelectionTests(unittest.TestCase):
    def test_explicit_api_settings_select_api_root_not_core(self):
        import main
        values = {'HYDROBOX_API_BASE_URL': 'https://api.example.invalid/api/v1',
                  'HYDROBOX_API_SITE_KEY': 'university-lab',
                  'HYDROBOX_CAMERA_RELAY_ORIGIN': 'https://relay.example.invalid'}
        with patch.dict(main.os.environ, values, clear=True), patch.object(main, 'AuthenticationWindow') as core, \
                patch('views.api_application.APIAuthenticationWindow') as api:
            result = main.create_authentication_window()
        self.assertIs(result, api.return_value)
        api.assert_called_once()
        self.assertEqual(api.call_args.kwargs['relay_origin'], values['HYDROBOX_CAMERA_RELAY_ORIGIN'])
        core.assert_not_called()

    def test_partial_or_insecure_settings_fail_closed_before_core_constructor(self):
        import main
        for values in ({'HYDROBOX_API_SITE_KEY': 'university-lab'},
                       {'HYDROBOX_API_BASE_URL': 'http://api.example.invalid/api/v1',
                        'HYDROBOX_API_SITE_KEY': 'university-lab'}):
            with self.subTest(values=values), patch.dict(main.os.environ, values, clear=True), \
                    patch.object(main, 'AuthenticationWindow') as core:
                with self.assertRaises(ValueError):
                    main.create_authentication_window()
                core.assert_not_called()

    def test_no_shared_settings_preserves_only_explicit_development_legacy_path(self):
        import main
        with patch.dict(main.os.environ, {}, clear=True), patch.object(main, 'DEVELOPMENT_MODE', True), \
                patch.object(main, 'AuthenticationWindow') as core:
            self.assertIs(main.create_authentication_window(), core.return_value)

    def test_no_shared_settings_selects_unconfigured_shared_root_in_production(self):
        import main
        with patch.dict(main.os.environ, {}, clear=True), patch.object(main, 'DEVELOPMENT_MODE', False), \
                patch.object(main, 'AuthenticationWindow') as core, \
                patch('views.api_application.APIAuthenticationWindow') as api:
            self.assertIs(main.create_authentication_window(), api.return_value)
        api.assert_called_once_with(None, relay_origin=None, local_config=None)
        core.assert_not_called()


class UnconfiguredApplicationTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def wait(self, predicate):
        deadline = monotonic() + 5
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def test_production_without_settings_never_initializes_access_and_exits_without_core(self):
        import main
        factory = Mock(side_effect=AssertionError('API initialization forbidden without settings'))
        home = Mock(side_effect=AssertionError('Home forbidden without access'))
        with patch.object(QApplication, 'quit'), \
                patch.dict(main.os.environ, {}, clear=True), patch.object(main, 'DEVELOPMENT_MODE', False), \
                patch.object(main, 'AuthenticationWindow', side_effect=AssertionError('legacy root forbidden')), \
                patch.object(main, 'ApplicationControlRuntime', side_effect=AssertionError('Core forbidden')), \
                patch.object(main, 'request_safe_off') as safe_off, \
                patch('views.api_application.APIClient', side_effect=AssertionError('API client forbidden')):
            root = main.create_authentication_window()
            try:
                root._session_factory, root._home_factory = factory, home
                root.show()
                self.wait(lambda: root.phase == 'unconfigured')
                self.assertIn('configurar', root.status.text())
                self.assertIsNone(root.session)
                self.assertIsNone(root.login_dialog)
                self.assertIsNone(root.local_controller)
                self.assertIsNone(root.get_authenticated_session_token())
                self.assertTrue(root.local_button.isHidden())
                self.assertTrue(root.retry.isHidden())
                root._initialize()
                self.assertEqual(root.phase, 'unconfigured')
                factory.assert_not_called()
                home.assert_not_called()
                self.assertFalse(root._initializer.running)
                self.assertFalse(root._cleaner.running)
                main._shutdown_safely(root, reason='synthetic unconfigured exit')
                self.wait(lambda: root.closed)
                safe_off.assert_not_called()
            finally:
                root.request_exit()
                self.wait(lambda: root.closed)
                root.deleteLater()
                QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
                self.app.processEvents()
