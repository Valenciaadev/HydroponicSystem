"""HD-022: database diagnostics must not cross the user-management boundary."""
import io
import unittest
from contextlib import redirect_stdout
from types import SimpleNamespace
from unittest.mock import Mock, patch

from views.user_management_view import UserManagementView, DeletionConfirmationDialog, EditDialog, _public_user_error

DIAGNOSTIC = "SELECT private_field FROM users; private@example.invalid; credential=synthetic"


class UserErrorBoundaryTests(unittest.TestCase):
    def check_failure(self, operation, owner, repository_method, error=None):
        output = io.StringIO()
        with patch(f"views.user_management_view.USER_REPOSITORY.{repository_method}", side_effect=error or RuntimeError(DIAGNOSTIC)), \
             patch("views.user_management_view.show_message") as message, \
             patch("views.user_management_view.exec_message_box") as box, \
             patch("views.user_management_view.log_event") as log, redirect_stdout(output):
            operation(owner)
        calls = repr(message.call_args_list) + repr(box.call_args_list) + repr(log.call_args_list) + output.getvalue()
        for private in ("SELECT", "private@example.invalid", "synthetic"):
            self.assertNotIn(private, calls)
        self.assertTrue(message.called or box.called)

    def test_failed_list_hides_diagnostic_and_clears_stale_rows(self):
        owner = SimpleNamespace(all_users=[{"id": 1}], clear_user_list=Mock())
        self.check_failure(UserManagementView.load_data, owner, "list_users")
        self.assertEqual(owner.all_users, [])
        owner.clear_user_list.assert_called_once()

    def test_failed_deactivation_hides_diagnostic_and_does_not_close(self):
        owner = SimpleNamespace(user={"id": 7}, user_deleted=Mock(), close=Mock())
        for error in (RuntimeError(DIAGNOSTIC), ValueError(DIAGNOSTIC)):
            self.check_failure(DeletionConfirmationDialog.delete_user, owner, "deactivate_user", error)
        owner.user_deleted.emit.assert_not_called()
        owner.close.assert_not_called()

    def test_fixed_validation_and_duplicate_messages_are_preserved(self):
        known = "No se puede desactivar el último administrador activo."
        self.assertEqual(_public_user_error(ValueError(known), "Genérico"), known)
        self.assertEqual(_public_user_error(ValueError(DIAGNOSTIC), "Genérico"), "Genérico")
        duplicate = RuntimeError(DIAGNOSTIC)
        duplicate.errno = 1062
        self.assertIn("ya está registrado", _public_user_error(duplicate, "Genérico"))

    def test_failed_edit_hides_diagnostic_and_does_not_report_success(self):
        field = lambda value: SimpleNamespace(input_field=Mock(text=Mock(return_value=value)))
        owner = SimpleNamespace(user={"id": 7}, first_name_input=field("Ana"),
            paternal_last_name_input=field("Pérez"), maternal_last_name_input=field("López"),
            email_input=field("ana@example.invalid"), password_input=field(""),
            data_updated=Mock(), close=Mock())
        for error in (RuntimeError(DIAGNOSTIC), ValueError(DIAGNOSTIC)):
            self.check_failure(EditDialog.save_changes, owner, "update_user", error)
        owner.data_updated.emit.assert_not_called()
        owner.close.assert_not_called()
