"""One accounts slot, automatic READ, single-use secrets; synthetic API only."""
from copy import deepcopy
from dataclasses import replace
from threading import Event, Thread, get_ident
from time import monotonic
import unittest
from unittest.mock import patch

from PyQt5.QtCore import QCoreApplication, QEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QWidget

from controllers.api_account_controller import APIAccountController
from services.api_client import APIError
from tests.test_api_accounts import CREATE, PASSWORD, AccountFixture
from tests.test_api_monitoring import OTHER_UUID
from tests.test_camera_api import KEY_UUID, PRINCIPAL_UUID


class APIAccountControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.f = AccountFixture()
        self.f.session._principal = replace(self.f.session.principal, scopes=tuple(self.f.identity['scopes']))
        self.controller = APIAccountController(self.f.session)
        self.events, self.threads, self.releases = [], [], []
        self.controller.completed.connect(self.events.append)
        original = self.f.request

        def request(method, url, **kwargs):
            self.threads.append(get_ident())
            row = original(method, url, **kwargs)
            if method == 'PATCH':
                if url.endswith('/profile'):
                    self.f.own = deepcopy(row)
                else:
                    self.f.item = deepcopy(row)
            return row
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

    def finish(self):
        self.wait(lambda: not self.controller.busy)
        self.assertTrue(self.events)
        return self.events[-1]

    def block(self, stage):
        entered, release = Event(), Event()
        self.releases.append(release)

        def hold(row):
            entered.set()
            if not release.wait(3):
                raise AssertionError('Synthetic job was not released.')
            return row
        setattr(self.f, stage + '_hook', hold)
        return entered, release

    def test_owner_is_application_and_all_io_is_off_qt_with_delivery_on_qt(self):
        delivered = []
        self.controller.completed.connect(lambda _: delivered.append(get_ident()))
        self.assertIs(self.controller.parent(), self.app)
        self.assertTrue(self.controller.request_update(KEY_UUID, 1, {'phone': '12345'}))
        outcome = self.finish()
        self.assertEqual(outcome.result.write_status, 'confirmed')
        self.assertEqual((outcome.current.phone, outcome.current.version), ('12345', 2))
        self.assertEqual(len(self.f.calls('PATCH')), 1)
        self.assertEqual(len(self.f.calls('GET')), 1)
        self.assertTrue(all(thread != get_ident() for thread in self.threads))
        self.assertEqual(delivered, [get_ident()])

    def test_explicit_bounded_page_preserves_query_and_never_exposes_global_total(self):
        self.assertTrue(self.controller.request_accounts(limit=1, q='Ana', role_key='operator'))
        outcome = self.finish()
        self.assertIsNone(outcome.result)
        self.assertEqual(outcome.current.items[0].user_uuid, KEY_UUID)
        self.assertFalse(hasattr(outcome.current, 'total'))
        self.assertEqual(self.f.calls('GET')[0].kwargs['query'], dict(limit=1, q='Ana', role_key='operator'))

    def test_profile_reads_and_updates_use_same_session_without_admin_shortcut(self):
        self.f.identity['role_key'] = self.f.own['role_key'] = 'operator'
        self.f.session._principal = replace(self.f.session.principal, role_key='operator')
        self.assertTrue(self.controller.request_profile())
        self.assertEqual(self.finish().current.user_uuid, PRINCIPAL_UUID)
        self.assertFalse(self.controller.request_accounts())
        self.assertFalse(self.controller.request_create(CREATE))
        self.assertTrue(self.controller.request_update_profile(PRINCIPAL_UUID, 1, {'phone': '9876'}))
        self.assertEqual(self.finish().current.phone, '9876')

    def test_show_is_target_bound(self):
        self.assertTrue(self.controller.request_account(KEY_UUID))
        self.assertEqual(self.finish().current.user_uuid, KEY_UUID)
        self.f.item['user_uuid'] = OTHER_UUID
        self.controller.request_account(KEY_UUID)
        self.assertEqual(self.finish().read_error, 'invalid_response')
        self.assertIsNone(self.controller.outcome.current)

    def test_create_refreshes_first_page_once_not_email_based_adoption(self):
        self.assertTrue(self.controller.request_create(CREATE))
        outcome = self.finish()
        self.assertEqual(outcome.result.write_status, 'confirmed')
        self.assertEqual(outcome.result.user_uuid, KEY_UUID)
        self.assertEqual(outcome.current.items[0].user_uuid, KEY_UUID)
        self.assertEqual(len(self.f.calls('POST')), 1)
        self.assertTrue(self.f.calls('GET')[0].args[1].endswith('/users'))

    def test_conflict_refreshes_automatically_and_never_retries_patch(self):
        self.f.item['version'] = 2
        self.f.write_hook = lambda _: (_ for _ in ()).throw(APIError('version_conflict'))
        self.controller.request_update(KEY_UUID, 1, {'phone': '1234'})
        outcome = self.finish()
        self.assertEqual((outcome.result.write_status, outcome.result.error_code), ('rejected', 'version_conflict'))
        self.assertEqual(outcome.current.version, 2)
        self.assertEqual(len(self.f.calls('PATCH')), 1)
        self.assertEqual(len(self.f.calls('GET')), 1)
        self.assertIn('No se sobrescribió', self.controller.message)

    def test_uncertain_create_does_not_claim_success_after_list_refresh(self):
        self.f.write_hook = lambda _: (_ for _ in ()).throw(APIError('unavailable'))
        self.controller.request_create(CREATE)
        outcome = self.finish()
        self.assertEqual(outcome.result.write_status, 'unconfirmed')
        self.assertIsNone(outcome.result.user_uuid)
        self.assertIsNotNone(outcome.current)
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_reset_password_readback_does_not_prove_password_after_timeout(self):
        self.f.write_hook = lambda _: (_ for _ in ()).throw(APIError('unavailable'))
        self.controller.request_reset_password(KEY_UUID, 1, PASSWORD)
        outcome = self.finish()
        self.assertEqual(outcome.result.write_status, 'unconfirmed')
        self.assertEqual(outcome.current.user_uuid, KEY_UUID)
        self.assertIsNotNone(self.f.session.principal)
        self.assertEqual(len(self.f.calls('PUT')), 1)

    def test_deactivation_keeps_history_semantics_and_reads_current_target(self):
        self.f.item['status_key'] = 'inactive'
        self.controller.request_deactivate(KEY_UUID, 1)
        outcome = self.finish()
        self.assertEqual(outcome.result.operation, 'deactivate')
        self.assertEqual(outcome.current.status_key, 'inactive')
        self.assertEqual(len(self.f.calls('DELETE')), 1)

    def test_readback_failure_does_not_erase_confirmed_write_or_keep_old_observation(self):
        self.controller.request_account(KEY_UUID)
        self.finish()
        self.f.read_hook = lambda _: (_ for _ in ()).throw(APIError('unavailable'))
        self.controller.request_update(KEY_UUID, 1, {'phone': '1234'})
        outcome = self.finish()
        self.assertEqual(outcome.result.write_status, 'confirmed')
        self.assertIsNone(outcome.current)
        self.assertEqual(outcome.read_error, 'unavailable')
        self.assertIn('No se pudo actualizar', self.controller.message)

    def test_one_slot_covers_write_and_readback(self):
        entered, release = self.block('read')
        self.controller.request_update(KEY_UUID, 1, {'phone': '1234'})
        self.wait(entered.is_set)
        self.assertTrue(self.controller.busy)
        self.assertFalse(self.controller.request_profile())
        self.assertFalse(self.controller.request_create(CREATE))
        self.assertFalse(self.controller.request_update(KEY_UUID, 1, {'phone': '2222'}))
        release.set()
        self.finish()
        self.assertEqual(len(self.f.calls('PATCH')), 1)

    def test_detach_after_write_started_does_not_abort_or_release_slot(self):
        entered, release = self.block('write')
        self.controller.request_update(KEY_UUID, 1, {'phone': '1234'})
        self.wait(entered.is_set)
        self.controller.discard_presentation()
        self.assertTrue(self.controller.busy)
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events, [])
        self.assertIsNone(self.controller.outcome)
        self.assertEqual(len(self.f.calls('PATCH')), 1)
        self.assertEqual(self.f.item['phone'], '1234')
        self.assertIsNotNone(self.f.session.principal)

    def test_form_deletion_does_not_delete_owner_or_interrupt_write(self):
        form = QWidget()
        entered, release = self.block('write')
        self.controller.request_create(CREATE)
        self.wait(entered.is_set)
        form.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.assertIs(self.controller.parent(), self.app)
        release.set()
        self.assertEqual(self.finish().result.write_status, 'confirmed')

    def test_close_disallows_new_work_but_waits_for_started_write(self):
        entered, release = self.block('write')
        self.controller.request_create(CREATE)
        self.wait(entered.is_set)
        self.controller.close_admission()
        self.assertTrue(self.controller.busy)
        self.assertFalse(self.controller.request_accounts())
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(len(self.f.calls('POST')), 1)
        self.assertEqual(self.events, [])

    def queued(self):
        return patch.object(self.controller._worker, 'start', return_value=True)

    def test_queued_create_copies_payload_and_credentials_are_consumed_once(self):
        values = deepcopy(CREATE)
        with self.queued() as start:
            self.assertTrue(self.controller.request_create(values))
        attempt = start.call_args.args[0].__self__
        values['password'] = values['password_confirmation'] = 'changed-after-enqueue'
        outcome = attempt.run()
        self.assertEqual(outcome.result.write_status, 'confirmed')
        self.assertIsNone(attempt._pending)
        self.assertEqual(attempt.run().read_error, 'cancelled')
        self.assertEqual(self.f.calls('POST')[0].kwargs['payload']['password'], PASSWORD['password'])
        self.assertNotIn(PASSWORD['password'], repr(attempt.intent) + repr(outcome) + repr(attempt))
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_queued_close_drops_credentials_without_io_or_late_delivery(self):
        with self.queued() as start:
            self.controller.request_create(CREATE)
        attempt = start.call_args.args[0].__self__
        self.controller.close_admission()
        self.assertIsNone(attempt._pending)
        outcome = attempt.run()
        start.call_args.args[1](outcome)
        self.assertEqual(outcome.read_error, 'cancelled')
        self.assertEqual(self.events, [])
        self.f.transport.request.assert_not_called()

    def test_queued_hide_drops_secrets_before_pool_start(self):
        with self.queued() as start:
            self.controller.request_reset_password(KEY_UUID, 1, PASSWORD)
        attempt = start.call_args.args[0].__self__
        self.controller.discard_presentation()
        self.assertIsNone(attempt._pending)
        self.assertEqual(attempt.run().read_error, 'cancelled')
        self.f.transport.request.assert_not_called()

    def test_real_worker_keeps_slot_when_queued_secret_is_cancelled_before_start(self):
        with patch('views.background.QThreadPool.globalInstance') as pool:
            self.controller.request_create(CREATE)
            job = pool.return_value.start.call_args.args[0]
        attempt = self.controller._attempt
        self.controller.discard_presentation()
        self.assertIsNone(attempt._pending)
        self.assertTrue(self.controller.busy)
        self.assertFalse(self.controller.request_profile())
        thread = Thread(target=job.run)
        thread.start()
        thread.join(2)
        self.assertFalse(thread.is_alive())
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events, [])
        self.f.transport.request.assert_not_called()

    def test_session_change_before_worker_start_never_authenticates_or_writes(self):
        with self.queued() as start:
            self.controller.request_create(CREATE)
        self.f.session.invalidate()
        outcome = start.call_args.args[0]()
        start.call_args.args[1](outcome)
        self.assertEqual(self.events, [])
        self.f.transport.request.assert_not_called()

    def test_session_change_after_admission_drops_read_and_personal_delivery(self):
        def change(row):
            self.f.session.invalidate()
            return row
        self.f.write_hook = change
        self.controller.request_update(KEY_UUID, 1, {'phone': '1234'})
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events, [])
        self.assertIsNone(self.controller.outcome)
        self.assertEqual(self.f.calls('GET'), [])
        self.assertEqual(len(self.f.calls('PATCH')), 1)

    def test_config_rebinding_queued_and_after_read_never_delivers_old_data(self):
        with self.queued() as start:
            self.controller.request_profile()
        self.f.session.api.config = replace(self.f.session.api.config, site_key='other-site')
        start.call_args.args[1](start.call_args.args[0]())
        self.assertEqual(self.events, [])
        self.f.transport.request.assert_not_called()

    def test_session_change_during_readback_clears_all_personal_data(self):
        self.f.read_hook = lambda row: (self.f.session.invalidate(), row)[1]
        self.controller.request_update(KEY_UUID, 1, {'phone': '1234'})
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events, [])
        self.assertIsNone(self.controller.outcome)
        self.assertEqual(len(self.f.calls('PATCH')), 1)

    def test_missing_scope_site_or_client_context_does_not_admit_work(self):
        original = self.f.session.principal
        for principal in (None, replace(original, scopes=()), replace(original, site_keys=())):
            self.f.session._principal = principal
            self.assertFalse(self.controller.request_profile())
            self.assertFalse(self.controller.request_create(CREATE))
        self.f.session._principal = original
        self.f.session.api = object()
        # Rebound clients are not API sessions this controller can use. can_submit
        # checks service identity before accessing a client's configuration.
        self.assertFalse(self.controller.request_profile())
        self.assertFalse(self.controller.request_create(CREATE))
        self.f.session.api = self.controller.service.client
        self.f.transport.request.assert_not_called()

    def test_worker_revalidates_server_authority_not_ui_role_only(self):
        self.f.identity['role_key'] = 'operator'
        self.assertTrue(self.controller.request_create(CREATE))
        outcome = self.finish()
        self.assertEqual(outcome.result.write_status, 'not_sent')
        self.assertEqual(outcome.result.error_code, 'forbidden')
        self.assertEqual(self.f.calls('POST'), [])

    def test_bad_fields_versions_qobjects_and_queries_are_not_admitted(self):
        widget = QWidget()
        cases = [lambda: self.controller.request_update(KEY_UUID, True, {'phone': '1234'}),
                 lambda: self.controller.request_update('../user', 1, {'phone': '1234'}),
                 lambda: self.controller.request_create({**CREATE, 'phone': widget}),
                 lambda: self.controller.request_accounts(limit=101),
                 lambda: self.controller.request_accounts(unknown='x'),
                 lambda: self.controller.request_accounts(q=widget),
                 lambda: self.controller.request_reset_password(KEY_UUID, 1, {'password': 'x'}),
                 lambda: self.controller.request_update_profile(PRINCIPAL_UUID, 1, {'status_key': 'inactive'})]
        for case in cases:
            self.assertFalse(case())
        self.assertFalse(self.controller.can_submit('unknown'))
        self.f.transport.request.assert_not_called()
        widget.deleteLater()

    def test_worker_start_failure_releases_secrets_and_presentation(self):
        with patch.object(self.controller._worker, 'start', return_value=False) as start:
            self.assertFalse(self.controller.request_create(CREATE))
        attempt = start.call_args.args[0].__self__
        self.assertIsNone(attempt._pending)
        self.assertIsNone(self.controller.intent)
        self.assertFalse(self.controller.busy)

    def test_reentrant_changed_cannot_submit_during_delivery(self):
        admissions = []
        self.controller.changed.connect(lambda: admissions.append(self.controller.request_profile())
                                        if self.controller.outcome and not admissions else None)
        self.controller.request_update(KEY_UUID, 1, {'phone': '1234'})
        self.finish()
        # finished emits changed once busy clears; this listener only tries once.
        self.assertIn(False, admissions)

    def test_reentrant_detach_in_changed_prevents_completed_delivery(self):
        self.controller.changed.connect(lambda: self.controller.discard_presentation() if self.controller.outcome else None)
        self.controller.request_account(KEY_UUID)
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events, [])
        self.assertIsNone(self.controller.outcome)

    def test_reentrant_logout_in_completed_clears_retained_personal_data(self):
        self.controller.completed.connect(lambda _: self.f.session.invalidate())
        self.controller.request_profile()
        self.finish()
        self.assertIsNone(self.controller.outcome)
        self.assertEqual(self.controller.message, '')

    def test_reentrant_completed_cannot_admit_another_write(self):
        admissions = []
        self.controller.completed.connect(lambda _: admissions.append(self.controller.request_create(CREATE)))
        self.controller.request_create(CREATE)
        self.finish()
        self.assertEqual(admissions, [False])
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_password_confirmed_detaches_own_session_and_delivers_relogin_without_readback(self):
        self.controller.request_change_password(PRINCIPAL_UUID, 1, {**PASSWORD, 'current_password': 'old-synthetic-password'})
        outcome = self.finish()
        self.assertEqual(outcome.result.write_status, 'confirmed')
        self.assertTrue(outcome.result.reauthentication_required)
        self.assertIsNone(self.f.session.principal)
        self.assertIsNone(outcome.current)
        self.assertEqual(self.f.calls('GET'), [])
        self.assertIn('Inicia sesión', self.controller.message)

    def test_password_timeout_detaches_without_retry_or_false_password_confirmation(self):
        self.f.write_hook = lambda _: (_ for _ in ()).throw(APIError('unavailable'))
        self.controller.request_change_password(PRINCIPAL_UUID, 1, {**PASSWORD, 'current_password': 'old-synthetic-password'})
        outcome = self.finish()
        self.assertEqual(outcome.result.write_status, 'unconfirmed')
        self.assertIsNone(self.f.session.principal)
        self.assertEqual(len(self.f.calls('PUT')), 1)
        self.assertEqual(self.f.calls('GET'), [])

    def test_password_422_preserves_session_and_does_not_claim_relogin_required(self):
        self.f.write_hook = lambda _: (_ for _ in ()).throw(APIError('invalid_response', http_status=422))
        self.controller.request_change_password(PRINCIPAL_UUID, 1, {**PASSWORD, 'current_password': 'wrong-synthetic-password'})
        outcome = self.finish()
        self.assertEqual(outcome.result.write_status, 'rejected')
        self.assertFalse(outcome.result.reauthentication_required)
        self.assertIsNotNone(self.f.session.principal)

    def test_late_password_response_does_not_invalidate_or_deliver_to_new_login(self):
        # Complete HTTP off the Qt delivery path, then log in before its queued
        # completion. Never sign_in reentrantly inside the session operation lock.
        with self.queued() as start:
            self.controller.request_change_password(PRINCIPAL_UUID, 1, {**PASSWORD, 'current_password': 'old-synthetic-password'})
        outcome = start.call_args.args[0]()
        self.f.identity['principal_uuid'] = OTHER_UUID
        self.f.session.sign_in('synthetic@example.test', 'synthetic-password')
        start.call_args.args[1](outcome)
        self.assertEqual(self.events, [])
        self.assertEqual(self.f.session.principal.principal_uuid, OTHER_UUID)

    def test_unexpected_secret_exception_is_not_delivered_or_rendered(self):
        secret = PASSWORD['password']
        self.f.write_hook = lambda _: (_ for _ in ()).throw(RuntimeError(secret))
        self.controller.request_create(CREATE)
        outcome = self.finish()
        self.assertEqual(outcome.result.write_status, 'unconfirmed')
        self.assertEqual(outcome.result.error_code, 'unavailable')
        self.assertNotIn(secret, repr(outcome) + self.controller.message)
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_read_failure_clears_previous_observation_and_exposes_only_safe_code(self):
        self.controller.request_profile()
        self.finish()
        self.f.read_hook = lambda _: (_ for _ in ()).throw(RuntimeError('secret-response-body'))
        self.controller.request_profile()
        outcome = self.finish()
        self.assertIsNone(outcome.current)
        self.assertEqual(outcome.read_error, 'unavailable')
        self.assertNotIn('secret-response-body', self.controller.message + repr(outcome))

    def test_unexpected_service_exception_never_crosses_qt_with_secret_arguments(self):
        with patch.object(self.controller.service, 'create', side_effect=RuntimeError(PASSWORD['password'])):
            self.controller.request_create(CREATE)
            outcome = self.finish()
        self.assertIsNone(outcome.result)
        self.assertEqual(outcome.read_error, 'unavailable')
        self.assertNotIn(PASSWORD['password'], repr(outcome) + self.controller.message)
        self.assertIsNone(self.controller._attempt)
