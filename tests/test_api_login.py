"""Prepared unified login, synthetic API only; no local accounts/DB/network."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from dataclasses import replace
from pathlib import Path
from threading import Event, get_ident
import time
import unittest
from unittest.mock import Mock, PropertyMock, patch

from PyQt5.QtCore import QCoreApplication, QEvent, QThreadPool, QTimer, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QComboBox

from config.api import APIConfig
from controllers.api_login_controller import APILoginController
from services.api_client import APIClient, APIError, APIPrincipal, TokenPair
from services.api_login_attempt import APILoginAttempt
from services.api_session import APIHumanSession
from views.api_login_dialog import APILoginDialog
from tests.test_camera_api import PRINCIPAL_DATA, TOKEN_DATA


CONFIG = APIConfig("https://api.example.invalid/api/v1", "university-lab")
PRINCIPAL = APIPrincipal("aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee", "API User",
                         "api@example.invalid", "operator", (CONFIG.site_key,),
                         ("profile:read",))


class APILoginAttemptTests(unittest.TestCase):
    def test_cancelled_queued_attempt_drops_credentials_and_does_not_call_service(self):
        session = Mock()
        attempt = APILoginAttempt(session, 7, "api@example.invalid", "synthetic-password")
        self.assertNotIn("synthetic", repr(attempt))
        attempt.cancel()
        self.assertIsNone(attempt._credentials)
        with self.assertRaises(APIError) as caught:
            attempt.run()
        self.assertEqual(caught.exception.code, "cancelled")
        session.sign_in.assert_not_called()

    def test_attempt_is_single_use_and_releases_queued_credentials(self):
        session = Mock()
        session.sign_in.return_value = PRINCIPAL
        attempt = APILoginAttempt(session, 7, "api@example.invalid", "synthetic-password")
        self.assertIs(attempt.run(), PRINCIPAL)
        self.assertIsNone(attempt._credentials)
        session.sign_in.assert_called_once_with("api@example.invalid", "synthetic-password",
                                                expected_generation=7)
        with self.assertRaises(APIError):
            attempt.run()


class APILoginTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.api = Mock()
        self.api.config = CONFIG
        self.api.issue.return_value = TokenPair("synthetic-access", 1900,
                                               "synthetic-refresh", 10000)
        self.api.principal.return_value = PRINCIPAL
        self.session = APIHumanSession(self.api, clock=lambda: 1000)
        self.controller = APILoginController(self.session)
        self.events = []
        self.controller.authenticated.connect(self.events.append)
        self.dialog = APILoginDialog(self.controller)
        self.dialog.show()
        self.app.processEvents()

    def tearDown(self):
        self.controller.cancel()
        self.wait(lambda: not self.controller.busy)
        self.dialog.close()
        self.dialog.deleteLater()
        self.controller.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def wait(self, predicate, seconds=3):
        deadline = time.monotonic() + seconds
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(10)
        self.assertTrue(predicate())

    def submit(self):
        self.dialog.email.setText("api@example.invalid")
        self.dialog.password.setText("synthetic-password")
        self.dialog.submit.click()
        self.assertEqual(self.dialog.password.text(), "")

    def test_both_roles_use_one_form_and_keep_server_uuid_not_core_id(self):
        for role in ("operator", "administrator"):
            with self.subTest(role=role):
                self.api.principal.return_value = replace(PRINCIPAL, role_key=role)
                self.assertTrue(self.controller.submit("api@example.invalid", "synthetic-password"))
                self.wait(lambda: not self.controller.busy)
                self.assertEqual(self.events[-1].role_key, role)
                self.assertEqual(self.events[-1].principal_uuid, PRINCIPAL.principal_uuid)
                self.assertFalse(hasattr(self.events[-1], "id"))
                self.assertEqual(self.dialog.result(), self.dialog.Accepted)
                self.assertEqual(self.dialog.findChildren(QComboBox), [])
                self.controller.cancel()
                self.wait(lambda: not self.controller.busy)
                if role == "operator":
                    self.dialog.deleteLater()
                    QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
                    self.dialog = APILoginDialog(self.controller)
                    self.dialog.show()

    def test_tls_auth_and_cleanup_are_not_executed_on_qt(self):
        main = get_ident()
        threads = []
        def issue(*args):
            threads.append(get_ident())
            return self.api.issue.return_value
        def principal(*args):
            threads.append(get_ident())
            return PRINCIPAL
        def logout(*args):
            threads.append(get_ident())
        self.api.issue.side_effect = issue
        self.api.principal.side_effect = principal
        self.api.logout.side_effect = logout
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.controller.cancel()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(len(threads), 3)
        self.assertTrue(all(thread != main for thread in threads))

    def test_success_does_not_request_camera_and_form_disposal_keeps_same_session(self):
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.assertIs(self.controller.session, self.session)
        self.assertIs(self.dialog.principal, self.session.principal)
        self.api.create.assert_not_called()
        self.dialog.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.assertIs(self.session.principal, PRINCIPAL)
        self.api.logout.assert_not_called()
        # Replace deleted form only for normal fixture teardown.
        self.dialog = APILoginDialog(self.controller)

    def test_disposing_an_accepted_form_does_not_log_out_its_transferred_session(self):
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.dialog.reject()
        self.dialog.close()
        self.assertIs(self.session.principal, PRINCIPAL)
        self.api.logout.assert_not_called()

    def test_form_with_real_shared_adapter_uses_token_and_me_without_core_or_camera(self):
        transport = Mock()
        def request(method, url, **kwargs):
            if url.endswith("/auth/token"):
                return TOKEN_DATA
            if url.endswith("/me"):
                return {**PRINCIPAL_DATA, "scopes": ["profile:read"]}
            if url.endswith("/auth/logout"):
                return None
            raise AssertionError("Unexpected endpoint")
        transport.request.side_effect = request
        self.session.api = APIClient(CONFIG, transport)
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.dialog.result(), self.dialog.Accepted)
        self.assertEqual(self.events[-1].principal_uuid, PRINCIPAL_DATA["principal_uuid"])
        self.assertEqual([call.args for call in transport.request.call_args_list], [
            ("POST", CONFIG.base_url + "/auth/token"), ("GET", CONFIG.base_url + "/me")])
        self.assertEqual(transport.request.call_args_list[0].kwargs["payload"]["device_name"],
                         "HydroBox Desktop")

    def test_invalid_credentials_remain_safe_and_allow_explicit_retry(self):
        self.api.issue.side_effect = APIError("unauthorized")
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.assertNotEqual(self.dialog.result(), self.dialog.Accepted)
        self.assertIn("incorrectos", self.dialog.feedback.text())
        self.assertTrue(self.dialog.submit.isEnabled())
        self.assertEqual(self.events, [])
        self.api.issue.side_effect = None
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.dialog.result(), self.dialog.Accepted)

    def test_unknown_error_is_not_rendered_or_retried_automatically(self):
        self.api.issue.side_effect = RuntimeError("password=private SQL host")
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.assertNotIn("private", self.dialog.feedback.text())
        self.assertNotIn("SQL", self.dialog.feedback.text())
        self.assertEqual(self.events, [])
        self.api.issue.assert_called_once()

    def test_empty_fields_do_not_start_a_job(self):
        for email, password in (("", "synthetic"), ("api@example.invalid", "")):
            self.assertFalse(self.controller.submit(email, password))
        self.assertFalse(self.controller.busy)
        self.api.issue.assert_not_called()

    def test_recovery_opens_existing_web_broker_without_credentials_or_api_requests(self):
        self.dialog.email.setText('api@example.invalid')
        self.dialog.password.setText('synthetic-password')
        with patch('views.api_login_dialog.QDesktopServices.openUrl', return_value=True) as opening:
            self.dialog.recover_button.click()
        self.assertEqual(opening.call_args.args[0].toString(), 'https://api.example.invalid/forgot-password')
        self.assertEqual(self.dialog.password.text(), '')
        self.assertEqual(self.dialog.email.text(), 'api@example.invalid')
        self.assertTrue(self.dialog.isVisible())
        self.api.issue.assert_not_called()
        self.api.logout.assert_not_called()

    def test_recovery_preserves_the_laravel_deployment_prefix(self):
        config = APIConfig('https://api.example.invalid/hydrobox/api/v1', 'university-lab')
        self.assertEqual(config.password_recovery_url, 'https://api.example.invalid/hydrobox/forgot-password')

    def test_recovery_cannot_interrupt_an_inflight_login(self):
        with patch.object(APILoginController, 'busy', new_callable=PropertyMock, return_value=True), \
                patch('views.api_login_dialog.QDesktopServices.openUrl') as opening:
            self.dialog._render()
            self.assertFalse(self.dialog.recover_button.isEnabled())
            self.dialog._recover_password()
        opening.assert_not_called()
        self.api.issue.assert_not_called()

    def test_recovery_reports_browser_failure_without_echoing_inputs(self):
        self.dialog.password.setText('synthetic-private-password')
        with patch('views.api_login_dialog.QDesktopServices.openUrl', return_value=False):
            self.dialog.recover_button.click()
        self.assertIn('No se pudo abrir', self.dialog.feedback.text())
        self.assertNotIn('synthetic-private', self.dialog.feedback.text())
        self.assertEqual(self.dialog.password.text(), '')

    def test_finished_form_cannot_open_recovery_for_a_new_login(self):
        self.submit()
        self.wait(lambda: not self.controller.busy)
        with patch('views.api_login_dialog.QDesktopServices.openUrl') as opening:
            self.dialog._recover_password()
        opening.assert_not_called()

    def test_double_click_does_not_queue_another_login(self):
        entered, release = Event(), Event()
        def issue(*args):
            entered.set()
            release.wait(3)
            return self.api.issue.return_value
        self.api.issue.side_effect = issue
        try:
            self.submit()
            self.assertTrue(entered.wait(1))
            self.assertFalse(self.controller.submit("api@example.invalid", "other"))
            self.assertFalse(self.dialog.submit.isEnabled())
            heartbeat = []
            QTimer.singleShot(0, lambda: heartbeat.append(True))
            QTest.qWait(10)
            self.assertEqual(heartbeat, [True])
        finally:
            release.set()
        self.wait(lambda: not self.controller.busy)
        self.api.issue.assert_called_once()

    def test_cancel_queued_login_forgets_password_and_no_api_call_occurs(self):
        operations = []
        with patch.object(self.controller._reader, "start",
                          side_effect=lambda op, *callbacks: operations.append(op) or True):
            self.submit()
        attempt = self.controller._attempt
        self.dialog.reject()
        self.assertIsNone(attempt._credentials)
        with self.assertRaises(APIError):
            operations[0]()
        self.api.issue.assert_not_called()
        self.assertEqual(self.events, [])

    def test_cancel_during_issue_discards_late_login_and_revokes_in_worker(self):
        entered, release = Event(), Event()
        def issue(*args):
            entered.set()
            release.wait(3)
            return self.api.issue.return_value
        self.api.issue.side_effect = issue
        try:
            self.submit()
            self.assertTrue(entered.wait(1))
            self.dialog.reject()
            self.assertTrue(self.controller.busy)
            self.assertIsNone(self.session.principal)
        finally:
            release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNone(self.session.principal)
        self.assertEqual(self.events, [])
        self.api.logout.assert_called_once_with("synthetic-access")

    def test_deleting_inflight_form_does_not_leave_an_authenticated_session(self):
        entered, release = Event(), Event()
        def principal(*args):
            entered.set()
            release.wait(3)
            return PRINCIPAL
        self.api.principal.side_effect = principal
        try:
            self.submit()
            self.assertTrue(entered.wait(1))
            self.dialog.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.assertTrue(self.controller.busy)
        finally:
            release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNone(self.session.principal)
        self.assertEqual(self.events, [])
        self.api.logout.assert_called_once()
        self.dialog = APILoginDialog(self.controller)

    def test_hide_discards_a_login_already_issued_before_qt_delivery(self):
        self.submit()
        self.assertTrue(QThreadPool.globalInstance().waitForDone(3000))
        self.assertIsNotNone(self.session.principal)
        self.dialog.hide()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNone(self.session.principal)
        self.assertEqual(self.events, [])
        self.api.logout.assert_called_once()

    def test_role_site_denial_does_not_emit_a_principal(self):
        self.api.principal.side_effect = APIError("forbidden")
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events, [])
        self.assertIsNone(self.session.principal)
        self.assertIn("sitio", self.dialog.feedback.text())
        self.api.logout.assert_called_once()

    def test_cleanup_failure_is_visible_and_does_not_restore_identity(self):
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.api.logout.side_effect = APIError()
        self.controller.cancel()
        self.wait(lambda: not self.controller.busy)
        self.assertIn("no confirmado", self.controller.message)
        self.assertIsNone(self.session.principal)
        self.api.logout.assert_called_once()

    def test_disposed_hidden_form_cannot_cancel_the_next_forms_login(self):
        old = self.dialog
        old.hide()
        self.dialog = APILoginDialog(self.controller)
        self.dialog.show()
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(len(self.events), 1)
        old.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.assertIs(self.session.principal, PRINCIPAL)
        self.api.logout.assert_not_called()

    def test_an_existing_api_identity_is_not_replaced_with_another_login(self):
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.assertFalse(self.controller.submit("other@example.invalid", "different"))
        self.assertIs(self.session.principal, PRINCIPAL)
        self.api.issue.assert_called_once()

    def test_reentry_after_foreground_delivery_cannot_publish_malformed_identity(self):
        with patch.object(self.session, "sign_in", return_value={"id": 7, "role": "admin"}):
            self.submit()
            self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events, [])
        self.assertIsNone(self.session.principal)
        self.assertIn("establecer", self.dialog.feedback.text())

    def test_cleanup_keeps_busy_and_does_not_admit_new_credentials(self):
        self.submit()
        self.wait(lambda: not self.controller.busy)
        entered, release = Event(), Event()
        def logout(*args):
            entered.set()
            release.wait(3)
        self.api.logout.side_effect = logout
        try:
            self.controller.cancel()
            self.assertTrue(entered.wait(1))
            self.assertTrue(self.controller.busy)
            self.assertFalse(self.controller.submit("api@example.invalid", "synthetic-password"))
            self.controller.cancel()
        finally:
            release.set()
        self.wait(lambda: not self.controller.busy)
        self.api.logout.assert_called_once()

    def test_changed_signal_reentrancy_cannot_emit_a_cancelled_identity(self):
        def cancel_on_ready():
            if self.controller.message == "Sesión API iniciada.":
                self.controller.cancel()
        self.controller.changed.connect(cancel_on_ready)
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events, [])
        self.assertIsNone(self.session.principal)

    def test_endpoint_and_feedback_are_plain_text_and_password_is_masked(self):
        self.assertEqual(self.dialog.endpoint.textFormat(), Qt.PlainText)
        self.assertEqual(self.dialog.feedback.textFormat(), Qt.PlainText)
        self.assertEqual(self.dialog.password.echoMode(), self.dialog.password.Password)
        self.assertEqual(self.dialog.findChildren(QComboBox), [])
        self.assertIn(CONFIG.site_key, self.dialog.endpoint.text())

    def test_preparation_does_not_select_api_login_in_main_or_import_core(self):
        root = Path(__file__).resolve().parents[1]
        main = (root / "main.py").read_text(encoding="utf-8")
        self.assertNotIn("APILoginDialog", main)
        self.assertNotIn("APILoginController", main)
        for path in ("controllers/api_login_controller.py", "services/api_login_attempt.py",
                     "views/api_login_dialog.py"):
            source = (root / path).read_text(encoding="utf-8")
            for forbidden in ("UserRepository", "auth_controller", "set_authenticated_user",
                              "QSettings", "os.environ"):
                self.assertNotIn(forbidden, source)


if __name__ == "__main__":
    unittest.main()
