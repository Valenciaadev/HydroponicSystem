"""Opt-in policy reads use the existing Qt/background/session lifecycle."""
from dataclasses import replace
from threading import Event, get_ident
from time import monotonic
import unittest

from PyQt5.QtCore import QCoreApplication, QEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from config.local_read import LocalReadConfig
from controllers.local_read_controller import LocalReadController, create_local_client
from services.local_policy_client import LocalPolicyClient, LocalPolicyPage, POLICY_SCOPE
from services.local_read_client import LocalCameraControlClient, LocalControlClient, LocalPrincipal, LocalReadError, SCOPES
from tests.test_local_read_client import PASSWORD, PRINCIPAL, snapshot
from services.local_read_client import _snapshot

CONFIG = LocalReadConfig('/run/hydrobox/read.sock', 1000, policies_enabled=True)


class Client:
    def __init__(self):
        self.calls, self.threads = [], []
        self.closed = False
        self.scopes = (*SCOPES, POLICY_SCOPE)
        self.entered, self.gate = Event(), Event()
        self.gate.set()
        self.failure = None

    def login(self, password):
        return LocalPrincipal(PRINCIPAL, self.scopes)

    def snapshot(self):
        return _snapshot(snapshot())

    def policy_page(self, collection, **cursor):
        self.calls.append((collection, cursor))
        self.threads.append(get_ident())
        self.entered.set()
        if not self.gate.wait(3):
            raise AssertionError('fixture barrier was not released')
        if self.failure is not None:
            raise LocalReadError(self.failure)
        # Intentionally can finish after close; controller must discard it.
        return LocalPolicyPage(collection, 'a'*64, (), None)

    def close(self):
        self.closed = True
        self.gate.set()


class LocalPolicyControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.client = Client()
        self.controller = LocalReadController(CONFIG, client_factory=lambda _: self.client)
        self.addCleanup(self.cleanup)

    def until(self, predicate):
        deadline = monotonic()+4
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def cleanup(self):
        self.client.gate.set()
        self.controller.close()
        self.until(lambda: not self.controller.busy)
        self.controller.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def login(self):
        self.controller.submit(PASSWORD)
        self.until(lambda: self.controller.snapshot is not None and not self.controller.busy)
        self.controller._poll.stop()

    def test_opt_in_is_strict_and_selects_v4_without_changing_old_defaults(self):
        env = dict(HYDROBOX_LOCAL_READ_SOCKET=CONFIG.socket_path, HYDROBOX_LOCAL_READ_SERVER_UID='1000')
        self.assertFalse(LocalReadConfig.from_environment(env).policies_enabled)
        self.assertEqual(LocalReadConfig.from_environment({**env, 'HYDROBOX_LOCAL_POLICIES_ENABLED': '1'}), CONFIG)
        for value in ('true', '', '2', 1, True):
            with self.subTest(value=value), self.assertRaises(ValueError):
                LocalReadConfig.from_environment({**env, 'HYDROBOX_LOCAL_POLICIES_ENABLED': value})
        with self.assertRaises(ValueError):
            LocalReadConfig.from_environment({'HYDROBOX_LOCAL_POLICIES_ENABLED': '1'})
        for config, kind in ((CONFIG, LocalPolicyClient),
                             (replace(CONFIG, policies_enabled=False), LocalControlClient),
                             (LocalReadConfig(CONFIG.socket_path, 1000, '/run/camera/preview.sock', 1001),
                              LocalCameraControlClient)):
            client = create_local_client(config)
            self.addCleanup(client.close)
            self.assertIs(type(client), kind)

    def test_page_reads_share_single_slot_off_qt_and_keep_sensor_snapshot(self):
        self.login()
        old_snapshot = self.controller.snapshot
        self.client.gate.clear()
        self.assertTrue(self.controller.request_policies('automations'))
        self.until(self.client.entered.is_set)
        self.assertFalse(self.controller.refresh())
        self.assertFalse(self.controller.request_policies('smart_rules'))
        self.assertNotEqual(self.client.threads, [get_ident()])
        # The Qt loop remains responsive while the one worker is blocked.
        self.app.processEvents()
        self.client.gate.set()
        self.until(lambda: not self.controller.busy)
        self.assertIs(self.controller.snapshot, old_snapshot)
        self.assertEqual(self.controller.phase, 'active')
        self.assertEqual(set(self.controller.policy_pages), {'automations'})
        self.assertEqual(self.client.calls, [('automations', dict(after=None, revision=None))])

    def test_missing_scope_or_inactive_session_never_requests_data(self):
        self.assertFalse(self.controller.request_policies('automations'))
        self.client.scopes = SCOPES
        self.login()
        self.assertFalse(self.controller.policies_available)
        self.assertFalse(self.controller.request_policies('automations'))
        self.assertEqual(self.client.calls, [])

    def test_changed_discards_only_that_collection_and_preserves_authenticated_session(self):
        self.login()
        self.controller.request_policies('automations')
        self.until(lambda: not self.controller.busy)
        self.controller.request_policies('smart_rules')
        self.until(lambda: not self.controller.busy)
        self.client.failure = 'changed'
        self.controller.request_policies('automations')
        self.until(lambda: not self.controller.busy)
        self.assertEqual(set(self.controller.policy_pages), {'smart_rules'})
        self.assertEqual(self.controller.phase, 'active')
        self.assertFalse(self.client.closed)
        self.assertIsNotNone(self.controller.snapshot)
        self.client.failure = None
        self.controller.request_policies('automations')
        self.until(lambda: not self.controller.busy)
        self.assertIn('automations', self.controller.policy_pages)

    def test_close_during_read_discards_page_and_clears_session_data(self):
        self.login()
        self.client.gate.clear()
        self.controller.request_policies('automations')
        self.until(self.client.entered.is_set)
        self.controller.close()
        self.until(lambda: not self.controller.busy)
        self.assertEqual(self.controller.phase, 'closed')
        self.assertEqual(self.controller.policy_pages, {})
        self.assertEqual(self.controller.policy_messages, {})
        self.assertIsNone(self.controller.principal)

    def test_permission_failure_clears_all_local_data_without_retry(self):
        self.login()
        self.client.failure = 'denied'
        self.controller.request_policies('automations')
        self.until(lambda: not self.controller.busy)
        self.assertEqual(self.controller.phase, 'error')
        self.assertTrue(self.client.closed)
        self.assertIsNone(self.controller.snapshot)
        self.assertEqual(self.controller.policy_pages, {})
        self.assertEqual(len(self.client.calls), 1)
