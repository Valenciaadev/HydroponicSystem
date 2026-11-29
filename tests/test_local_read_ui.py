"""Explicit local recovery UI: synthetic client, no real secrets/I/O/control."""
from threading import Event, get_ident
from time import monotonic
import unittest
from unittest.mock import Mock, patch

from PyQt5.QtCore import QCoreApplication, QEvent, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from config.api import APIConfig
from config.local_read import LocalReadConfig
from controllers.local_read_controller import LocalReadController
from services.api_session import APIHumanSession
from services.local_read_client import LocalPrincipal, LocalReadError, _snapshot
from tests.test_local_read_client import snapshot, PASSWORD, PRINCIPAL
from views.api_application import APIAuthenticationWindow
from views.local_read_dialog import LocalReadDialog


CONFIG = LocalReadConfig("/run/hydrobox/read.sock", 1000)


class Client:
    def __init__(self):
        self.calls, self.threads, self.closed = [], [], False
        self.login_gate, self.read_gate = Event(), Event()
        self.login_gate.set()
        self.read_gate.set()
        self.login_started, self.read_started = Event(), Event()
        self.error = None

    def login(self, password):
        self.calls.append("login")
        self.threads.append(get_ident())
        self.login_started.set()
        if not self.login_gate.wait(4):
            raise AssertionError("test login gate not released")
        if self.closed:
            raise LocalReadError("cancelled")
        return LocalPrincipal(PRINCIPAL)

    def snapshot(self):
        self.calls.append("snapshot")
        self.threads.append(get_ident())
        self.read_started.set()
        if not self.read_gate.wait(4):
            raise AssertionError("test read gate not released")
        if self.error is not None:
            raise self.error
        if self.closed:
            raise LocalReadError("cancelled")
        return _snapshot(snapshot())

    def close(self):
        self.closed = True


class LocalReadConfigTests(unittest.TestCase):
    def test_explicit_pair_without_discovery_defaults_or_uid_coercion(self):
        self.assertIsNone(LocalReadConfig.from_environment({}))
        self.assertEqual(LocalReadConfig.from_environment({"HYDROBOX_LOCAL_READ_SOCKET": CONFIG.socket_path,
                         "HYDROBOX_LOCAL_READ_SERVER_UID": "1000"}), CONFIG)
        for values in ({"HYDROBOX_LOCAL_READ_SOCKET": CONFIG.socket_path},
                       {"HYDROBOX_LOCAL_READ_SERVER_UID": "1000"},
                       {"HYDROBOX_LOCAL_READ_SOCKET": CONFIG.socket_path, "HYDROBOX_LOCAL_READ_SERVER_UID": "-1"},
                       {"HYDROBOX_LOCAL_READ_SOCKET": CONFIG.socket_path, "HYDROBOX_LOCAL_READ_SERVER_UID": "01"}):
            with self.assertRaises(ValueError):
                LocalReadConfig.from_environment(values)
        for path, uid in (("relative", 1000), ("/run/../read", 1000), ("/\0read", 1000),
                          ("/" + "a" * 108, 1000), ("/path", True), ("/path", "1000")):
            with self.assertRaises(ValueError):
                LocalReadConfig(path, uid)

    def test_main_selects_same_lifecycle_owner_for_explicit_local_only(self):
        import main
        values = {"HYDROBOX_LOCAL_READ_SOCKET": CONFIG.socket_path, "HYDROBOX_LOCAL_READ_SERVER_UID": "1000"}
        with patch.dict(main.os.environ, values, clear=True), \
                patch("views.api_application.APIAuthenticationWindow") as root, \
                patch("main.AuthenticationWindow") as core:
            self.assertIs(main.create_authentication_window(), root.return_value)
            root.assert_called_once_with(None, relay_origin=None, local_config=CONFIG)
            core.assert_not_called()

    def test_invalid_local_settings_do_not_silently_select_legacy(self):
        import main
        with patch.dict(main.os.environ, {"HYDROBOX_LOCAL_READ_SOCKET": "relative"}, clear=True), \
                patch("main.AuthenticationWindow") as core:
            with self.assertRaises(ValueError):
                main.create_authentication_window()
            core.assert_not_called()


class LocalReadUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.clients, self.controllers, self.dialogs, self.roots = [], [], [], []
        self.factory_threads = []
        self.quit = patch.object(QApplication, "quit")
        self.quit.start()

    def wait(self, predicate, seconds=4):
        deadline = monotonic() + seconds
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def factory(self, config):
        self.assertEqual(config, CONFIG)
        self.factory_threads.append(get_ident())
        client = Client()
        self.clients.append(client)
        return client

    def controller(self, **kwargs):
        controller = LocalReadController(CONFIG, client_factory=kwargs.pop("client_factory", self.factory), **kwargs)
        self.controllers.append(controller)
        return controller

    def dialog(self, controller=None):
        controller = controller or self.controller()
        dialog = LocalReadDialog(controller)
        self.dialogs.append(dialog)
        dialog.show()
        return dialog

    def root(self, **kwargs):
        config = kwargs.pop("config", None)
        root = APIAuthenticationWindow(config, local_config=CONFIG,
            local_client_factory=self.factory, **kwargs)
        self.roots.append(root)
        root.show()
        return root

    def tearDown(self):
        for client in self.clients:
            client.login_gate.set()
            client.read_gate.set()
        for dialog in self.dialogs:
            dialog.reject()
        for controller in self.controllers:
            controller.close()
            self.wait(lambda: not controller.busy)
        for root in self.roots:
            root.request_exit()
            self.wait(lambda: root.closed)
            root.deleteLater()
        for dialog in self.dialogs:
            dialog.deleteLater()
        for controller in self.controllers:
            controller.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.app.processEvents()
        self.quit.stop()

    def test_form_clears_password_and_reads_automatically_off_qt_without_refresh_button(self):
        dialog = self.dialog()
        dialog.password.setText(PASSWORD)
        dialog.submit.click()
        self.assertEqual(dialog.password.text(), "")
        self.wait(lambda: dialog.controller.snapshot is not None)
        client = self.clients[0]
        self.wait(lambda: client.calls.count("snapshot") >= 2)
        self.assertEqual(dialog.readings.rowCount(), 12)
        self.assertEqual(dialog.readings.item(0, 1).text(), "Sin lectura")
        self.assertIn("Última respuesta", dialog.timestamp.text())
        self.assertFalse(dialog.login_area.isVisible())
        self.assertFalse(dialog.isFullScreen())
        self.assertTrue(dialog.back.isVisible())
        self.assertTrue(all(t != get_ident() for t in self.factory_threads + client.threads))
        self.assertEqual(client.calls.count("login"), 1)

    def test_queued_login_cancellation_drops_secret_and_never_constructs_client(self):
        controller = self.controller()
        with patch("views.background.QThreadPool.globalInstance") as pool:
            self.assertTrue(controller.submit(PASSWORD))
            attempt = controller._attempt
            job = controller._reader._job
            controller.close()
            self.assertIsNone(attempt._password)
            job.run()
            self.wait(lambda: not controller.busy)
            self.assertEqual(self.clients, [])
            pool.return_value.start.assert_called_once()

    def test_close_during_factory_prevents_password_from_reaching_created_client(self):
        started, release = Event(), Event()
        client = Client()
        self.clients.append(client)
        def factory(_config):
            started.set()
            release.wait(3)
            return client
        controller = self.controller(client_factory=factory)
        try:
            controller.submit(PASSWORD)
            self.wait(started.is_set)
            controller.close()
            self.assertTrue(controller.busy)
        finally:
            release.set()
        self.wait(lambda: not controller.busy)
        self.assertTrue(client.closed)
        self.assertEqual(client.calls, [])

    def test_close_during_login_or_read_cannot_restore_snapshot_or_principal(self):
        for operation in ("login", "snapshot"):
            client = Client()
            self.clients.append(client)
            gate = client.login_gate if operation == "login" else client.read_gate
            started = client.login_started if operation == "login" else client.read_started
            gate.clear()
            controller = self.controller(client_factory=lambda _: client)
            controller.submit(PASSWORD)
            self.wait(started.is_set)
            self.assertFalse(controller.submit(PASSWORD))
            self.assertFalse(controller.refresh())
            controller.close()
            self.assertTrue(controller.busy)
            gate.set()
            self.wait(lambda: not controller.busy)
            self.assertEqual(controller.phase, "closed")
            self.assertIsNone(controller.snapshot)
            self.assertIsNone(controller.principal)

    def test_read_failure_clears_values_stops_polling_and_does_not_relogin(self):
        controller = self.controller()
        controller.submit(PASSWORD)
        self.wait(lambda: controller.snapshot is not None and not controller.busy)
        client = self.clients[0]
        client.error = RuntimeError("private-field-not-for-display")
        controller.refresh()
        self.wait(lambda: controller.phase == "error" and not controller.busy)
        self.assertIsNone(controller.snapshot)
        self.assertIsNone(controller.principal)
        self.assertFalse(controller._poll.isActive())
        self.assertNotIn("private-field", controller.message)
        self.assertEqual(client.calls.count("login"), 1)
        self.assertTrue(client.closed)

    def test_hide_retires_dialog_and_cannot_cancel_a_later_controller(self):
        dialog = self.dialog()
        controller = dialog.controller
        dialog.hide()
        self.assertEqual(controller.phase, "closed")
        dialog.password.setText(PASSWORD)
        dialog._submit()
        self.assertEqual(self.clients, [])

    def test_existing_and_new_dialogs_follow_all_palettes_without_losing_input(self):
        from views.theme import PALETTES, apply_application_theme, palette_colors
        # Main applies the theme before constructing widgets. Exercise that
        # order, rather than installing the application's first filter late.
        with patch("views.theme.ui_preferences", return_value={"font_percent": 100, "contrast": False, "palette": "hydrobox"}):
            apply_application_theme(self.app)
        dialog = self.dialog()
        dialog.password.setText("not submitted synthetic text")
        try:
            for key in PALETTES:
                prefs = {"font_percent": 100, "contrast": False, "palette": key}
                with patch("views.theme.ui_preferences", return_value=prefs):
                    apply_application_theme(self.app)
                self.app.processEvents()
                self.assertEqual(dialog.password.text(), "not submitted synthetic text")
                self.assertIn(palette_colors(prefs)["primary"], dialog.submit.styleSheet())
                new_dialog = self.dialog()
                self.app.processEvents()
                self.assertIn(palette_colors(prefs)["primary"], new_dialog.submit.styleSheet())
                new_dialog.reject()
                self.assertGreater(dialog.back.geometry().top(), dialog.password.geometry().top())
                self.assertLessEqual(dialog.back.geometry().bottom(), dialog.height())
        finally:
            with patch("views.theme.ui_preferences", return_value={"font_percent": 100, "contrast": False, "palette": "hydrobox"}):
                apply_application_theme(self.app)

    def test_local_only_root_avoids_api_and_core_and_drains_started_read_on_exit(self):
        import main
        with patch("main.request_safe_off") as off, patch("main.ApplicationControlRuntime") as core:
            root = self.root()
            self.wait(lambda: root.phase == "local_available")
            root.local_button.click()
            dialog = root.local_dialog
            dialog.password.setText(PASSWORD)
            dialog.submit.click()
            self.wait(lambda: root.local_controller.snapshot is not None and not root.local_controller.busy)
            client = self.clients[0]
            client.read_started.clear()
            client.read_gate.clear()
            root.local_controller.refresh()
            self.wait(client.read_started.is_set)
            main._shutdown_safely(root)
            self.assertFalse(root.closed)
            self.assertEqual(root.phase, "draining")
            QTimer.singleShot(60, client.read_gate.set)
            root.wait_for_shutdown()
            self.assertTrue(root.closed)
            self.assertIsNone(root.home)
            self.assertIsNone(root.local_controller)
            off.assert_not_called()
            core.assert_not_called()

    def test_api_login_switch_is_explicit_and_returns_without_api_authentication(self):
        api_config = APIConfig("https://api.example.invalid/api/v1", "lab")
        api = Mock()
        api.config = api_config
        session = APIHumanSession(api)
        root = self.root(config=api_config, session_factory=lambda _: session)
        self.wait(lambda: root.phase == "login")
        root.login_dialog.password.setText("do-not-transfer-this-API-secret")
        root.login_dialog.local_button.click()
        self.assertEqual(root.phase, "local_read")
        self.assertIsNone(root.login_dialog)
        self.assertEqual(root.local_dialog.password.text(), "")
        root.local_dialog.reject()
        self.wait(lambda: root.phase == "login")
        self.assertIsNone(root.local_controller)
        self.assertIsNone(root.home)
        api.issue.assert_not_called()
        api.logout.assert_not_called()

    def test_local_only_logout_returns_to_explicit_choice_not_api_form(self):
        root = self.root()
        self.wait(lambda: root.phase == "local_available")
        root.local_button.click()
        root.request_logout()
        self.wait(lambda: root.phase == "local_available")
        self.assertIsNone(root.local_controller)
        self.assertIsNone(root.login_dialog)
        self.assertIsNone(root.session)

    def test_api_preparation_failure_never_auto_logs_in_local_but_keeps_explicit_entry(self):
        api_config = APIConfig("https://api.example.invalid/api/v1", "lab")
        root = self.root(config=api_config, session_factory=Mock(side_effect=RuntimeError("private")))
        self.wait(lambda: root.phase == "initialization_failed")
        self.assertIsNone(root.local_controller)
        self.assertEqual(self.clients, [])
        root.local_button.click()
        self.assertEqual(root.phase, "local_read")
        self.assertTrue(root.local_dialog.isVisible())


if __name__ == "__main__":
    unittest.main()
