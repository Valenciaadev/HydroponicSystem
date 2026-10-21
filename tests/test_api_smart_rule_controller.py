"""Smart Rule worker/delivery lifecycle on the same API session; no Core/HIL."""
from dataclasses import replace
from decimal import Decimal
from threading import Event, get_ident
from time import monotonic
import unittest
from unittest.mock import patch

from PyQt5.QtCore import QCoreApplication, QEvent, QObject, pyqtSlot
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QWidget

from controllers.api_automation_controller import APIAutomationController
from controllers.api_smart_rule_controller import APISmartRuleController
from services.api_client import APIError
from tests.test_api_smart_rules import SmartRuleFixture, definition
from tests.test_camera_api import KEY_UUID


class APISmartRuleControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.f = SmartRuleFixture()
        self.f.session._principal = replace(self.f.session.principal, scopes=tuple(self.f.identity['scopes']))
        self.controller = APISmartRuleController(self.f.session)
        self.events, self.threads, self.releases = [], [], []
        self.controller.completed.connect(self.events.append)
        original = self.f.request
        def request(*args, **kwargs):
            self.threads.append(get_ident())
            return original(*args, **kwargs)
        self.f.transport.request.side_effect = request

    def wait(self, predicate):
        deadline = monotonic() + 4
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def tearDown(self):
        for release in self.releases:
            release.set()
        self.wait(lambda: not self.controller.busy)
        self.controller.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def submit(self, kind='create'):
        if kind == 'create':
            return self.controller.request_create(definition())
        if kind == 'delete':
            return self.controller.request_delete(KEY_UUID, 7)
        return self.controller.request_update(KEY_UUID, 7, {'threshold': '26.1234'})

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

    def test_all_operations_reuse_process_owner_session_and_network_is_off_qt(self):
        self.assertIsInstance(self.controller, APIAutomationController)
        self.assertIs(self.controller.parent(), self.app)
        self.assertIs(self.controller.service.session, self.f.session)
        for kind in ('create', 'update', 'delete'):
            if kind == 'delete':
                self.f.rules[KEY_UUID]['version'] = 7
            self.assertTrue(self.submit(kind))
            self.wait(lambda: not self.controller.busy)
            self.assertEqual(self.events[-1].operation, kind)
            self.assertEqual(self.events[-1].write_status, 'confirmed')
            self.assertNotIn('Automatización', self.controller.message)
        self.assertTrue(self.threads)
        self.assertTrue(all(thread != get_ident() for thread in self.threads))

    def test_both_write_and_followup_get_hold_single_slot_with_no_queue(self):
        for stage in ('write', 'read'):
            entered, release = self.block(stage)
            self.assertTrue(self.submit())
            self.wait(entered.is_set)
            intent = self.controller.intent
            for other in ('create', 'update', 'delete'):
                self.assertFalse(self.submit(other))
            self.assertIs(self.controller.intent, intent)
            release.set()
            self.wait(lambda: not self.controller.busy)
            setattr(self.f, stage + '_hook', None)
        self.assertEqual((len(self.f.calls('POST')), len(self.f.calls('GET'))), (2, 2))

    def test_readonly_role_scope_site_and_busy_guards_do_not_use_network(self):
        self.assertTrue(self.controller.can_submit())
        principal = self.f.session.principal
        for changed in (replace(principal, role_key='operator'), replace(principal, scopes=()),
                        replace(principal, site_keys=('other-site',))):
            self.f.session._principal = changed
            self.assertFalse(self.controller.can_submit())
        self.f.session._principal = principal
        self.f.transport.request.assert_not_called()
        self.controller.close_admission()
        self.assertFalse(self.controller.can_submit())
        self.assertFalse(self.submit())

    def test_create_input_detached_and_work_captures_service_not_widgets(self):
        values = definition()
        with patch.object(self.controller._worker, 'start', return_value=True) as start:
            self.assertTrue(self.controller.request_create(values))
        work, ready, _ = start.call_args.args
        self.assertIs(work.func.__self__, self.controller.service)
        self.assertFalse(any(isinstance(value, QObject) for value in work.args))
        values.update(name='Mutated', threshold='30.0000', is_enabled=True)
        result = work()
        self.assertEqual(result.registered.name, 'Ventilar')
        self.assertEqual(result.registered.threshold, Decimal('25.1234'))
        self.assertFalse(result.registered.is_enabled)
        ready(result)
        self.assertEqual(len(self.events), 1)

    def test_patch_detaches_exact_decimal_and_uint_version_before_enqueue(self):
        values = {'threshold': '-99999999.9999'}
        self.f.rules[KEY_UUID]['version'] = 4294967294
        with patch.object(self.controller._worker, 'start', return_value=True) as start:
            self.assertTrue(self.controller.request_update(KEY_UUID, 4294967294, values))
        values['threshold'] = '0.0000'
        result = start.call_args.args[0]()
        self.assertEqual(result.registered.threshold, Decimal('-99999999.9999'))
        self.assertEqual(result.registered.version, 4294967295)
        self.assertEqual(self.f.calls('PATCH')[0].kwargs['headers'], {'If-Match': '"4294967294"'})

    def test_invalid_values_ids_or_enable_never_queue_any_network(self):
        for values in ({}, {'is_enabled': True}, {'threshold': 1.2}, {'threshold': '1.23456'},
                       {'name': ''}, {'priority': True}, {'sensor_id': 2}):
            self.assertFalse(self.controller.request_update(KEY_UUID, 7, values))
        for version in (True, 0, 4294967296):
            self.assertFalse(self.controller.request_delete(KEY_UUID, version))
        self.assertFalse(self.controller.request_delete('../bad', 7))
        self.assertFalse(self.controller.request_create({}))
        self.assertIn('condición', self.controller.message)
        self.f.transport.request.assert_not_called()

    def test_failed_start_and_missing_identity_do_not_leave_pending_intent(self):
        with patch.object(self.controller._worker, 'start', return_value=False):
            self.assertFalse(self.submit())
        self.assertIsNone(self.controller.intent)
        self.f.session.invalidate()
        self.assertFalse(self.submit())
        self.f.transport.request.assert_not_called()

    def test_detaching_or_closing_keeps_inflight_work_and_shared_login_not_presentation(self):
        for closing in (False, True):
            entered, release = self.block('write')
            self.assertTrue(self.submit())
            self.wait(entered.is_set)
            if closing:
                self.controller.changed.connect(self.controller.close_admission)
                self.controller.close_admission()
                self.controller.close_admission()
            else:
                self.controller.discard_presentation()
            self.assertTrue(self.controller.busy)
            self.assertFalse(self.submit('delete'))
            release.set()
            self.wait(lambda: not self.controller.busy)
            self.assertIsNone(self.controller.result)
            self.assertEqual(self.events, [])
            self.assertIsNotNone(self.f.session.principal)
            self.assertEqual(len(self.f.calls('POST')), 1 if not closing else 2)
            self.assertEqual(len(self.f.calls('GET')), 1 if not closing else 2)

    def test_destroyed_form_cannot_receive_but_controller_finishes(self):
        received = []
        class Form(QWidget):
            @pyqtSlot(object)
            def done(self, result):
                received.append(result)
        form = Form()
        self.controller.completed.connect(form.done)
        entered, release = self.block('write')
        self.submit()
        self.wait(entered.is_set)
        form.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(received, [])
        self.assertEqual(len(self.events), 1)

    def test_logout_during_write_and_site_change_during_read_discard_old_account(self):
        for stage in ('write', 'read'):
            entered, release = self.block(stage)
            self.submit()
            self.wait(entered.is_set)
            if stage == 'write':
                self.f.session.invalidate()
            else:
                self.f.client.config = replace(self.f.client.config, site_key='elsewhere')
            release.set()
            self.wait(lambda: not self.controller.busy)
            self.assertEqual(self.events, [])
            self.assertIsNone(self.controller.result)
            setattr(self.f, stage + '_hook', None)
            if stage == 'write':
                self.assertEqual(self.f.calls('GET'), [])
                self.f.session.sign_in('api@example.invalid', 'synthetic-password')

    def test_busy_retained_after_network_completion_until_qt_delivery(self):
        finished = Event()
        original = self.controller.service.create
        def work(*args, **kwargs):
            try:
                return original(*args, **kwargs)
            finally:
                finished.set()
        with patch.object(self.controller.service, 'create', work):
            self.submit()
            self.assertTrue(finished.wait(3))
            self.assertTrue(self.controller.busy)
            self.assertFalse(self.submit('update'))
            self.wait(lambda: not self.controller.busy)
        self.assertEqual(len(self.events), 1)

    def test_reentrant_changed_or_completed_cannot_admit_second_write(self):
        admissions = []
        def changed():
            if self.controller.result is not None:
                admissions.append(self.submit('delete'))
        self.controller.changed.connect(changed)
        self.controller.completed.connect(lambda result: admissions.append(self.submit()))
        self.controller.completed.connect(lambda result: self.controller.changed.disconnect(changed))
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(admissions, [False, False])
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_logout_in_changed_or_detachment_in_completed_cannot_leak_results(self):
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

    def test_worker_rechecks_role_before_dispatch_without_new_login(self):
        self.f.identity['role_key'] = 'operator'
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events[0].write_status, 'not_sent')
        self.assertEqual(self.f.calls('POST'), [])
        self.assertIn('No se envió', self.controller.message)

    def test_stale_work_after_relogin_never_dispatches_or_delivers(self):
        with patch.object(self.controller._worker, 'start', return_value=True) as start:
            self.submit()
        work, ready, _ = start.call_args.args
        self.f.session.invalidate()
        self.f.session.sign_in('api@example.invalid', 'synthetic-password')
        self.f.transport.request.reset_mock()
        result = work()
        self.assertEqual(result.write_status, 'not_sent')
        ready(result)
        self.assertEqual(self.events, [])
        self.f.transport.request.assert_not_called()

    def test_active_and_version_conflicts_never_overwrite_or_pause(self):
        self.f.rules[KEY_UUID]['is_enabled'] = True
        self.submit('update')
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events[-1].error_code, 'conflict')
        self.assertIn('reglas pausadas', self.controller.message)
        self.assertNotIn('Automatización', self.controller.message)
        self.f.rules[KEY_UUID]['version'] = 8
        self.submit('delete')
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events[-1].error_code, 'version_conflict')
        self.assertIn('La regla cambió', self.controller.message)
        self.assertTrue(self.f.rules[KEY_UUID]['is_enabled'])
        self.assertEqual((len(self.f.calls('PATCH')), len(self.f.calls('DELETE'))), (1, 1))

    def test_lost_write_and_matching_read_do_not_become_confirmation_or_retry(self):
        self.f.write_hook = lambda row: (_ for _ in ()).throw(APIError('unavailable'))
        self.submit()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events[0].write_status, 'unconfirmed')
        self.assertIn('No se pudo confirmar', self.controller.message)
        self.assertIn('Se consultó', self.controller.message)
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_paused_create_and_definition_update_messages_are_not_execution_evidence(self):
        self.f.read_hook = lambda row: (_ for _ in ()).throw(APIError('unavailable'))
        for kind, text in (('create', 'Se creó pausada'), ('update', 'no confirma su ejecución')):
            self.submit(kind)
            self.wait(lambda: not self.controller.busy)
            self.assertEqual(self.controller.result.write_status, 'confirmed')
            self.assertIn(text, self.controller.message)
            self.assertIn('no se pudo consultar', self.controller.message)

    def test_wrong_result_or_worker_error_has_no_diagnostics_or_fake_success(self):
        for options in ({'side_effect': RuntimeError('private token SQL')}, {'return_value': None}):
            with patch.object(self.controller.service, 'create', **options):
                self.submit()
                self.wait(lambda: not self.controller.busy)
            self.assertIsNone(self.controller.result)
            self.assertIn('No fue posible confirmar', self.controller.message)
            self.assertNotIn('private', self.controller.message)
        self.assertEqual(self.events, [])
