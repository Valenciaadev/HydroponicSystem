"""Process-owned API manual worker: synthetic network, Qt offscreen, no Core."""
from dataclasses import replace
from threading import Event, get_ident
from time import monotonic
import unittest
from unittest.mock import patch

from PyQt5.QtCore import QCoreApplication, QEvent, QObject, pyqtSlot
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QWidget

from controllers.api_control_controller import APIControlController
from services.api_client import APIError
from services.api_control import APIControlResult
from tests.test_api_control import ControlFixture, EXPIRES


class APIControlControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.f = ControlFixture()
        self.controller = APIControlController(self.f.session)
        self.events, self.threads, self.releases = [], [], []
        self.controller.completed.connect(self.events.append)
        original = self.f.request
        def request(method, url, **kwargs):
            self.threads.append(get_ident())
            return original(method, url, **kwargs)
        self.f.transport.request.side_effect = request

    def tearDown(self):
        for release in self.releases:
            release.set()
        self.wait(lambda: not self.controller.busy)
        self.controller.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def wait(self, predicate, seconds=4):
        deadline = monotonic() + seconds
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def submit(self, kind='command', **kwargs):
        options = {'expires_at': EXPIRES, **kwargs}
        if kind == 'command':
            return self.controller.request_set_state('fan', 0, **options)
        return self.controller.request_dose('flora_grow', 1.25, **options)

    def block(self, stage):
        entered, release = Event(), Event()
        self.releases.append(release)
        def hook(row):
            entered.set()
            if not release.wait(3):
                raise RuntimeError('Test worker was not released')
            return row
        setattr(self.f, stage + '_hook', hook)
        return entered, release

    def test_both_actions_use_same_process_owner_and_network_off_qt(self):
        self.assertIs(self.controller.parent(), self.app)
        self.assertIs(self.controller.session, self.f.session)
        self.assertIs(self.controller.service.client, self.f.client)
        for kind in ('command', 'dose'):
            self.assertTrue(self.submit(kind))
            self.wait(lambda: not self.controller.busy)
            self.assertEqual(self.controller.intent.kind, kind)
            self.assertEqual(self.controller.result.write_status, 'confirmed')
        self.assertEqual(len(self.events), 2)
        self.assertTrue(self.threads)
        self.assertTrue(all(thread != get_ident() for thread in self.threads))

    def test_presentation_admission_checks_role_scope_site_busy_and_closing_without_io(self):
        self.assertTrue(self.controller.can_submit('command:write'))
        self.assertFalse(self.controller.can_submit('unknown:write'))
        principal = self.f.session.principal
        for changed in (replace(principal, role_key='operator'), replace(principal, scopes=()),
                        replace(principal, site_keys=('other-site',))):
            self.f.session._principal = changed
            self.assertFalse(self.controller.can_submit('command:write'))
        self.f.session._principal = principal
        self.f.transport.request.assert_not_called()
        entered, release = self.block('post')
        self.submit()
        self.wait(entered.is_set)
        self.assertFalse(self.controller.can_submit('dosing:write'))
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.controller.close_admission()
        self.assertFalse(self.controller.can_submit('command:write'))

    def test_manual_validity_matches_web_five_minutes_without_network_or_run_duration(self):
        from datetime import datetime, timezone
        expiry = self.controller.manual_expiry()
        timestamp = datetime.strptime(expiry, '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).timestamp()
        self.assertEqual(timestamp - self.f.now, 300)
        self.f.transport.request.assert_not_called()

    def test_one_slot_for_command_and_dose_covers_post_and_reconciliation(self):
        for stage in ('post', 'get'):
            entered, release = self.block(stage)
            self.assertTrue(self.submit())
            self.wait(entered.is_set)
            self.assertTrue(self.controller.busy)
            self.assertFalse(self.submit())
            self.assertFalse(self.submit('dose'))
            release.set()
            self.wait(lambda: not self.controller.busy)
            setattr(self.f, stage + '_hook', None)
        self.assertEqual((len(self.f.calls('POST')), len(self.f.calls('GET'))), (2, 2))

    def test_view_detachment_does_not_abort_work_reconcile_or_shared_login(self):
        entered, release = self.block('post')
        self.assertTrue(self.submit('dose'))
        self.wait(entered.is_set)
        self.controller.discard_presentation()
        self.assertTrue(self.controller.busy)
        self.assertIsNone(self.controller.intent)
        self.assertFalse(self.submit())
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events, [])
        self.assertIsNone(self.controller.result)
        self.assertIsNotNone(self.f.session.principal)
        self.assertEqual((len(self.f.calls('POST')), len(self.f.calls('GET'))), (1, 1))

    def test_destroyed_form_does_not_own_or_destroy_operation(self):
        received = []
        class Form(QWidget):
            @pyqtSlot(object)
            def completed(self, result):
                received.append(result)
        form = Form()
        self.controller.completed.connect(form.completed)
        entered, release = self.block('post')
        self.assertTrue(self.submit())
        self.wait(entered.is_set)
        form.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.assertTrue(self.controller.busy)
        self.assertIs(self.controller.parent(), self.app)
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(received, [])
        self.assertEqual(len(self.events), 1)
        self.assertEqual(len(self.f.calls('GET')), 1)

    def test_queued_callable_captures_service_and_generation_not_qobject_or_getter(self):
        with patch.object(self.controller._worker, 'start', return_value=True) as start:
            self.assertTrue(self.submit('dose'))
        operation = start.call_args.args[0]
        self.assertIs(operation.func.__self__, self.controller.service)
        self.assertFalse(any(isinstance(value, QObject) for value in operation.args))
        self.f.session.invalidate()
        self.f.session.sign_in('api@example.invalid', 'synthetic-password')
        self.f.transport.request.reset_mock()
        result = operation()
        self.assertEqual(result.write_status, 'not_sent')
        self.f.transport.request.assert_not_called()
        start.call_args.args[1](result)
        self.assertEqual(self.events, [])
        self.assertIsNone(self.controller.result)

    def test_logout_during_started_write_discards_only_old_presentation(self):
        entered, release = self.block('post')
        self.assertTrue(self.submit())
        self.wait(entered.is_set)
        self.f.session.invalidate()
        self.assertTrue(self.controller.busy)
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events, [])
        self.assertIsNone(self.controller.result)
        self.assertEqual(len(self.f.calls('POST')), 1)
        self.assertEqual(self.f.calls('GET'), [])

    def test_changed_site_during_read_cannot_publish_to_another_site(self):
        entered, release = self.block('get')
        self.assertTrue(self.submit('dose'))
        self.wait(entered.is_set)
        self.f.client.config = replace(self.f.client.config, site_key='other-site')
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNone(self.controller.result)
        self.assertEqual(self.events, [])
        self.assertTrue(all('/university-lab/' in call.args[1] for call in self.f.calls('GET')))

    def test_close_admission_retains_started_operation_and_rejects_new_actions(self):
        entered, release = self.block('post')
        self.assertTrue(self.submit())
        self.wait(entered.is_set)
        self.controller.close_admission()
        self.assertTrue(self.controller.closing)
        self.assertTrue(self.controller.busy)
        self.assertFalse(self.submit('dose'))
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertFalse(self.submit())
        self.assertEqual(self.events, [])
        self.assertIsNone(self.controller.result)
        self.assertIsNotNone(self.f.session.principal)
        self.assertEqual((len(self.f.calls('POST')), len(self.f.calls('GET'))), (1, 1))

    def test_repeated_close_admission_is_idempotent_without_recursive_signals(self):
        notifications = []
        def close_again():
            notifications.append(True)
            self.controller.close_admission()
        self.controller.changed.connect(close_again)
        self.controller.close_admission()
        self.controller.close_admission()
        self.assertEqual(notifications, [True])
        self.assertTrue(self.controller.closing)
        self.assertFalse(self.submit())
        self.f.transport.request.assert_not_called()

    def test_busy_rejection_preserves_pending_intent_and_message(self):
        entered, release = self.block('post')
        self.assertTrue(self.submit())
        self.wait(entered.is_set)
        intent, message = self.controller.intent, self.controller.message
        self.assertFalse(self.submit('dose'))
        self.assertIs(self.controller.intent, intent)
        self.assertEqual(self.controller.message, message)
        release.set()
        self.wait(lambda: not self.controller.busy)

    def test_worker_admission_failure_does_not_leave_a_fake_pending_request(self):
        with patch.object(self.controller._worker, 'start', return_value=False):
            self.assertFalse(self.submit())
        self.assertIsNone(self.controller.intent)
        self.assertIsNone(self.controller.result)
        self.assertEqual(self.controller.message, '')
        self.f.transport.request.assert_not_called()

    def test_reentrant_changed_and_completed_cannot_send_second_intent_during_delivery(self):
        admissions, busy = [], []
        def changed():
            if self.controller.result is not None:
                busy.append(self.controller.busy)
                admissions.append(self.submit('dose'))
        def completed(result):
            busy.append(self.controller.busy)
            admissions.append(self.submit())
        self.controller.changed.connect(changed)
        self.controller.completed.connect(completed)
        # Disconnect before the final idle changed notification: a fresh
        # explicit action after delivery is legitimate, not an automatic retry.
        self.controller.completed.connect(lambda result: self.controller.changed.disconnect(changed))
        self.assertTrue(self.submit())
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(admissions, [False, False])
        self.assertEqual(busy, [True, True])
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_next_explicit_action_after_completion_has_new_ids(self):
        for kind in ('command', 'dose'):
            self.assertTrue(self.submit(kind))
            self.wait(lambda: not self.controller.busy)
        self.assertNotEqual(self.events[0].intent_uuid, self.events[1].intent_uuid)
        self.assertNotEqual(self.events[0].idempotency_key, self.events[1].idempotency_key)
        self.assertEqual(len(self.f.calls('POST')), 2)

    def test_logout_or_close_admission_in_changed_does_not_emit_old_result(self):
        for stage in ('logout', 'close'):
            with self.subTest(stage=stage):
                def changed():
                    if self.controller.result is not None:
                        if stage == 'logout':
                            self.f.session.invalidate()
                        else:
                            self.controller.close_admission()
                self.controller.changed.connect(changed)
                self.assertTrue(self.submit())
                self.wait(lambda: not self.controller.busy)
                self.controller.changed.disconnect(changed)
                self.assertEqual(self.events, [])
                self.assertIsNone(self.controller.result)
                if stage == 'logout':
                    self.f.session.sign_in('api@example.invalid', 'synthetic-password')

    def test_detachment_inside_completed_does_not_keep_old_payload(self):
        self.controller.completed.connect(lambda result: self.controller.discard_presentation())
        self.assertTrue(self.submit())
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(len(self.events), 1)
        self.assertIsNone(self.controller.result)
        self.assertIsNone(self.controller.intent)
        self.assertEqual(self.controller.message, '')

    def test_invalid_inputs_or_missing_identity_do_not_queue_or_access_network(self):
        for operation, args in ((self.controller.request_set_state, ('fan', True)),
                                (self.controller.request_set_state, ('../fan', 0)),
                                (self.controller.request_dose, ('flora_grow', .0001)),
                                (self.controller.request_dose, ('unknown', 1))):
            self.assertFalse(operation(*args, expires_at=EXPIRES))
        self.assertFalse(self.submit(expires_at='1970-01-01T00:00:01Z'))
        self.f.session.invalidate()
        self.assertFalse(self.submit())
        self.assertFalse(self.controller.busy)
        self.f.transport.request.assert_not_called()

    def test_changed_role_is_revalidated_by_worker_not_another_login(self):
        self.f.identity['role_key'] = 'operator'
        self.assertTrue(self.submit('dose'))
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events[0].write_status, 'not_sent')
        self.assertEqual(self.controller.message, 'No se envió la solicitud.')
        self.assertEqual(self.f.calls('POST'), [])

    def test_timeout_message_never_promotes_successful_get_to_physical_confirmation(self):
        self.f.post_hook = lambda row: (_ for _ in ()).throw(APIError('unavailable'))
        self.assertTrue(self.submit())
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events[0].write_status, 'unconfirmed')
        self.assertTrue(self.events[0].reconciled)
        self.assertIn('No se pudo confirmar', self.controller.message)
        self.assertIn('No se reintentó', self.controller.message)
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_registered_intent_message_is_not_physical_ack_even_if_read_fails(self):
        self.f.get_hook = lambda row: (_ for _ in ()).throw(APIError('unavailable'))
        self.assertTrue(self.submit('dose'))
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events[0].write_status, 'confirmed')
        self.assertIn('registrada en la API', self.controller.message)
        self.assertIn('no se pudo consultar', self.controller.message)
        self.assertIn('no confirma por sí solo', self.controller.message)

    def test_rejected_intent_has_fixed_message_without_raw_diagnostics(self):
        self.f.post_hook = lambda row: (_ for _ in ()).throw(APIError('conflict'))
        self.assertTrue(self.submit())
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events[0].write_status, 'rejected')
        self.assertEqual(self.controller.message, 'La API rechazó la solicitud.')

    def test_worker_exception_and_malformed_result_do_not_escape_qt_or_expose_text(self):
        for options in ({'side_effect': RuntimeError('private SQL token')}, {'return_value': None},
                        {'return_value': APIControlResult('id', 'id', 'private', None, None, False, None, None)}):
            with patch.object(self.controller.service, 'set_state', **options):
                self.assertTrue(self.submit())
                self.wait(lambda: not self.controller.busy)
            self.assertIsNone(self.controller.result)
            self.assertNotIn('private', self.controller.message)
            self.assertIn('No fue posible confirmar', self.controller.message)
        self.assertEqual(self.events, [])

    def test_busy_retained_until_qt_delivery_even_after_network_callable_returns(self):
        finished = Event()
        original = self.controller.service.set_state
        def operation(*args, **kwargs):
            try:
                return original(*args, **kwargs)
            finally:
                finished.set()
        with patch.object(self.controller.service, 'set_state', operation):
            self.assertTrue(self.submit())
            self.assertTrue(finished.wait(3))  # Do not pump queued Qt result yet.
            self.assertTrue(self.controller.busy)
            self.assertFalse(self.submit('dose'))
            self.wait(lambda: not self.controller.busy)
        self.assertEqual(len(self.events), 1)


if __name__ == '__main__':
    unittest.main()
