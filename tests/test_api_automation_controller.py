"""Definition worker lifecycle using real API session and synthetic transport."""
from copy import deepcopy
from dataclasses import replace
from threading import Event, get_ident
from time import monotonic
import unittest
from unittest.mock import patch

from PyQt5.QtCore import QCoreApplication, QEvent, QObject, pyqtSlot
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QWidget

from controllers.api_automation_controller import APIAutomationController
from services.api_client import APIError
from tests.test_api_automation_writes import AutomationWriteFixture
from tests.test_api_automations import RULE
from tests.test_camera_api import KEY_UUID


class APIAutomationControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.f = AutomationWriteFixture()
        self.f.session._principal = replace(self.f.session.principal, scopes=tuple(self.f.identity['scopes']))
        self.controller = APIAutomationController(self.f.session)
        self.events, self.threads, self.releases = [], [], []
        self.controller.completed.connect(self.events.append)
        original = self.f.request
        def request(*args, **kwargs):
            self.threads.append(get_ident())
            return original(*args, **kwargs)
        self.f.transport.request.side_effect = request

    def tearDown(self):
        for release in self.releases:
            release.set()
        self.wait(lambda: not self.controller.busy)
        self.controller.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def wait(self, predicate):
        deadline = monotonic() + 4
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def submit(self, kind='create'):
        if kind == 'create':
            return self.controller.request_create(RULE['name'], RULE['action'], RULE['schedule'])
        return self.controller.request_update(KEY_UUID, 7, {'name': 'Editada'})

    def test_delete_reuses_worker_and_reports_logical_deletion_not_physical_cancellation(self):
        self.assertTrue(self.controller.request_delete(KEY_UUID, 7))
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events[0].operation, 'delete')
        self.assertEqual(self.events[0].write_status, 'confirmed')
        self.assertIn('historial se conserva', self.controller.message)
        self.assertIn('No confirma', self.controller.message)
        self.assertEqual(len(self.f.calls('DELETE')), 1)
        self.assertTrue(all(thread != get_ident() for thread in self.threads))

    def test_delete_occupies_same_slot_and_detachment_retains_operation_not_presentation(self):
        entered, release = self.block('write')
        self.assertTrue(self.controller.request_delete(KEY_UUID, 7))
        self.wait(entered.is_set)
        self.assertFalse(self.submit())
        self.assertFalse(self.submit('update'))
        self.assertFalse(self.controller.request_delete(KEY_UUID, 7))
        self.controller.discard_presentation()
        self.assertTrue(self.controller.busy)
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events, [])
        self.assertIsNotNone(self.f.session.principal)
        self.assertEqual(len(self.f.calls('DELETE')), 1)

    def test_delete_conflict_and_uncertain_response_do_not_report_success_or_replay(self):
        self.f.rules[KEY_UUID]['version'] = 8
        self.controller.request_delete(KEY_UUID, 7)
        self.wait(lambda: not self.controller.busy)
        self.assertIn('No se sobrescribió', self.controller.message)
        self.f.write_hook = lambda _row: (_ for _ in ()).throw(APIError('unavailable'))
        self.controller.request_delete(KEY_UUID, 8)
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events[-1].write_status, 'unconfirmed')
        self.assertIn('No se pudo confirmar la eliminación', self.controller.message)
        self.assertEqual(len(self.f.calls('DELETE')), 2)

    def test_delete_invalid_parameters_or_rebound_context_never_admit_io(self):
        self.assertFalse(self.controller.request_delete('../rule', 7))
        self.assertFalse(self.controller.request_delete(KEY_UUID, True))
        with patch.object(self.controller._worker, 'start', return_value=True) as start:
            self.assertTrue(self.controller.request_delete(KEY_UUID, 7))
        work = start.call_args.args[0]
        self.f.session.invalidate()
        self.assertEqual(work().write_status, 'not_sent')
        self.f.transport.request.assert_not_called()

    def block(self, stage):
        entered, release = Event(), Event()
        self.releases.append(release)
        def hook(row):
            entered.set()
            if not release.wait(3):
                raise RuntimeError('Test did not release worker')
            return row
        setattr(self.f, stage + '_hook', hook)
        return entered, release

    def test_create_and_update_share_process_owner_session_and_network_off_qt(self):
        self.assertIs(self.controller.parent(), self.app)
        self.assertIs(self.controller.service.session, self.f.session)
        for kind in ('create', 'update'):
            self.assertTrue(self.submit(kind))
            self.wait(lambda: not self.controller.busy)
            self.assertEqual(self.controller.intent.operation, kind)
            self.assertEqual(self.controller.result.write_status, 'confirmed')
        self.assertEqual(len(self.events), 2)
        self.assertTrue(self.threads)
        self.assertTrue(all(thread != get_ident() for thread in self.threads))

    def test_presentation_guard_role_scope_site_and_busy_does_not_access_network(self):
        self.assertTrue(self.controller.can_submit())
        principal = self.f.session.principal
        for changed in (replace(principal, role_key='operator'), replace(principal, scopes=()),
                        replace(principal, site_keys=('elsewhere',))):
            self.f.session._principal = changed
            self.assertFalse(self.controller.can_submit())
        self.f.session._principal = principal
        self.f.transport.request.assert_not_called()
        entered, release = self.block('write')
        self.submit()
        self.wait(entered.is_set)
        self.assertFalse(self.controller.can_submit())
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.controller.close_admission()
        self.assertFalse(self.controller.can_submit())

    def test_one_slot_covers_both_write_and_automatic_read_preserving_pending_intent(self):
        for stage in ('write', 'read'):
            entered, release = self.block(stage)
            self.assertTrue(self.submit())
            self.wait(entered.is_set)
            intent, message = self.controller.intent, self.controller.message
            self.assertFalse(self.submit('update'))
            self.assertFalse(self.submit())
            self.assertIs(self.controller.intent, intent)
            self.assertEqual(self.controller.message, message)
            release.set()
            self.wait(lambda: not self.controller.busy)
            setattr(self.f, stage + '_hook', None)
        self.assertEqual((len(self.f.calls('POST')), len(self.f.calls('GET'))), (2, 2))

    def test_inputs_are_detached_before_queue_and_callable_captures_no_qt_or_new_session(self):
        action, schedule = deepcopy(RULE['action']), deepcopy(RULE['schedule'])
        with patch.object(self.controller._worker, 'start', return_value=True) as start:
            self.assertTrue(self.controller.request_create('Original', action, schedule))
        work = start.call_args.args[0]
        self.assertIs(work.func.__self__, self.controller.service)
        self.assertFalse(any(isinstance(value, QObject) for value in work.args))
        action['target_state'] = 1
        schedule['time_of_day'] = '20:00:00'
        result = work()
        self.assertEqual(result.registered.action.target_state, 0)
        self.assertEqual(result.registered.schedule.time_of_day, '08:30:00')
        self.f.session.invalidate()
        self.f.session.sign_in('api@example.invalid', 'synthetic-password')
        self.f.transport.request.reset_mock()
        self.assertEqual(work().write_status, 'not_sent')
        self.f.transport.request.assert_not_called()
        start.call_args.args[1](result)
        self.assertEqual(self.events, [])

    def test_update_patch_is_detached_and_preserves_if_match(self):
        fields = {'name': 'Original', 'action': deepcopy(RULE['action'])}
        with patch.object(self.controller._worker, 'start', return_value=True) as start:
            self.assertTrue(self.controller.request_update(KEY_UUID, 7, fields))
        fields['name'], fields['action']['target_state'] = 'Changed', 1
        result = start.call_args.args[0]()
        self.assertEqual(result.registered.name, 'Original')
        self.assertEqual(result.registered.action.target_state, 0)
        self.assertEqual(self.f.calls('PATCH')[0].kwargs['headers'], {'If-Match': '"7"'})

    def test_form_detachment_does_not_cancel_write_read_or_shared_login(self):
        entered, release = self.block('write')
        self.submit()
        self.wait(entered.is_set)
        self.controller.discard_presentation()
        self.assertTrue(self.controller.busy)
        self.assertFalse(self.submit('update'))
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNone(self.controller.result)
        self.assertEqual(self.events, [])
        self.assertIsNotNone(self.f.session.principal)
        self.assertEqual(len(self.f.calls('GET')), 1)

    def test_destroying_form_does_not_destroy_process_operation(self):
        received = []
        class Form(QWidget):
            @pyqtSlot(object)
            def completed(self, result):
                received.append(result)
        form = Form()
        self.controller.completed.connect(form.completed)
        entered, release = self.block('write')
        self.submit()
        self.wait(entered.is_set)
        form.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.assertTrue(self.controller.busy)
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(received, [])
        self.assertEqual(len(self.events), 1)

    def test_logout_during_write_cannot_deliver_or_read_as_new_account(self):
        entered, release = self.block('write')
        self.submit()
        self.wait(entered.is_set)
        self.f.session.invalidate()
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events, [])
        self.assertIsNone(self.controller.result)
        self.assertEqual(self.f.calls('GET'), [])
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_site_change_during_read_discards_old_payload(self):
        entered, release = self.block('read')
        self.submit()
        self.wait(entered.is_set)
        self.f.client.config = replace(self.f.client.config, site_key='elsewhere')
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events, [])
        self.assertIsNone(self.controller.result)

    def test_close_admission_is_idempotent_and_retains_inflight_work_without_logout(self):
        entered, release = self.block('write')
        self.submit()
        self.wait(entered.is_set)
        self.controller.changed.connect(self.controller.close_admission)
        self.controller.close_admission()
        self.controller.close_admission()
        self.assertTrue(self.controller.closing)
        self.assertTrue(self.controller.busy)
        self.assertFalse(self.submit())
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events, [])
        self.assertIsNotNone(self.f.session.principal)
        self.assertEqual(len(self.f.calls('GET')), 1)

    def test_busy_retained_until_queued_qt_delivery_after_network_finishes(self):
        finished = Event()
        original = self.controller.service.create
        def work(*args, **kwargs):
            try:
                return original(*args, **kwargs)
            finally:
                finished.set()
        with patch.object(self.controller.service, 'create', work):
            self.assertTrue(self.submit())
            self.assertTrue(finished.wait(3))
            self.assertTrue(self.controller.busy)
            self.assertFalse(self.submit('update'))
            self.wait(lambda: not self.controller.busy)
        self.assertEqual(len(self.events), 1)

    def test_reentrant_delivery_cannot_admit_second_write(self):
        admissions = []
        def changed():
            if self.controller.result is not None:
                admissions.append(self.submit('update'))
        self.controller.changed.connect(changed)
        self.controller.completed.connect(lambda result: admissions.append(self.submit()))
        self.controller.completed.connect(lambda result: self.controller.changed.disconnect(changed))
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(admissions, [False, False])
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_logout_in_changed_and_detachment_in_completed_clear_presentation(self):
        def detach(result):
            self.controller.discard_presentation()
        self.controller.completed.connect(detach)
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNone(self.controller.result)
        self.controller.completed.disconnect(detach)
        self.events.clear()
        def logout():
            if self.controller.result is not None:
                self.f.session.invalidate()
        self.controller.changed.connect(logout)
        self.submit('update')
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events, [])
        self.assertIsNone(self.controller.result)

    def test_invalid_input_missing_identity_or_failed_admission_never_queues_network(self):
        for fields in ({}, {'name': ''}, {'is_enabled': True}, {'schedule': {}}):
            self.assertFalse(self.controller.request_update(KEY_UUID, 7, fields))
        self.assertFalse(self.controller.request_update('../rule', 7, {'name': 'x'}))
        self.assertFalse(self.controller.request_update(KEY_UUID, True, {'name': 'x'}))
        self.assertFalse(self.controller.request_create('x', {}, {}))
        with patch.object(self.controller._worker, 'start', return_value=False):
            self.assertFalse(self.submit())
        self.assertIsNone(self.controller.intent)
        self.f.session.invalidate()
        self.assertFalse(self.submit())
        self.f.transport.request.assert_not_called()

    def test_changed_role_is_revalidated_by_worker_without_second_login(self):
        self.f.identity['role_key'] = 'operator'
        self.assertTrue(self.submit())
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events[0].write_status, 'not_sent')
        self.assertEqual(self.controller.message, 'No se envió la definición.')
        self.assertEqual(self.f.calls('POST'), [])

    def test_version_conflict_shows_no_overwrite_and_no_retry(self):
        self.f.rules[KEY_UUID]['version'] = 8
        self.submit('update')
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events[0].error_code, 'version_conflict')
        self.assertEqual(self.events[0].current.version, 8)
        self.assertIn('No se sobrescribió', self.controller.message)
        self.assertEqual(len(self.f.calls('PATCH')), 1)

    def test_lost_response_and_successful_get_remain_uncertain_without_retry(self):
        self.f.write_hook = lambda row: (_ for _ in ()).throw(APIError('unavailable'))
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events[0].write_status, 'unconfirmed')
        self.assertIn('No se pudo confirmar', self.controller.message)
        self.assertIn('Se consultó', self.controller.message)
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_confirmed_create_paused_and_update_not_execution_even_if_get_fails(self):
        self.f.read_hook = lambda row: (_ for _ in ()).throw(APIError('unavailable'))
        for kind, text in (('create', 'Se creó pausada'), ('update', 'no confirma su ejecución')):
            self.submit(kind)
            self.wait(lambda: not self.controller.busy)
            self.assertEqual(self.controller.result.write_status, 'confirmed')
            self.assertIn(text, self.controller.message)
            self.assertIn('no se pudo consultar', self.controller.message)

    def test_generic_rejection_error_or_wrong_result_never_exposes_diagnostic(self):
        self.f.write_hook = lambda row: (_ for _ in ()).throw(APIError('conflict'))
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.assertIn('rechazó', self.controller.message)
        self.events.clear()
        for options in ({'side_effect': RuntimeError('private token SQL')}, {'return_value': None}):
            with patch.object(self.controller.service, 'create', **options):
                self.submit()
                self.wait(lambda: not self.controller.busy)
            self.assertIsNone(self.controller.result)
            self.assertNotIn('private', self.controller.message)
            self.assertIn('No fue posible confirmar', self.controller.message)
        self.assertEqual(self.events, [])
