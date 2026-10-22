"""Existing preferences form on the shared controller, synthetic transport only."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')

from copy import deepcopy
from dataclasses import replace
from threading import Event, get_ident
from time import monotonic
import unittest
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, QSettings
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLineEdit

from controllers.api_account_controller import APIAccountController
from services.api_client import APIError
from tests.test_api_accounts import AccountFixture
from tests.test_camera_api import KEY_UUID, PRINCIPAL_UUID
from views.settings_dialog import SettingsDialog


class APIProfileViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.f = AccountFixture()
        self.f.session._principal = replace(self.f.session.principal, scopes=tuple(self.f.identity['scopes']))
        self.controller = APIAccountController(self.f.session)
        self.dialogs, self.releases, self.threads = [], [], []
        original = self.f.request

        def request(method, url, **kwargs):
            self.threads.append(get_ident())
            row = original(method, url, **kwargs)
            if method == 'PATCH' and url.endswith('/profile'):
                self.f.own = deepcopy(row)
            return row
        self.f.transport.request.side_effect = request

    def tearDown(self):
        for release in self.releases:
            release.set()
        for dialog in self.dialogs:
            if not sip.isdeleted(dialog):
                dialog.hide()
        self.wait(lambda: not self.controller.busy)
        for dialog in self.dialogs:
            if not sip.isdeleted(dialog):
                dialog.deleteLater()
        self.controller.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def wait(self, predicate):
        deadline = monotonic() + 4
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def dialog(self, *, show=True):
        dialog = SettingsDialog(None, api_controller=self.controller)
        self.dialogs.append(dialog)
        if show:
            dialog.show()
            self.wait(lambda: not self.controller.busy)
        return dialog

    def edit(self, field, text):
        field.setFocus()
        field.selectAll()
        QTest.keyClicks(field, text)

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

    def test_optional_injection_never_accepts_core_data_or_service(self):
        for values in ({'account': {}}, {'profile_service': Mock()}):
            with self.assertRaises(ValueError):
                SettingsDialog(None, api_controller=self.controller, **values)
        with self.assertRaises(ValueError):
            SettingsDialog(None, api_controller=Mock())

    def test_constructor_has_no_io_and_open_reads_off_qt_without_core(self):
        with patch('views.settings_dialog.ProfileService') as core:
            dialog = self.dialog(show=False)
            self.assertFalse(dialog.profile_button.isEnabled())
            self.f.transport.request.assert_not_called()
            dialog.show()
            self.wait(lambda: not self.controller.busy)
            self.assertEqual(dialog.first_name.text(), 'Ana')
            self.assertEqual(dialog._api_account.user_uuid, PRINCIPAL_UUID)
            self.assertTrue(dialog.profile_button.isEnabled())
            self.assertIsNone(dialog._service)
            self.assertFalse(dialog._writer.running)
            core.assert_not_called()
        self.assertTrue(all(thread != get_ident() for thread in self.threads))

    def test_operator_can_edit_own_profile_without_user_administration(self):
        self.f.identity['role_key'] = self.f.own['role_key'] = 'operator'
        self.f.session._principal = replace(self.f.session.principal, role_key='operator')
        dialog = self.dialog()
        self.assertEqual(dialog.identity.text(), 'Trabajador')
        self.assertFalse(self.controller.can_submit('create'))
        self.edit(dialog.phone, '+52 12345')
        saved = []
        dialog.profile_saved.connect(saved.append)
        dialog.profile_button.click()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(len(saved), 1)
        self.assertEqual(saved[0].phone, '+52 12345')
        self.assertEqual(self.f.calls('PATCH')[0].kwargs['payload'], {'phone': '+52 12345'})

    def test_save_is_one_versioned_patch_then_read_without_password_or_surname_changes(self):
        dialog = self.dialog()
        self.edit(dialog.first_name, 'Maria')
        self.edit(dialog.email, 'maria@example.test')
        dialog.save_profile()
        dialog.save_profile()
        self.wait(lambda: not self.controller.busy)
        call, = self.f.calls('PATCH')
        self.assertEqual(call.kwargs['payload'], {'first_name': 'Maria', 'email': 'maria@example.test'})
        self.assertEqual(call.kwargs['headers']['If-Match'], '"' + PRINCIPAL_UUID + ':1"')
        self.assertEqual(len(self.f.calls('GET')), 2)
        self.assertEqual(dialog._api_account.version, 2)
        self.assertEqual(dialog.first_name.text(), 'Maria')
        self.assertIn('guardado', dialog.account_status.text())

    def test_legacy_unsplit_name_is_preserved_without_guessing_components(self):
        self.f.own.update(name='Legacy Full Name', first_name=None,
                          paternal_last_name=None, maternal_last_name=None)
        dialog = self.dialog()
        self.assertEqual(dialog.first_name.text(), 'Legacy Full Name')
        self.edit(dialog.first_name, 'Another Full Name')
        dialog.save_profile()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.f.calls('PATCH')[0].kwargs['payload'], {'name': 'Another Full Name'})

    def test_poll_preserves_unsaved_draft_and_original_version(self):
        dialog = self.dialog()
        self.edit(dialog.first_name, 'Draft')
        self.f.own.update(first_name='External', version=3)
        dialog._poll_profile()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(dialog.first_name.text(), 'Draft')
        self.assertEqual(dialog._api_account.version, 1)
        self.f.write_hook = lambda _: (_ for _ in ()).throw(APIError('version_conflict'))
        dialog.save_profile()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(dialog.first_name.text(), 'External')
        self.assertEqual(dialog._api_account.version, 3)
        self.assertIn('rechazó', dialog.account_status.text())
        self.assertEqual(len(self.f.calls('PATCH')), 1)

    def test_clean_poll_updates_automatically_and_existing_timer_is_live(self):
        dialog = self.dialog()
        self.assertTrue(dialog._profile_timer.isActive())
        self.assertEqual(dialog._profile_timer.interval(), 15000)
        self.f.own.update(phone='9876', version=3)
        dialog._profile_timer.timeout.emit()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(dialog.phone.text(), '9876')
        self.assertEqual(dialog._api_account.version, 3)

    def test_unavailable_read_recovers_by_poll_without_manual_refresh(self):
        self.f.read_hook = lambda _: (_ for _ in ()).throw(RuntimeError('private diagnostic'))
        dialog = self.dialog()
        self.assertFalse(dialog.profile_button.isEnabled())
        self.assertIn('automáticamente', dialog.account_status.text())
        self.assertNotIn('private', dialog.account_status.text())
        self.f.read_hook = None
        dialog._profile_timer.timeout.emit()
        self.wait(lambda: not self.controller.busy)
        self.assertTrue(dialog.profile_button.isEnabled())

    def test_unconfirmed_write_does_not_emit_success_or_replay_even_after_poll(self):
        dialog = self.dialog()
        self.f.write_hook = lambda _: (_ for _ in ()).throw(APIError('unavailable'))
        saved = []
        dialog.profile_saved.connect(saved.append)
        self.edit(dialog.phone, '9876')
        dialog.save_profile()
        self.wait(lambda: not self.controller.busy)
        self.assertIn('confirmar', dialog.account_status.text())
        self.assertEqual(saved, [])
        dialog._poll_profile()
        self.wait(lambda: not self.controller.busy)
        self.assertIn('confirmar', dialog.account_status.text())
        self.assertEqual(len(self.f.calls('PATCH')), 1)

    def test_missing_read_after_write_disables_stale_version_until_poll(self):
        dialog = self.dialog()
        self.f.read_hook = lambda _: (_ for _ in ()).throw(APIError('unavailable'))
        self.edit(dialog.phone, '9876')
        dialog.save_profile()
        self.wait(lambda: not self.controller.busy)
        self.assertFalse(dialog.profile_button.isEnabled())
        self.assertIn('actualizar', dialog.account_status.text())
        self.f.read_hook = None
        dialog._poll_profile()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(dialog._api_account.version, 2)
        self.assertTrue(dialog.profile_button.isEnabled())

    def test_local_invalid_input_or_unchanged_form_never_dispatches(self):
        dialog = self.dialog()
        dialog.save_profile()
        self.assertIn('No hay cambios', dialog.account_status.text())
        for field, text in ((dialog.email, 'invalid'), (dialog.first_name, ''), (dialog.phone, 'abc')):
            dialog.email.setText('ana@example.test')
            dialog.first_name.setText('Ana')
            dialog.phone.setText('')
            field.setText(text)
            dialog.save_profile()
        self.assertFalse(self.f.calls('PATCH'))

    def test_hiding_read_discards_pii_and_reopens_with_new_read(self):
        dialog = self.dialog()
        entered, release = self.block('read')
        dialog._poll_profile()
        self.wait(entered.is_set)
        dialog.reject()
        self.assertFalse(dialog.isVisible())
        self.assertFalse(dialog._profile_timer.isActive())
        self.assertEqual(dialog.email.text(), '')
        self.assertIsNone(dialog._api_account)
        self.assertTrue(self.controller.busy)
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(dialog.email.text(), '')
        self.f.read_hook = None
        dialog.show()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(dialog.email.text(), 'ana@example.test')

    def test_hiding_started_write_never_aborts_or_emits_late_profile(self):
        dialog = self.dialog()
        entered, release = self.block('write')
        saved = []
        dialog.profile_saved.connect(saved.append)
        self.edit(dialog.phone, '9876')
        dialog.save_profile()
        self.wait(entered.is_set)
        dialog.reject()
        self.assertFalse(dialog.isVisible())
        self.assertTrue(self.controller.busy)
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(saved, [])
        self.assertEqual(len(self.f.calls('PATCH')), 1)
        self.assertEqual(self.f.own['phone'], '9876')

    def test_close_during_admission_does_not_leave_dialog_owning_queued_work(self):
        dialog = self.dialog()
        self.edit(dialog.phone, '9876')
        self.controller.changed.connect(dialog.reject)
        dialog.save_profile()
        self.wait(lambda: not self.controller.busy)
        self.assertFalse(dialog.isVisible())
        self.assertIsNone(dialog._api_intent)
        self.assertIsNone(dialog._api_account)

    def test_generation_switch_cannot_deliver_or_write_as_next_login(self):
        dialog = self.dialog()
        entered, release = self.block('read')
        dialog._poll_profile()
        self.wait(entered.is_set)
        release.set()
        self.f.session.invalidate()  # After HTTP releases the lock, before Qt delivery.
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(dialog.email.text(), '')
        self.f.session.sign_in('api@example.invalid', 'synthetic-password')
        dialog.save_profile()
        dialog._poll_profile()
        self.assertFalse(self.f.calls('PATCH'))
        self.assertEqual(dialog.email.text(), '')

    def test_external_controller_work_cannot_populate_profile_form(self):
        dialog = self.dialog()
        previous = dialog.email.text()
        self.controller.request_account(KEY_UUID)
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(dialog.email.text(), previous)
        self.assertEqual(dialog._api_account.user_uuid, PRINCIPAL_UUID)

    def test_discarded_presentation_recovers_by_poll_without_replaying_write(self):
        dialog = self.dialog()
        entered, release = self.block('write')
        self.edit(dialog.phone, '9876')
        dialog.save_profile()
        self.wait(entered.is_set)
        self.controller.discard_presentation()
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNone(dialog._api_intent)
        self.assertFalse(dialog.profile_button.isEnabled())
        dialog._poll_profile()
        self.wait(lambda: not self.controller.busy)
        self.assertTrue(dialog.profile_button.isEnabled())
        self.assertEqual(dialog.phone.text(), '9876')
        self.assertEqual(len(self.f.calls('PATCH')), 1)

    def test_signal_receiver_can_destroy_form_during_delivery(self):
        dialog = self.dialog()

        def destroy(_):
            dialog.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        dialog.profile_saved.connect(destroy)
        self.edit(dialog.phone, '9876')
        dialog.save_profile()
        self.wait(lambda: not self.controller.busy)
        self.assertTrue(sip.isdeleted(dialog))
        self.assertEqual(len(self.f.calls('PATCH')), 1)

    def test_admission_signal_receiver_can_destroy_form_without_using_deleted_fields(self):
        dialog = self.dialog()

        def destroy():
            if not sip.isdeleted(dialog):
                dialog.deleteLater()
                QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.controller.changed.connect(destroy)
        self.edit(dialog.phone, '9876')
        dialog.save_profile()
        self.wait(lambda: not self.controller.busy)
        self.assertTrue(sip.isdeleted(dialog))

    def test_no_session_is_fail_closed_without_core_or_request(self):
        self.f.session.invalidate()
        with patch('views.settings_dialog.ProfileService') as core:
            dialog = self.dialog()
            self.assertFalse(dialog.profile_button.isEnabled())
            self.assertEqual(dialog.email.text(), '')
            self.assertIsNone(dialog._api_account)
            self.f.transport.request.assert_not_called()
            core.assert_not_called()

    def test_no_write_scope_preserves_read_but_disables_save(self):
        self.f.identity['scopes'].remove('profile:write')
        self.f.session._principal = replace(self.f.session.principal, scopes=tuple(self.f.identity['scopes']))
        dialog = self.dialog()
        self.assertEqual(dialog.first_name.text(), 'Ana')
        self.assertFalse(dialog.profile_button.isEnabled())
        self.edit(dialog.phone, '1234')
        dialog.save_profile()
        self.assertFalse(self.f.calls('PATCH'))

    def test_site_or_client_change_invalidates_existing_dialog(self):
        dialog = self.dialog()
        self.f.session.api = Mock()
        self.controller.changed.emit()
        self.assertEqual(dialog.email.text(), '')
        self.assertFalse(dialog.profile_button.isEnabled())
        self.assertIsNone(dialog._api_account)

    def test_current_form_and_theme_preserved_for_all_palettes(self):
        from views.theme import PALETTES, apply_application_theme
        dialog = self.dialog()
        for key in PALETTES:
            with patch('views.theme.ui_preferences', return_value={
                    'palette': key, 'font_percent': 120, 'contrast': False}):
                apply_application_theme(self.app)
                self.app.processEvents()
                self.assertEqual(dialog.email.text(), 'ana@example.test')
                self.assertEqual(dialog.tabs.tabText(0), 'Apariencia')
                self.assertEqual(dialog.tabs.tabText(1), 'Mi cuenta')
        with patch('views.theme.ui_preferences', return_value={
                'palette': 'hydrobox', 'font_percent': 100, 'contrast': False}):
            apply_application_theme(self.app)

    def test_appearance_remains_local_without_api_mutation(self):
        dialog = self.dialog()
        dialog.palette_choice.setCurrentIndex(dialog.palette_choice.findData('oceano'))
        with patch('views.settings_dialog.QSettings') as settings, patch('views.settings_dialog.apply_application_theme') as theme:
            settings.return_value.status.return_value = QSettings.NoError
            dialog.save_preferences()
            self.wait(lambda: theme.called)
            settings.return_value.setValue.assert_any_call('palette', 'oceano')
        self.assertFalse(self.f.calls('PATCH'))
        self.assertFalse(dialog.isVisible())

    def password_form(self, dialog, current='old-synthetic-password', new='new-synthetic-password', confirmation=None):
        dialog.tabs.setCurrentIndex(1)
        dialog.password_link.click()
        dialog.current_password.setText(current)
        dialog.new_password.setText(new)
        dialog.password_confirmation.setText(new if confirmation is None else confirmation)

    def assert_passwords_empty(self, dialog):
        for field in (dialog.current_password, dialog.new_password, dialog.password_confirmation):
            self.assertEqual(field.text(), '')
            self.assertEqual(field.echoMode(), QLineEdit.Password)

    def test_own_password_is_separate_versioned_put_off_qt_then_normal_relogin(self):
        dialog = self.dialog()
        self.edit(dialog.phone, '9876')  # Password does not implicitly save this draft.
        self.password_form(dialog, current=' old-synthetic-password ', new=' new-synthetic-password ')
        relogin, saved = [], []
        dialog.authentication_required.connect(lambda: relogin.append(True))
        dialog.profile_saved.connect(saved.append)
        dialog.password_button.click()
        self.assert_passwords_empty(dialog)
        self.assertTrue(self.controller.busy)
        self.assertFalse(dialog.profile_button.isEnabled())
        self.assertFalse(dialog.password_button.isEnabled())
        self.wait(lambda: not self.controller.busy)
        call, = self.f.calls('PUT')
        self.assertTrue(call.args[1].endswith('/profile/password'))
        self.assertEqual(call.kwargs['payload'], dict(current_password=' old-synthetic-password ',
                         password=' new-synthetic-password ', password_confirmation=' new-synthetic-password '))
        self.assertEqual(call.kwargs['headers']['If-Match'], '"' + PRINCIPAL_UUID + ':1"')
        self.assertFalse(self.f.calls('PATCH'))
        self.assertEqual(len(self.f.calls('GET')), 1)  # Initial profile only, no password proof by GET.
        self.assertEqual(relogin, [True])
        self.assertEqual(saved, [])
        self.assertIsNone(self.f.session.principal)
        self.assertFalse(dialog._profile_timer.isActive())
        self.assertIn('Contraseña cambiada', dialog.password_status.text())
        self.assertIn('Inicia sesión', dialog.account_status.text())
        self.assertTrue(all(thread != get_ident() for thread in self.threads))
        self.assertNotIn('new-synthetic-password', repr(self.controller.outcome) + self.controller.message)

    def test_operator_password_uses_profile_scope_not_admin_reset(self):
        self.f.identity['role_key'] = self.f.own['role_key'] = 'operator'
        self.f.session._principal = replace(self.f.session.principal, role_key='operator',
            scopes=('profile:read', 'profile:write'))
        dialog = self.dialog()
        self.password_form(dialog)
        dialog.password_button.click()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(len(self.f.calls('PUT')), 1)
        self.assertTrue(self.f.calls('PUT')[0].args[1].endswith('/profile/password'))
        self.assertIsNone(self.f.session.principal)

    def test_own_password_invalid_fields_never_dispatch_or_echo_secrets(self):
        dialog = self.dialog()
        for current, new, confirmation in (('', 'new-synthetic-password', None),
                ('old-synthetic-password', 'short', None),
                ('old-synthetic-password', 'new-synthetic-password', 'mismatch'),
                ('old-synthetic-password', 'á' * 37, None),
                ('old-synthetic-password', 'synthetic\0password', None)):
            with self.subTest(length=len(new)):
                self.password_form(dialog, current, new, confirmation)
                dialog.password_button.click()
                self.assertIn('Revisa', dialog.password_status.text())
                self.assertNotIn('synthetic', dialog.password_status.text())
        self.assertFalse(self.f.calls('PUT'))
        self.assertIsNotNone(self.f.session.principal)

    def test_own_password_422_rejection_preserves_session_and_requires_reentry(self):
        dialog = self.dialog()
        self.edit(dialog.phone, '9876')
        self.f.write_hook = lambda _: (_ for _ in ()).throw(APIError('invalid_response', http_status=422))
        relogin = []
        dialog.authentication_required.connect(lambda: relogin.append(True))
        self.password_form(dialog)
        dialog.password_button.click()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(relogin, [])
        self.assertIsNotNone(self.f.session.principal)
        self.assertIn('rechazó', dialog.password_status.text())
        self.assertTrue(dialog.password_button.isEnabled())
        self.assertEqual(dialog.phone.text(), '9876')  # Separate profile draft is not overwritten.
        self.assert_passwords_empty(dialog)
        dialog.password_button.click()
        self.assertEqual(len(self.f.calls('PUT')), 1)  # No replay of consumed fields.
        self.assertEqual(len(self.f.calls('GET')), 2)

    def test_own_password_uncertain_requires_relogin_without_retry_or_readback(self):
        dialog = self.dialog()
        self.f.write_hook = lambda _: (_ for _ in ()).throw(APIError('unavailable'))
        relogin = []
        dialog.authentication_required.connect(lambda: relogin.append(True))
        self.password_form(dialog)
        dialog.password_button.click()
        self.wait(lambda: not self.controller.busy)
        dialog._poll_profile()
        dialog.password_button.click()
        self.assertEqual(relogin, [True])
        self.assertIsNone(self.f.session.principal)
        self.assertEqual(len(self.f.calls('PUT')), 1)
        self.assertEqual(len(self.f.calls('GET')), 1)
        self.assertIn('No se pudo confirmar', dialog.password_status.text())
        self.assertNotIn('Contraseña cambiada', dialog.password_status.text())
        self.assert_passwords_empty(dialog)

    def test_own_password_disabled_without_write_scope(self):
        self.f.identity['scopes'] = ['profile:read']
        self.f.session._principal = replace(self.f.session.principal, scopes=('profile:read',))
        dialog = self.dialog()
        self.assertFalse(dialog.password_link.isEnabled())
        self.password_form(dialog)
        dialog._save_api_password()
        self.assertFalse(dialog.password_button.isEnabled())
        self.assertFalse(self.f.calls('PUT'))

    def test_own_password_back_or_hide_clears_fields_even_if_unmasked(self):
        dialog = self.dialog()
        self.password_form(dialog)
        dialog.new_password.setEchoMode(QLineEdit.Normal)
        dialog.password_back.click()
        self.assertEqual(dialog.account_pages.currentIndex(), 0)
        self.assert_passwords_empty(dialog)
        self.password_form(dialog)
        dialog.hide()
        self.assert_passwords_empty(dialog)
        self.assertEqual(dialog.account_pages.currentIndex(), 0)
        self.assertFalse(self.f.calls('PUT'))

    def test_own_password_in_flight_cannot_overlap_profile_or_another_password(self):
        dialog = self.dialog()
        entered, release = self.block('write')
        self.password_form(dialog)
        dialog.password_button.click()
        self.wait(entered.is_set)
        dialog._save_api_password()
        dialog.save_profile()
        dialog._poll_profile()
        self.assertTrue(self.controller.busy)
        self.assertEqual(dialog.password_button.text(), 'Cambiando contraseña…')
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(len(self.f.calls('PUT')), 1)
        self.assertFalse(self.f.calls('PATCH'))

    def test_hiding_started_password_drops_delivery_not_started_http(self):
        dialog = self.dialog()
        entered, release = self.block('write')
        relogin = []
        dialog.authentication_required.connect(lambda: relogin.append(True))
        self.password_form(dialog)
        dialog.password_button.click()
        self.wait(entered.is_set)
        dialog.reject()
        self.assertTrue(self.controller.busy)
        self.assert_passwords_empty(dialog)
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNone(self.f.session.principal)
        self.assertEqual(len(self.f.calls('PUT')), 1)
        self.assertEqual(relogin, [])

    def test_queued_password_close_cancels_payload_and_never_sends(self):
        dialog = self.dialog()
        self.password_form(dialog)
        with patch.object(self.controller._worker, 'start', return_value=True) as start:
            dialog.password_button.click()
        attempt = self.controller._attempt
        dialog.reject()
        outcome = start.call_args.args[0]()
        self.assertIsNone(outcome.result)  # Cancelled before admission reaches HTTP.
        self.assertNotIn('synthetic-password', repr(attempt))
        self.assertFalse(self.f.calls('PUT'))
        self.assertIsNotNone(self.f.session.principal)

    def test_old_password_completion_cannot_request_logout_of_new_login(self):
        dialog = self.dialog()
        relogin = []
        dialog.authentication_required.connect(lambda: relogin.append(True))
        self.password_form(dialog)
        with patch.object(self.controller._worker, 'start', return_value=True) as start:
            dialog.password_button.click()
        outcome = start.call_args.args[0]()
        self.f.session.sign_in('synthetic@example.test', 'synthetic-password')
        start.call_args.args[1](outcome)
        self.assertEqual(relogin, [])
        self.assertIsNotNone(self.f.session.principal)
        self.assertNotIn('Contraseña cambiada', dialog.account_status.text())
        self.assert_passwords_empty(dialog)

    def test_relogin_receiver_can_destroy_password_form_during_delivery(self):
        dialog = self.dialog()

        def destroy():
            dialog.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        dialog.authentication_required.connect(destroy)
        self.password_form(dialog)
        dialog.password_button.click()
        self.wait(lambda: not self.controller.busy)
        self.assertTrue(sip.isdeleted(dialog))
        self.assertEqual(len(self.f.calls('PUT')), 1)

    def test_fast_password_detachment_before_admission_returns_preserves_relogin(self):
        dialog = self.dialog()
        relogin, deliveries = [], []
        dialog.authentication_required.connect(lambda: relogin.append(True))
        self.password_form(dialog)

        def fast_worker(operation, ready, failed):
            # Deterministic completion of HTTP before request() returns; Qt
            # delivery is still later, like a very fast background worker.
            deliveries.append((ready, operation()))
            return True
        with patch.object(self.controller._worker, 'start', side_effect=fast_worker):
            dialog.password_button.click()
        self.assertIsNone(self.f.session.principal)
        self.assertIsNotNone(dialog._api_intent)
        ready, outcome = deliveries[0]
        ready(outcome)
        self.controller.changed.emit()
        self.assertEqual(relogin, [True])
        self.assertIn('Contraseña cambiada', dialog.password_status.text())
        self.assertEqual(len(self.f.calls('PUT')), 1)

    def test_password_relogin_notice_is_not_reused_by_subsequent_session(self):
        dialog = self.dialog()
        self.password_form(dialog)
        dialog.password_button.click()
        self.wait(lambda: not self.controller.busy)
        self.assertIn('Contraseña cambiada', dialog.account_status.text())
        self.f.session.sign_in('synthetic@example.test', 'synthetic-password')
        self.controller.changed.emit()
        self.assertNotIn('Contraseña cambiada', dialog.account_status.text())
        self.assertFalse(dialog.password_button.isEnabled())
        self.assert_passwords_empty(dialog)

    def test_password_admission_reentrant_destruction_never_touches_deleted_inputs(self):
        dialog = self.dialog()
        self.password_form(dialog)

        def destroy():
            if not sip.isdeleted(dialog):
                dialog.deleteLater()
                QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.controller.changed.connect(destroy)
        dialog.password_button.click()
        self.wait(lambda: not self.controller.busy)
        self.assertTrue(sip.isdeleted(dialog))
        self.assertLessEqual(len(self.f.calls('PUT')), 1)

    def test_core_preferences_do_not_offer_api_password_or_new_login(self):
        dialog = SettingsDialog(None)
        self.dialogs.append(dialog)
        self.assertFalse(hasattr(dialog, 'password_button'))
        self.assertFalse(hasattr(dialog, 'account_pages'))

    def test_password_page_remains_themed_without_losing_fields(self):
        from views.theme import PALETTES, apply_application_theme
        dialog = self.dialog()
        self.password_form(dialog)
        for key in PALETTES:
            with patch('views.theme.ui_preferences', return_value={
                    'palette': key, 'font_percent': 120, 'contrast': False}):
                apply_application_theme(self.app)
                self.app.processEvents()
                self.assertEqual(dialog.current_password.text(), 'old-synthetic-password')
                self.assertEqual(dialog.new_password.echoMode(), QLineEdit.Password)
                self.assertEqual(dialog.account_pages.currentIndex(), 1)
        with patch('views.theme.ui_preferences', return_value={
                'palette': 'hydrobox', 'font_percent': 100, 'contrast': False}):
            apply_application_theme(self.app)


if __name__ == '__main__':
    unittest.main()
