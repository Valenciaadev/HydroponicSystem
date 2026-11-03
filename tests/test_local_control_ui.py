from dataclasses import replace
from threading import Event, get_ident
from time import monotonic
import unittest

from PyQt5.QtCore import Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from config.local_read import LocalReadConfig
from controllers.local_read_controller import LocalReadController
from services.local_read_client import CONTROL_SCOPE, SCOPES, LocalAuthority, LocalCommand, LocalPrincipal, LocalReadError, _snapshot
from tests.test_local_read_client import snapshot, PASSWORD, PRINCIPAL
from views.local_read_dialog import LocalReadDialog


class ControlClient:
    def __init__(self, shared, *, read_only=False):
        self.shared, self.read_only = shared, read_only
        self.closed, self.known = False, False
        self.gate = Event()
        self.gate.set()
        self.started = Event()
        self.calls, self.status_calls, self.threads = [], [], []
        self.error = None

    def login(self, password):
        return LocalPrincipal(PRINCIPAL, SCOPES if self.read_only else (*SCOPES, CONTROL_SCOPE))

    def snapshot(self):
        self.threads.append(get_ident())
        data = _snapshot(snapshot())
        return replace(data, authority=tuple(LocalAuthority(k, 'automatic', 0, 'not_required')
                       for k in ('fan', 'led_lamp', 'water_pump')),
                       command=self.shared.get('command') if self.known else None)

    def set_state(self, identifier, actuator, state):
        self.calls.append((identifier, actuator, state))
        self.threads.append(get_ident())
        self.started.set()
        if not self.gate.wait(3):
            raise AssertionError('test gate was not released')
        if self.closed:
            raise LocalReadError('cancelled')
        if self.error != 'blocked':
            self.shared['command'] = LocalCommand(identifier, actuator, state, 'received')
            self.known = True
        if self.error:
            raise LocalReadError(self.error)
        return self.shared['command']

    def command_status(self, identifier):
        self.status_calls.append(identifier)
        self.known = True
        return self.shared.get('command')

    def close(self):
        self.closed = True
        self.gate.set()


class LocalControlUITests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.clients, self.shared, self.controllers, self.dialogs = [], {}, [], []

    def factory(self, config):
        client = ControlClient(self.shared)
        self.clients.append(client)
        return client

    def wait(self, predicate):
        deadline = monotonic()+4
        while not predicate() and monotonic() < deadline:
            self.app.processEvents()
            QTest.qWait(5)
        self.assertTrue(predicate())

    def controller(self, factory=None):
        controller = LocalReadController(LocalReadConfig('/run/hydrobox/read.sock', 1000),
                                         client_factory=factory or self.factory)
        self.controllers.append(controller)
        controller.submit(PASSWORD)
        self.wait(lambda: controller.snapshot is not None and not controller.busy)
        return controller

    def tearDown(self):
        for controller in self.controllers:
            controller.close()
        for dialog in self.dialogs:
            dialog.reject()
        self.wait(lambda: not any(c.busy for c in self.controllers))

    def test_pending_on_uses_one_worker_and_never_paints_reported_on(self):
        controller = self.controller()
        dialog = LocalReadDialog(controller)
        self.dialogs.append(dialog)
        dialog.show()
        self.wait(dialog.isVisible)
        self.assertEqual({dialog.actuator_selector.itemData(i) for i in range(dialog.actuator_selector.count())},
                         {'fan', 'led_lamp', 'water_pump'})
        client = self.clients[0]
        client.gate.clear()
        QTest.mouseClick(dialog.turn_on, Qt.LeftButton)
        self.wait(client.started.is_set)
        QTest.mouseClick(dialog.turn_on, Qt.LeftButton)
        self.assertEqual(len(client.calls), 1)
        self.assertFalse(dialog.turn_off.isEnabled())
        client.gate.set()
        self.wait(lambda: controller.snapshot.command is not None and not controller.busy)
        self.assertIn('esperando confirmación', dialog.control_feedback.text())
        self.assertNotEqual(dialog.readings.item(6, 1).text(), 'Encendido')
        self.assertTrue(all(thread != get_ident() for thread in client.threads))

    def test_read_only_principal_cannot_use_controls(self):
        def factory(config):
            client = ControlClient(self.shared, read_only=True)
            self.clients.append(client)
            return client
        controller = self.controller(factory)
        self.assertFalse(controller.set_state('fan', 1))
        self.assertEqual(self.clients[0].calls, [])

    def test_blocked_write_keeps_session_and_refreshes_without_resubmitting(self):
        controller = self.controller()
        client = self.clients[0]
        client.error = 'blocked'
        self.assertTrue(controller.set_state('fan', 0))
        self.wait(lambda: not controller.busy)
        self.assertEqual(controller.phase, 'active')
        self.assertFalse(client.closed)
        self.assertEqual(len(client.calls), 1)
        self.assertIsNone(controller.pending_command_uuid)

    def test_lost_response_requires_explicit_login_and_reconciles_by_read_only_status(self):
        controller = self.controller()
        self.clients[0].error = 'timeout'
        controller.set_state('fan', 1)
        self.wait(lambda: controller.phase == 'error' and not controller.busy)
        pending = controller.pending_command_uuid
        self.assertIn('no se reenviará', controller.message)
        controller.submit(PASSWORD)
        self.wait(lambda: controller.phase == 'active' and controller.snapshot is not None and not controller.busy)
        self.assertEqual(self.clients[-1].status_calls, [pending])
        self.assertEqual(sum(len(c.calls) for c in self.clients), 1)
        self.assertEqual(controller.last_command.command_uuid, pending)

    def test_close_during_control_does_not_restore_late_results_or_send_off(self):
        controller = self.controller()
        client = self.clients[0]
        client.gate.clear()
        controller.set_state('led_lamp', 1)
        self.wait(client.started.is_set)
        controller.close()
        self.wait(lambda: not controller.busy)
        self.assertEqual(controller.phase, 'closed')
        self.assertIsNone(controller.last_command)
        self.assertEqual([call[2] for call in client.calls], [1])
