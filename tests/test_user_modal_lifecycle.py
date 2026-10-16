"""User dialogs belong to one identity and page lifetime, not just a user ID."""
import unittest
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, QTimer, Qt
from PyQt5.QtTest import QSignalSpy, QTest
from PyQt5.QtWidgets import QDialog, QPushButton

from tests import test_user_read_responsiveness as fixture
from views import registration_view as registration
from views import user_management_view as users
from views.user_interactions import user_interaction_current


class UserModalLifecycleTests(unittest.TestCase):
    # Reuse setup, not its tests (unittest must not duplicate discovery).
    setUpClass = classmethod(fixture.UserReadResponsivenessTests.setUpClass.__func__)
    tearDown = fixture.UserReadResponsivenessTests.tearDown
    wait = fixture.UserReadResponsivenessTests.wait
    view = fixture.UserReadResponsivenessTests.view

    def setUp(self):
        fixture.UserReadResponsivenessTests.setUp(self)
        reads = patch.object(users.USER_REPOSITORY, "list_users", return_value=fixture.ROWS)
        reads.start()
        self.addCleanup(reads.stop)  # Includes real post-mutation refresh signals.

    def edit(self, view):
        view.open_edit_dialog(view.all_users[0])
        return view.edit_dialog

    def deletion(self, view):
        view.open_delete_dialog(view.all_users[0])
        root = view.delete_dialog
        root.accept_deletion()
        return root, root.confirmation_dialog

    def registration(self, view):
        dialog = view._open_user_dialog(
            lambda context: users.RegistrationDialog(view, interaction=context))
        dialog.show()
        form = dialog.registration_view
        for name, value in (
            ("first_name", "Ana"), ("paternal_last_name", "Pérez"),
            ("maternal_last_name", "López"), ("email", "ana@example.invalid"),
            ("phone", "1234567890"), ("password", "synthetic-private"),
        ):
            getattr(form, name + "_input").input_field.setText(value)
        form.role_combo.setCurrentText("Trabajador")
        return dialog, form

    def button(self, dialog, text):
        return next(button for button in dialog.findChildren(QPushButton)
                    if text in button.text())

    def test_edit_after_identity_change_does_not_hash_write_or_emit(self):
        view = self.view()
        dialog = self.edit(view)
        self.parent.current_id = 9
        with patch.object(users, "hash_password") as hashing, \
             patch.object(users.USER_REPOSITORY, "update_user") as write, \
             patch.object(users, "show_message") as message:
            dialog.save_changes()
        hashing.assert_not_called()
        write.assert_not_called()
        message.assert_not_called()
        self.assertFalse(dialog.isVisible())
        self.assertIsNone(view._user_interaction)
        self.assertEqual(view.all_users, [])
        self.assertEqual(view._load_status, "idle")

    def test_nested_edit_confirmation_rechecks_identity_after_real_accept(self):
        view = self.view()
        dialog = self.edit(view)
        def accept_in_other_session():
            self.parent.current_id = 9
            confirmation = dialog.findChildren(QDialog)[0]
            self.button(confirmation, "Aceptar").click()
        QTimer.singleShot(0, accept_in_other_session)
        with patch.object(users.USER_REPOSITORY, "update_user") as write:
            dialog.show_save_confirmation()
        write.assert_not_called()
        self.assertFalse(dialog.isVisible())

    def test_hide_rejects_nested_confirmation_without_waiting_for_accept(self):
        view = self.view()
        dialog = self.edit(view)
        QTimer.singleShot(0, view.hide)
        with patch.object(users.USER_REPOSITORY, "update_user") as write:
            dialog.show_save_confirmation()
        write.assert_not_called()
        self.assertFalse(dialog.isVisible())
        self.assertIsNone(view._user_interaction)

    def test_hide_show_same_identity_does_not_revive_old_dialog(self):
        view = self.view()
        dialog = self.edit(view)
        old = dialog._user_interaction
        view.hide()
        with patch.object(users.USER_REPOSITORY, "list_users", return_value=fixture.ROWS):
            view.show()
            self.wait(lambda: not view._reader.running)
        new_dialog = self.edit(view)
        current = new_dialog._user_interaction
        with patch.object(users.USER_REPOSITORY, "update_user") as write:
            dialog.save_changes()  # May already be a deleted Qt wrapper.
            old.cancel()
        write.assert_not_called()
        self.assertIs(view._user_interaction, current)
        self.assertTrue(user_interaction_current(new_dialog))

    def test_delete_chain_is_parented_and_single_confirmation(self):
        view = self.view()
        root, confirmation = self.deletion(view)
        root.accept_deletion()
        self.assertIs(root.confirmation_dialog, confirmation)
        self.assertIs(root.parent(), view)
        self.assertIs(confirmation.parent(), root)
        self.parent.current_id = 9
        with patch.object(users.USER_REPOSITORY, "deactivate_user") as write:
            QTest.mouseClick(self.button(confirmation, "Sí, desactivar"), Qt.LeftButton)
        write.assert_not_called()
        self.assertFalse(root.isVisible())
        self.assertFalse(confirmation.isVisible())

    def test_deactivation_click_discards_checked_and_keeps_copied_target(self):
        view = self.view()
        user = view.all_users[0]
        root, confirmation = self.deletion(view)
        emitted = QSignalSpy(root.user_deleted)
        user["id"] = 99
        with patch.object(users.USER_REPOSITORY, "deactivate_user", return_value=True) as write, \
             patch.object(users, "show_message"):
            QTest.mouseClick(self.button(confirmation, "Sí, desactivar"), Qt.LeftButton)
        write.assert_called_once_with(8)
        self.assertEqual(len(emitted), 1)
        self.assertFalse(root.isVisible())

    def test_reentrant_write_does_not_dispatch_twice(self):
        view = self.view()
        _, dialog = self.deletion(view)
        with patch.object(users.USER_REPOSITORY, "deactivate_user",
                          side_effect=lambda _id: dialog.delete_user()) as write, \
             patch.object(users, "show_message"), patch.object(view, "refresh_data"):
            dialog.delete_user()
        write.assert_called_once_with(8)

    def test_cancelled_child_cannot_write_or_invalidate_new_confirmation(self):
        view = self.view()
        root, old = self.deletion(view)
        old.close()
        root.accept_deletion()
        current = root.confirmation_dialog
        with patch.object(users.USER_REPOSITORY, "deactivate_user") as write:
            old.delete_user()
        write.assert_not_called()
        self.assertIsNot(old, current)
        self.assertTrue(user_interaction_current(current))

    def test_valid_edit_keeps_target_fields_and_empty_password(self):
        view = self.view()
        dialog = self.edit(view)
        emitted = QSignalSpy(dialog.data_updated)
        dialog.first_name_input.input_field.setText("Ana")
        dialog.email_input.input_field.setText("ana@example.invalid")
        with patch.object(users.USER_REPOSITORY, "update_user", return_value=True) as write, \
             patch.object(users, "hash_password") as hashing:
            dialog.save_changes()
        hashing.assert_not_called()
        self.assertEqual(write.call_args.args, (8,))
        self.assertEqual(write.call_args.kwargs["first_name"], "Ana")
        self.assertEqual(write.call_args.kwargs["email"], "ana@example.invalid")
        self.assertIsNone(write.call_args.kwargs["password_hash"])
        self.assertEqual(len(emitted), 1)

    def test_valid_guarded_registration_keeps_role_and_closes_after_write(self):
        view = self.view()
        dialog, form = self.registration(view)
        with patch.object(registration, "hash_password", return_value="synthetic-hash"), \
             patch.object(registration.USER_REPOSITORY, "create_user", return_value=8) as write, \
             patch.object(registration, "show_message"):
            self.button(dialog, "Aceptar").click()
        write.assert_called_once()
        self.assertEqual(write.call_args.kwargs["role_key"], "operator")
        self.assertEqual(write.call_args.kwargs["status_key"], "active")
        self.assertEqual(write.call_args.kwargs["password_hash"], "synthetic-hash")
        self.assertFalse(dialog.isVisible())
        self.assertIsNone(view._user_interaction)

    def test_success_message_cannot_emit_reload_after_session_changes_in_modal(self):
        view = self.view()
        root, dialog = self.deletion(view)
        emitted = QSignalSpy(root.user_deleted)
        def change_session(*_):
            self.parent.current_id = 9
        with patch.object(users.USER_REPOSITORY, "deactivate_user", return_value=True) as write, \
             patch.object(users, "show_message", side_effect=change_session):
            dialog.delete_user()
        write.assert_called_once_with(8)
        self.assertEqual(len(emitted), 0)

    def test_accepted_write_is_not_rolled_back_or_reported_to_new_session(self):
        view = self.view()
        _, dialog = self.deletion(view)
        def accepted(_id):
            self.parent.current_id = 9
            return True
        with patch.object(users.USER_REPOSITORY, "deactivate_user", side_effect=accepted) as write, \
             patch.object(users, "show_message") as message, \
             patch.object(view, "refresh_data") as refresh:
            dialog.delete_user()
        write.assert_called_once_with(8)
        message.assert_not_called()
        refresh.assert_not_called()
        self.assertIsNone(view._user_interaction)

    def test_edit_rechecks_session_after_hash_before_repository(self):
        view = self.view()
        dialog = self.edit(view)
        dialog.password_input.input_field.setText("synthetic-private")
        def hash_and_change_session(_password):
            self.parent.current_id = 9
            return "synthetic-hash"
        with patch.object(users, "hash_password", side_effect=hash_and_change_session), \
             patch.object(users.USER_REPOSITORY, "update_user") as write:
            dialog.save_changes()
        write.assert_not_called()

    def test_registration_rechecks_session_after_hash_and_never_writes(self):
        view = self.view()
        dialog, form = self.registration(view)
        def hash_and_change_session(_password):
            self.parent.current_id = 9
            return "synthetic-hash"
        with patch.object(registration, "hash_password", side_effect=hash_and_change_session), \
             patch.object(registration.USER_REPOSITORY, "create_user") as write, \
             patch.object(registration, "show_message") as message:
            self.button(dialog, "Aceptar").click()
        write.assert_not_called()
        message.assert_not_called()
        self.assertFalse(dialog.isVisible())

    def test_real_registration_exec_is_closed_by_page_hide(self):
        view = self.view()
        observed = []
        def hide_while_registering():
            observed.append(view._user_interaction.root)
            view.hide()
        QTimer.singleShot(0, hide_while_registering)
        with patch.object(registration.USER_REPOSITORY, "create_user") as write, \
             patch.object(view, "refresh_data") as refresh:
            view.open_registration_dialog()
        self.assertEqual(len(observed), 1)
        write.assert_not_called()
        refresh.assert_not_called()
        self.assertIsNone(view._user_interaction)

    def test_one_root_at_a_time_and_closed_intention_cannot_write(self):
        view = self.view()
        dialog = self.edit(view)
        context = dialog._user_interaction
        view.open_delete_dialog(view.all_users[0])
        self.assertIs(view._user_interaction, context)
        dialog.close()
        with patch.object(users.USER_REPOSITORY, "update_user") as write:
            dialog.save_changes()
        write.assert_not_called()
        self.assertIsNone(view._user_interaction)

    def test_unavailable_identity_or_stale_list_cannot_open_form(self):
        view = self.view()
        user = view.all_users[0]
        for owner in (None, 9):
            self.parent.current_id = owner
            with patch.object(users, "EditDialog") as factory:
                view.open_edit_dialog(user)
            factory.assert_not_called()
            self.assertIsNone(view._user_interaction)
        self.parent.get_authenticated_user_id = Mock(side_effect=RuntimeError(fixture.DIAGNOSTIC))
        with patch.object(users, "EditDialog") as factory:
            view.open_edit_dialog(user)
        factory.assert_not_called()
        self.assertNotIn("SELECT", view.load_notice.text())

    def test_constructor_failure_cleans_partial_dialog_and_allows_retry(self):
        view = self.view()
        partial = []
        def broken(*args, **kwargs):
            partial.append(QDialog(view))
            raise RuntimeError(fixture.DIAGNOSTIC)
        with patch.object(users, "EditDialog", side_effect=broken):
            view.open_edit_dialog(view.all_users[0])
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.assertTrue(sip.isdeleted(partial[0]))
        self.assertIsNone(view._user_interaction)
        self.assertNotIn("SELECT", view.load_notice.text())
        self.assertIsNotNone(self.edit(view))

    def test_destroyed_page_does_not_leave_valid_write_capability(self):
        view = self.view()
        dialog = self.edit(view)
        context = dialog._user_interaction
        self.views.remove(view)
        view.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.assertTrue(sip.isdeleted(view))
        self.assertFalse(context.current())
        with patch.object(users.USER_REPOSITORY, "update_user") as write:
            dialog.save_changes()
        write.assert_not_called()


if __name__ == "__main__":
    unittest.main()
