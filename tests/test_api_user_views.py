"""Existing users forms through one shared API owner; synthetic accounts only."""
import os
os.environ.setdefault('QT_QPA_PLATFORM', 'offscreen')
from copy import deepcopy
from dataclasses import replace
from threading import Event, get_ident
from time import monotonic
import unittest
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLineEdit, QMessageBox, QWidget

from controllers.api_account_controller import APIAccountController
from services.api_client import APIError
from tests.test_api_accounts import AccountFixture
from tests.test_api_monitoring import page
from tests.test_camera_api import KEY_UUID
from views import user_management_view as users


class APIUserViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.f = AccountFixture()
        self.f.session._principal = replace(self.f.session.principal, scopes=tuple(self.f.identity['scopes']))
        self.controller = APIAccountController(self.f.session)
        self.parent = QWidget()
        self.parent.resize(1200, 820)
        self.parent.get_authenticated_user_id = Mock(side_effect=AssertionError('No Core actor'))
        self.parent.show()
        self.views, self.releases, self.threads = [], [], []
        self.saved_rows = None
        original = self.f.request

        def request(method, url, **kwargs):
            self.threads.append(get_ident())
            row = original(method, url, **kwargs)
            if method == 'PATCH':
                self.f.item = deepcopy(row)
                self.f.listing = page([deepcopy(row)])
            elif method == 'DELETE':
                self.f.item.update(status_key='inactive', version=2)
                self.f.listing = page([])
            elif method == 'PUT':
                self.f.item['version'] += 1
                self.f.listing = page([deepcopy(self.f.item)])
            return row
        self.f.transport.request.side_effect = request
        self.core = patch.object(users.USER_REPOSITORY, 'list_users', side_effect=AssertionError('No Core read'))
        self.core.start()

    def tearDown(self):
        for release in self.releases:
            release.set()
        for view in self.views:
            if not sip.isdeleted(view):
                view.hide()
        self.wait(lambda: not self.controller.busy)
        for view in self.views:
            if not sip.isdeleted(view):
                view.deleteLater()
        self.controller.deleteLater()
        self.parent.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.core.stop()

    def wait(self, predicate):
        deadline = monotonic() + 5
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def view(self, show=True):
        view = users.UserManagementView(self.parent, api_controller=self.controller)
        self.views.append(view)
        view.resize(1180, 800)
        if show:
            view.show()
            self.wait(lambda: not self.controller.busy)
        return view

    def settle(self, view):
        self.wait(lambda: not self.controller.busy and view._load_status == 'ready'
                  and view._api_request is None and not view._api_refresh_due)

    def registration(self, view):
        root = view._open_user_dialog(lambda interaction: users.RegistrationDialog(view, interaction=interaction))
        self.assertIsNotNone(root)
        root.show()
        form = root.registration_view
        for field, value in (('first_name_input', 'Maria'), ('paternal_last_name_input', 'Perez'),
                             ('maternal_last_name_input', 'Lopez'), ('email_input', 'maria@example.test'),
                             ('phone_input', '+52 1234'), ('password_input', ' synthetic-password ')):
            getattr(form, field).input_field.setText(value)
        form.role_combo.setCurrentText('Trabajador')
        return root, form

    def editor(self, view):
        view.open_edit_dialog(view.all_users[0])
        return view.edit_dialog

    def block(self, stage):
        entered, release = Event(), Event()
        self.releases.append(release)

        def hold(row):
            entered.set()
            if not release.wait(4):
                raise AssertionError('Synthetic worker was not released.')
            return row
        setattr(self.f, stage + '_hook', hold)
        return entered, release

    def test_constructor_never_reads_and_show_uses_bounded_page_off_qt_without_core_id(self):
        view = self.view(show=False)
        self.f.transport.request.assert_not_called()
        view.show()
        self.settle(view)
        self.assertEqual(len(view.all_users), 1)
        self.assertEqual(view.all_users[0]['user_uuid'], KEY_UUID)
        self.assertNotIn('id', view.all_users[0])
        self.assertIn('1 usuario en esta página', view.api_page_label.text())
        self.assertEqual(self.f.calls('GET')[0].kwargs['query'], dict(limit=50, status_key='active'))
        self.assertFalse(view._reader.running or view._user_writer.running)
        self.parent.get_authenticated_user_id.assert_not_called()
        self.assertTrue(all(thread != get_ident() for thread in self.threads))

    def test_operator_or_no_session_never_reads_users(self):
        self.f.session._principal = replace(self.f.session.principal, role_key='operator')
        view = self.view()
        self.assertEqual(view.all_users, [])
        self.assertFalse(view.add_user_button.isEnabled())
        self.f.transport.request.assert_not_called()

    def test_search_role_and_timer_use_server_query_without_clearing_filters(self):
        view = self.view()
        view.input_field.input_field.setText('Ana')
        view.role_filter_combo.setCurrentIndex(2)
        self.settle(view)
        expected = dict(limit=50, status_key='active', q='Ana', role_key='operator')
        self.assertEqual(self.f.calls('GET')[-1].kwargs['query'], expected)
        view._auto_refresh_timer.timeout.emit()
        self.settle(view)
        self.assertEqual(self.f.calls('GET')[-1].kwargs['query'], expected)
        self.assertEqual(view.input_field.input_field.text(), 'Ana')
        self.assertEqual(view.role_filter_combo.currentIndex(), 2)

    def test_pagination_is_explicit_bounded_and_previous_restores_cursor(self):
        self.f.listing = page([deepcopy(self.f.item)], True, 'next-token')
        view = self.view()
        self.assertTrue(view.api_next_button.isEnabled())
        self.f.listing = page([])
        view.api_next_button.click()
        self.settle(view)
        self.assertEqual(self.f.calls('GET')[-1].kwargs['query']['cursor'], 'next-token')
        self.assertTrue(view.api_previous_button.isEnabled())
        self.assertEqual(view.all_users, [])
        self.f.listing = page([deepcopy(self.f.item)])
        view.api_previous_button.click()
        self.settle(view)
        self.assertNotIn('cursor', self.f.calls('GET')[-1].kwargs['query'])
        self.assertFalse(view.api_previous_button.isEnabled())

    def test_read_failure_recovers_by_timer_without_manual_action_or_private_error(self):
        self.f.read_hook = lambda _: (_ for _ in ()).throw(RuntimeError('SQL private@example.invalid'))
        view = self.view()
        self.assertEqual(view._load_status, 'error')
        self.assertIn('automáticamente', view.load_notice.text())
        self.assertNotIn('SQL', view.load_notice.text())
        self.f.read_hook = None
        view._auto_refresh_timer.timeout.emit()
        self.settle(view)
        self.assertEqual(len(view.all_users), 1)

    def test_delayed_filter_result_cannot_restore_old_query(self):
        view = self.view()
        entered, release = self.block('read')
        view.load_data_async()
        self.wait(entered.is_set)
        view.input_field.input_field.setText('Luis')
        self.f.listing = page([])
        release.set()
        self.settle(view)
        self.assertEqual(self.f.calls('GET')[-1].kwargs['query']['q'], 'Luis')
        self.assertEqual(view.all_users, [])

    def test_create_reuses_form_preserves_password_bytes_and_refreshes_current_filters(self):
        view = self.view()
        view.input_field.input_field.setText('Ana')
        view.role_filter_combo.setCurrentIndex(2)
        self.settle(view)
        root, form = self.registration(view)
        form.password_input.input_field.setEchoMode(QLineEdit.Normal)
        with (patch('views.registration_view.hash_password', side_effect=AssertionError('No local hash')),
              patch.object(users.USER_REPOSITORY, 'create_user', side_effect=AssertionError('No Core write'))):
            form.register_action()
        self.assertEqual(form.password_input.input_field.text(), '')
        self.settle(view)
        self.assertEqual(len(self.f.calls('POST')), 1)
        self.assertEqual(self.f.calls('POST')[0].kwargs['payload']['password'], ' synthetic-password ')
        self.assertEqual(self.f.calls('GET')[-1].kwargs['query']['q'], 'Ana')
        self.assertEqual(self.f.calls('GET')[-1].kwargs['query']['role_key'], 'operator')
        self.assertIn('guardado', view.load_notice.text())

    def test_create_conflict_is_not_success_or_adoption_by_email(self):
        view = self.view()
        self.f.write_hook = lambda _: (_ for _ in ()).throw(APIError('conflict'))
        root, form = self.registration(view)
        form.register_action()
        self.settle(view)
        self.assertIn('rechazó', view.load_notice.text())
        self.assertEqual(len(self.f.calls('POST')), 1)
        self.assertFalse(self.f.calls('PATCH') or self.f.calls('PUT'))

    def test_invalid_registration_never_reaches_api_or_core(self):
        view = self.view()
        root, form = self.registration(view)
        form.email_input.input_field.setText('invalid')
        form.register_action()
        self.assertFalse(self.f.calls('POST'))
        self.assertIn('correo', form._api_status.text())
        form.email_input.input_field.setText('test@example.test')
        form.password_input.input_field.setText('short')
        form.register_action()
        self.assertFalse(self.f.calls('POST'))

    def test_edit_uses_original_uuid_version_partial_patch_and_separate_password(self):
        view = self.view()
        dialog = self.editor(view)
        dialog.first_name_input.input_field.setText('Maria')
        saved = []
        dialog.data_updated.connect(lambda: saved.append(True))
        with patch.object(users.USER_REPOSITORY, 'update_user', side_effect=AssertionError('No Core write')):
            dialog.save_changes()
        self.settle(view)
        self.assertEqual(len(saved), 1)
        call, = self.f.calls('PATCH')
        self.assertTrue(call.args[1].endswith('/users/' + KEY_UUID))
        self.assertEqual(call.kwargs['payload'], {'first_name': 'Maria'})
        self.assertEqual(call.kwargs['headers']['If-Match'], '"' + KEY_UUID + ':1"')
        self.assertFalse(self.f.calls('PUT'))
        self.assertEqual(view.all_users[0]['nombre'], 'Maria')

    def test_legacy_full_name_is_not_split_or_forced_to_have_surnames(self):
        self.f.item.update(first_name=None, paternal_last_name=None, maternal_last_name=None, name='Legacy Full Name')
        self.f.listing = page([deepcopy(self.f.item)])
        view = self.view()
        dialog = self.editor(view)
        self.assertEqual(dialog.first_name_input.input_field.text(), 'Legacy Full Name')
        self.assertFalse(dialog.paternal_last_name_input.input_field.isEnabled())
        dialog.first_name_input.input_field.setText('New Full Name')
        dialog.save_changes()
        self.settle(view)
        self.assertEqual(self.f.calls('PATCH')[0].kwargs['payload'], {'name': 'New Full Name'})

    def test_patch_conflict_refreshes_list_without_replaying_or_success_signal(self):
        view = self.view()
        dialog = self.editor(view)
        saved = []
        dialog.data_updated.connect(lambda: saved.append(True))
        self.f.item.update(first_name='External', version=3)
        self.f.listing = page([deepcopy(self.f.item)])
        self.f.write_hook = lambda _: (_ for _ in ()).throw(APIError('version_conflict'))
        dialog.first_name_input.input_field.setText('Draft')
        dialog.save_changes()
        self.settle(view)
        self.assertEqual(len(self.f.calls('PATCH')), 1)
        self.assertEqual(saved, [])
        self.assertEqual(view.all_users[0]['nombre'], 'External')
        self.assertIn('rechazó', view.load_notice.text())

    def test_unconfirmed_edit_never_becomes_success_after_observation(self):
        view = self.view()
        dialog = self.editor(view)
        self.f.write_hook = lambda _: (_ for _ in ()).throw(APIError('unavailable'))
        saved = []
        dialog.data_updated.connect(lambda: saved.append(True))
        dialog.first_name_input.input_field.setText('Draft')
        dialog.save_changes()
        self.settle(view)
        self.assertIn('confirmar', view.load_notice.text())
        self.assertEqual(saved, [])
        self.assertEqual(len(self.f.calls('PATCH')), 1)

    def test_deactivate_reuses_confirmation_chain_and_never_core_id(self):
        view = self.view()
        view.open_delete_dialog(view.all_users[0])
        dialog = view.delete_dialog
        dialog.accept_deletion()
        with patch.object(users.USER_REPOSITORY, 'deactivate_user', side_effect=AssertionError('No Core write')):
            dialog.confirmation_dialog.delete_user()
        self.settle(view)
        self.assertEqual(view.all_users, [])
        self.assertEqual(len(self.f.calls('DELETE')), 1)
        self.assertEqual(self.f.calls('DELETE')[0].kwargs['headers']['If-Match'], '"' + KEY_UUID + ':1"')

    def test_reset_password_is_explicit_separate_put_without_patch_or_password_trimming(self):
        view = self.view()
        dialog = self.editor(view)
        dialog.password_input.input_field.setText(' password-with-spaces ')
        with patch('views.api_users.exec_message_box', return_value=QMessageBox.Yes):
            dialog.api_reset_button.click()
        self.assertEqual(dialog.password_input.input_field.text(), '')
        self.settle(view)
        self.assertEqual(len(self.f.calls('PUT')), 1)
        self.assertEqual(self.f.calls('PUT')[0].kwargs['payload']['password'], ' password-with-spaces ')
        self.assertFalse(self.f.calls('PATCH'))

    def test_combined_data_and_password_are_not_silently_two_mutations(self):
        view = self.view()
        dialog = self.editor(view)
        dialog.first_name_input.input_field.setText('Changed')
        dialog.password_input.input_field.setText('synthetic-password')
        dialog.save_changes()
        with patch('views.api_users.exec_message_box') as question:
            dialog.api_reset_button.click()
            question.assert_not_called()
        self.assertFalse(self.f.calls('PATCH') or self.f.calls('PUT'))
        self.assertIn('primero', dialog._api_status.text())

    def test_reset_confirmation_revalidates_session_before_using_password(self):
        view = self.view()
        dialog = self.editor(view)
        dialog.password_input.input_field.setText('synthetic-password')

        def changed(*args, **kwargs):
            self.f.session.invalidate()
            return QMessageBox.Yes
        with patch('views.api_users.exec_message_box', side_effect=changed):
            dialog.api_reset_button.click()
        self.assertFalse(self.f.calls('PUT'))

    def test_modal_draft_stays_until_cancel_and_then_auto_refreshes(self):
        view = self.view()
        dialog = self.editor(view)
        dialog.first_name_input.input_field.setText('Draft')
        self.f.item.update(first_name='External', version=3)
        self.f.listing = page([deepcopy(self.f.item)])
        before = len(self.f.calls('GET'))
        view._auto_refresh_timer.timeout.emit()
        self.assertEqual(len(self.f.calls('GET')), before)
        self.assertEqual(dialog.first_name_input.input_field.text(), 'Draft')
        dialog.reject()
        self.wait(lambda: bool(view.all_users) and view.all_users[0]['nombre'] == 'External' and not self.controller.busy)
        self.assertEqual(view.all_users[0]['nombre'], 'External')

    def test_close_started_write_discards_delivery_not_http_or_busy_slot(self):
        view = self.view()
        dialog = self.editor(view)
        entered, release = self.block('write')
        dialog.first_name_input.input_field.setText('New')
        dialog.save_changes()
        self.wait(entered.is_set)
        dialog.reject()
        self.assertTrue(self.controller.busy)
        release.set()
        self.settle(view)
        self.assertEqual(len(self.f.calls('PATCH')), 1)
        self.assertEqual(view.all_users[0]['nombre'], 'New')
        self.assertIn('no se confirmó', view.load_notice.text())

    def test_hide_page_clears_pii_and_old_read_cannot_restore_it(self):
        view = self.view()
        entered, release = self.block('read')
        view.load_data_async()
        self.wait(entered.is_set)
        view.hide()
        self.assertEqual(view.all_users, [])
        self.assertIsNone(view._api_page)
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(view.all_users, [])
        view.show()
        self.settle(view)
        self.assertEqual(len(view.all_users), 1)

    def test_session_switch_during_read_clears_old_list_and_dialogs(self):
        view = self.view()
        entered, release = self.block('read')
        view.load_data_async()
        self.wait(entered.is_set)
        release.set()
        self.f.session.invalidate()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(view.all_users, [])
        self.assertFalse(view.add_user_button.isEnabled())

    def test_no_write_scope_keeps_list_but_disables_actions(self):
        self.f.identity['scopes'].remove('user:write')
        self.f.session._principal = replace(self.f.session.principal, scopes=tuple(self.f.identity['scopes']))
        view = self.view()
        self.assertEqual(len(view.all_users), 1)
        self.assertFalse(view.add_user_button.isEnabled())
        view.open_edit_dialog(view.all_users[0])
        self.assertIsNone(view._user_interaction)

    def test_external_profile_work_cannot_replace_user_cards(self):
        view = self.view()
        self.controller.request_profile()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(view.all_users[0]['user_uuid'], KEY_UUID)

    def test_closed_queued_registration_releases_payload_before_any_post(self):
        view = self.view()
        root, form = self.registration(view)
        jobs = []

        def queued(operation, success, failure):
            self.controller._worker.running = True
            jobs.append((operation, success))
            return True
        with patch.object(self.controller._worker, 'start', side_effect=queued):
            form.register_action()
            self.assertEqual(form.password_input.input_field.text(), '')
            self.assertNotIn('synthetic-password', repr(view._api_request))
            root.reject()
            self.assertIsNone(self.controller._attempt._pending)
        operation, success = jobs[0]
        success(operation())
        self.controller._worker.running = False
        self.controller._worker.finished.emit()
        self.settle(view)
        self.assertFalse(self.f.calls('POST'))

    def test_forged_target_outside_rendered_page_cannot_open_or_mutate(self):
        view = self.view()
        forged = {**view.all_users[0], 'api_account': replace(view.all_users[0]['api_account'], version=99)}
        view.open_edit_dialog(forged)
        view.open_delete_dialog(forged)
        self.assertIsNone(view._user_interaction)
        self.assertFalse(self.f.calls('PATCH') or self.f.calls('DELETE'))

    def test_legacy_full_name_does_not_duplicate_nullable_components_on_card(self):
        self.f.item.update(first_name=None, paternal_last_name='Del Rio')
        self.f.listing = page([deepcopy(self.f.item)])
        view = self.view()
        self.assertEqual(view.all_users[0]['nombre'], self.f.item['name'])
        self.assertEqual(view.all_users[0]['apellido_paterno'], '')

    def test_list_read_finishing_after_editor_open_does_not_overwrite_draft(self):
        view = self.view()
        entered, release = self.block('read')
        view.load_data_async()
        self.wait(entered.is_set)
        dialog = self.editor(view)
        dialog.first_name_input.input_field.setText('Draft')
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(dialog.first_name_input.input_field.text(), 'Draft')
        self.assertEqual(dialog.user['api_account'].version, 1)

    def test_lost_filtered_refresh_is_not_shown_as_successful_empty_page(self):
        view = self.view()
        dialog = self.editor(view)
        self.f.read_hook = lambda _: (_ for _ in ()).throw(APIError('unavailable'))
        dialog.first_name_input.input_field.setText('New')
        dialog.save_changes()
        self.wait(lambda: view._load_status == 'error' and not self.controller.busy)
        self.assertIsNone(view._api_page)
        self.assertIn('automáticamente', view.load_notice.text())
        self.assertIn('No se pudo consultar', view.api_page_label.text())
        self.assertFalse(view.api_next_button.isEnabled())
        self.f.read_hook = None
        view._auto_refresh_timer.timeout.emit()
        self.settle(view)
        self.assertEqual(view.all_users[0]['nombre'], 'New')
        self.assertEqual(len(self.f.calls('PATCH')), 1)

    def test_signal_can_destroy_page_during_write_admission_without_core_fallback(self):
        view = self.view()
        root, form = self.registration(view)

        def destroy():
            if not sip.isdeleted(view):
                view.deleteLater()
                QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.controller.changed.connect(destroy)
        form.register_action()
        self.wait(lambda: not self.controller.busy)
        self.assertTrue(sip.isdeleted(view))

    def test_uncertain_password_reset_never_claims_password_success_after_get(self):
        view = self.view()
        dialog = self.editor(view)
        saved = []
        dialog.data_updated.connect(lambda: saved.append(True))
        dialog.password_input.input_field.setText('synthetic-password')
        self.f.write_hook = lambda _: (_ for _ in ()).throw(APIError('unavailable'))
        with patch('views.api_users.exec_message_box', return_value=QMessageBox.Yes):
            dialog.api_reset_button.click()
        self.settle(view)
        self.assertEqual(saved, [])
        self.assertIn('confirmar', view.load_notice.text())
        self.assertEqual(len(self.f.calls('PUT')), 1)

    def test_invalid_password_is_rejected_before_confirmation_or_put(self):
        view = self.view()
        dialog = self.editor(view)
        dialog.password_input.input_field.setText('short')
        with patch('views.api_users.exec_message_box') as question:
            dialog.api_reset_button.click()
            question.assert_not_called()
        self.assertFalse(self.f.calls('PUT'))
        self.assertIn('contraseña válida', dialog._api_status.text())

    def test_confirmed_signal_receiver_can_destroy_page_during_delivery(self):
        view = self.view()
        dialog = self.editor(view)

        def destroy():
            view.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        dialog.data_updated.connect(destroy)
        dialog.first_name_input.input_field.setText('New')
        dialog.save_changes()
        self.wait(lambda: not self.controller.busy)
        self.assertTrue(sip.isdeleted(view))
        self.assertEqual(len(self.f.calls('PATCH')), 1)

    def test_write_refresh_retains_current_cursor_and_previous_navigation(self):
        self.f.listing = page([deepcopy(self.f.item)], True, 'next-token')
        view = self.view()
        self.f.listing = page([deepcopy(self.f.item)])
        view.api_next_button.click()
        self.settle(view)
        dialog = self.editor(view)
        dialog.first_name_input.input_field.setText('New')
        dialog.save_changes()
        self.settle(view)
        self.assertEqual(self.f.calls('GET')[-1].kwargs['query']['cursor'], 'next-token')
        self.assertTrue(view.api_previous_button.isEnabled())
        self.assertEqual(len(self.f.calls('PATCH')), 1)

    def test_all_palettes_preserve_existing_cards_filters_and_api_controls(self):
        from views.theme import PALETTES, apply_application_theme
        view = self.view()
        for key in PALETTES:
            with patch('views.theme.ui_preferences', return_value=dict(
                    palette=key, font_percent=120, contrast=False)):
                apply_application_theme(self.app)
                self.app.processEvents()
                self.assertEqual(view.all_users[0]['user_uuid'], KEY_UUID)
                self.assertEqual(view.role_filter_combo.currentText(), 'Todos')
                self.assertTrue(view.add_user_button.isEnabled())
                self.assertEqual(view.api_next_button.property('variant'), 'outline')
        with patch('views.theme.ui_preferences', return_value=dict(
                palette='hydrobox', font_percent=100, contrast=False)):
            apply_application_theme(self.app)

    def test_deactivation_progress_fits_reused_small_confirmation(self):
        view = self.view()
        view.open_delete_dialog(view.all_users[0])
        view.delete_dialog.accept_deletion()
        dialog = view.delete_dialog.confirmation_dialog
        entered, release = self.block('write')
        dialog.delete_user()
        self.wait(entered.is_set)
        self.app.processEvents()
        self.assertGreaterEqual(dialog.height(), 220)
        self.assertLessEqual(dialog._api_status.geometry().bottom(), dialog.height())
        release.set()
        self.settle(view)


if __name__ == '__main__':
    unittest.main()
