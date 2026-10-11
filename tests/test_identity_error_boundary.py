"""ERR-03: safe identity diagnostics without changing authorization policy."""
import io
import unittest
from contextlib import redirect_stdout
from unittest.mock import Mock, patch

from PyQt5.QtWidgets import QApplication, QMessageBox

from views import admin_login_view as admin
from views import worker_login_view as worker
from views import registration_view as registration
from views import identity_errors


DIAGNOSTIC = "SELECT private_field; private@example.invalid; password=synthetic-private"


class IdentityErrorBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.parent = Mock()
        self.admin = admin.AdminLoginView(self.parent)
        self.worker = worker.WorkerLoginView(self.parent)
        self.registration = registration.RegistrationView(Mock())
        for view in (self.admin, self.worker):
            view.email_input.setText("private@example.invalid")
            view.password_input.setText("synthetic-private")
        for name, value in (
            ("first_name", "Ana"), ("paternal_last_name", "Pérez"),
            ("maternal_last_name", "López"), ("email", "ana@example.invalid"),
            ("phone", "1234567890"), ("password", "synthetic-private"),
        ):
            getattr(self.registration, name + "_input").input_field.setText(value)
        self.registration.role_combo.setCurrentText("Trabajador")
        self.admin.recovery_email_input = self.admin.create_gradient_input()
        self.admin.recovery_email_input.input_field.setText("private@example.invalid")
        self.admin.email_dialog = Mock()
        self.admin.show_new_password_dialog = Mock()
        self.admin.new_password_input = self.admin.create_gradient_input()
        self.admin.confirm_password_input = self.admin.create_gradient_input()
        for field in (self.admin.new_password_input, self.admin.confirm_password_input):
            field.input_field.setText("synthetic-private")
        self.admin.password_dialog = Mock()
        self.admin.user_id = 7

    def tearDown(self):
        for view in (self.admin, self.worker, self.registration):
            view.close()
            view.deleteLater()
        self.app.processEvents()

    def check_failure(self, action, message, operation):
        output = io.StringIO()
        with self.assertLogs(identity_errors.LOGGER, level="ERROR") as logs, redirect_stdout(output):
            action()
        public = repr(message.call_args_list) + repr(logs.output) + output.getvalue()
        for private in ("SELECT", "private@example.invalid", "synthetic-private"):
            self.assertNotIn(private, public)
        self.assertEqual(len(logs.records), 1)
        self.assertEqual(set(logs.records[0].msg), {
            "event", "component", "operation", "exception_type", "outcome",
        })
        self.assertEqual(logs.records[0].msg["operation"], operation)
        self.assertFalse(logs.records[0].exc_info)
        message.assert_called_once()

    def test_recovery_lookup_failure_does_not_advance_or_expose_diagnostics(self):
        for error in (RuntimeError(DIAGNOSTIC), ValueError(DIAGNOSTIC)):
            with self.subTest(error=type(error).__name__), \
                 patch.object(admin.USER_REPOSITORY, "get_by_email", side_effect=error) as lookup, \
                 patch.object(admin, "exec_message_box") as message:
                self.check_failure(self.admin.verify_email, message, "recovery_lookup")
                lookup.assert_called_once_with("private@example.invalid", active_only=True, role_key="administrator")
        self.admin.email_dialog.close.assert_not_called()
        self.admin.show_new_password_dialog.assert_not_called()

    def test_recovery_absence_and_success_keep_existing_active_admin_filter(self):
        with patch.object(admin.USER_REPOSITORY, "get_by_email", return_value=None) as lookup, \
             patch.object(admin, "exec_message_box") as message:
            self.admin.verify_email()
            self.assertIn("administrador activo", message.call_args.args[2])
            self.admin.show_new_password_dialog.assert_not_called()
            lookup.return_value = {"id": 9}
            self.admin.verify_email()
        self.assertEqual(self.admin.user_id, 9)
        self.admin.email_dialog.close.assert_called_once()
        self.admin.show_new_password_dialog.assert_called_once()

    def test_password_repository_failures_are_unconfirmed_not_success(self):
        for error in (RuntimeError(DIAGNOSTIC), ValueError(DIAGNOSTIC)):
            with self.subTest(error=type(error).__name__), \
                 patch.object(admin, "hash_password", return_value="synthetic-hash"), \
                 patch.object(admin.USER_REPOSITORY, "update_password", side_effect=error) as update, \
                 patch.object(admin, "exec_message_box") as message:
                self.check_failure(self.admin.update_password, message, "password_update")
                update.assert_called_once_with(7, "synthetic-hash")
                self.assertIn("confirmar", message.call_args.args[2])
        self.admin.password_dialog.close.assert_not_called()

    def test_password_hash_failure_never_calls_repository(self):
        with patch.object(admin, "hash_password", side_effect=ValueError(DIAGNOSTIC)), \
             patch.object(admin.USER_REPOSITORY, "update_password") as update, \
             patch.object(admin, "exec_message_box") as message:
            self.check_failure(self.admin.update_password, message, "password_update")
        update.assert_not_called()
        self.admin.password_dialog.close.assert_not_called()

    def test_known_password_validation_keeps_fixed_warning(self):
        text = "El usuario no existe o no cambió."
        with patch.object(admin, "hash_password", return_value="synthetic-hash"), \
             patch.object(admin.USER_REPOSITORY, "update_password", side_effect=ValueError(text)), \
             patch.object(admin, "exec_message_box") as message:
            self.check_failure(self.admin.update_password, message, "password_update")
        self.assertEqual(message.call_args.args[2], text)
        self.assertEqual(message.call_args.kwargs["icon"], QMessageBox.Warning)

    def test_password_success_keeps_hash_and_only_closes_after_update(self):
        with patch.object(admin, "hash_password", return_value="synthetic-hash") as hash_password, \
             patch.object(admin.USER_REPOSITORY, "update_password", return_value=True) as update, \
             patch.object(admin, "exec_message_box") as message:
            self.admin.update_password()
        hash_password.assert_called_once_with("synthetic-private")
        update.assert_called_once_with(7, "synthetic-hash")
        self.assertEqual(message.call_args.args[1], "Éxito")
        self.admin.password_dialog.close.assert_called_once()

    def test_local_password_validation_never_hashes_or_writes(self):
        with patch.object(admin, "hash_password") as hash_password, \
             patch.object(admin.USER_REPOSITORY, "update_password") as update, \
             patch.object(admin, "exec_message_box") as message:
            for password, confirmed in (("", ""), ("short", "short"), ("long-password", "different")):
                self.admin.new_password_input.input_field.setText(password)
                self.admin.confirm_password_input.input_field.setText(confirmed)
                self.admin.update_password()
        self.assertEqual(message.call_count, 3)
        hash_password.assert_not_called()
        update.assert_not_called()

    def test_registration_failure_never_closes_or_auto_retries(self):
        for error in (RuntimeError(DIAGNOSTIC), ValueError(DIAGNOSTIC)):
            with self.subTest(error=type(error).__name__), \
                 patch.object(registration, "hash_password", return_value="synthetic-hash"), \
                 patch.object(registration.USER_REPOSITORY, "create_user", side_effect=error) as create, \
                 patch.object(registration, "show_message") as message:
                self.check_failure(self.registration.register_action, message, "registration")
                create.assert_called_once()
                self.assertIn("confirmar", message.call_args.args[1])
        self.registration.on_cancel.assert_not_called()

    def test_registration_hash_failure_never_writes(self):
        with patch.object(registration, "hash_password", side_effect=ValueError(DIAGNOSTIC)), \
             patch.object(registration.USER_REPOSITORY, "create_user") as create, \
             patch.object(registration, "show_message") as message:
            self.check_failure(self.registration.register_action, message, "registration")
        create.assert_not_called()
        self.registration.on_cancel.assert_not_called()

    def test_registration_duplicate_preserves_fixed_public_conflict(self):
        error = RuntimeError(DIAGNOSTIC)
        error.errno = 1062
        with patch.object(registration, "hash_password", return_value="synthetic-hash"), \
             patch.object(registration.USER_REPOSITORY, "create_user", side_effect=error), \
             patch.object(registration, "show_message") as message:
            self.check_failure(self.registration.register_action, message, "registration")
        self.assertIn("correo electrónico ya está registrado", message.call_args.args[1])

    def test_allowlists_reject_arbitrary_value_errors_and_dynamic_role_messages(self):
        for known in identity_errors.PASSWORD_VALIDATION_ERRORS:
            self.assertEqual(identity_errors.password_failure_message(ValueError(known)), known)
        for known in identity_errors.REGISTRATION_VALIDATION_ERRORS:
            self.assertEqual(identity_errors.registration_failure_message(ValueError(known)), known)
        for error in (ValueError(DIAGNOSTIC), ValueError("Rol inválido o inactivo: " + DIAGNOSTIC), RuntimeError("El nombre es obligatorio.")):
            self.assertIn("confirmar", identity_errors.registration_failure_message(error))
            self.assertIn("confirmar", identity_errors.password_failure_message(error))

    def test_registration_success_preserves_selectable_and_bootstrap_roles(self):
        with patch.object(registration, "hash_password", return_value="synthetic-hash"), \
             patch.object(registration.USER_REPOSITORY, "create_user", return_value={"id": 9}) as create, \
             patch.object(registration, "show_message") as message:
            self.registration.register_action()
            self.assertEqual(create.call_args.kwargs["role_key"], "operator")
            self.registration.fixed_role_key = "administrator"
            self.registration.register_action()
        self.assertEqual(create.call_args.kwargs, {
            "first_name": "Ana", "paternal_last_name": "Pérez", "maternal_last_name": "López",
            "email": "ana@example.invalid", "phone": "1234567890", "password_hash": "synthetic-hash",
            "role_key": "administrator", "status_key": "active",
        })
        self.assertEqual(self.registration.on_cancel.call_count, 2)
        self.assertTrue(all(call.args[2] == "success" for call in message.call_args_list))

    def test_registration_invalid_fields_do_not_reach_hash_or_repository(self):
        self.registration.email_input.input_field.setText("not-an-email")
        with patch.object(registration, "hash_password") as hash_password, \
             patch.object(registration.USER_REPOSITORY, "create_user") as create, \
             patch.object(registration, "show_message") as message:
            self.registration.register_action()
        hash_password.assert_not_called()
        create.assert_not_called()
        self.assertEqual(message.call_args.args[1], "Correo electrónico inválido.")

    def test_session_setup_failure_for_both_roles_has_no_navigation_or_success(self):
        for module, view, role, operation in (
            (admin, self.admin, "administrador", "administrator_session"),
            (worker, self.worker, "trabajador", "operator_session"),
        ):
            with self.subTest(role=role), \
                 patch.object(module, "login_user", return_value={"role": role, "name": "Ana"}), \
                 patch.object(module, "show_message") as message:
                self.parent.set_authenticated_user.side_effect = ValueError(DIAGNOSTIC)
                self.check_failure(view.login_action, message, operation)
        self.assertEqual(self.parent.set_authenticated_user.call_count, 2)
        self.parent.show_admin_panel.assert_not_called()
        self.parent.show_worker_panel.assert_not_called()

    def test_unexpected_login_exception_for_both_roles_is_bounded(self):
        for module, view, operation in (
            (admin, self.admin, "administrator_login"), (worker, self.worker, "operator_login"),
        ):
            with self.subTest(operation=operation), \
                 patch.object(module, "login_user", side_effect=RuntimeError(DIAGNOSTIC)), \
                 patch.object(module, "show_message") as message:
                self.check_failure(view.login_action, message, operation)
        self.parent.set_authenticated_user.assert_not_called()

    def test_success_role_mismatch_and_failed_login_keep_navigation_gates(self):
        for module, view, role, panel in (
            (admin, self.admin, "administrador", self.parent.show_admin_panel),
            (worker, self.worker, "trabajador", self.parent.show_worker_panel),
        ):
            with patch.object(module, "login_user", return_value={"role": "wrong-role"}) as login, \
                 patch.object(module, "show_message") as message:
                view.login_action()
                self.assertEqual(message.call_args.args[0], "Acceso denegado")
                login.return_value = None
                view.login_action()
                self.assertEqual(message.call_args.args[0], "Inicio de sesión fallido")
                panel.assert_not_called()
                login.return_value = {"role": role, "name": "Ana"}
                view.login_action()
                panel.assert_called_once()
                self.assertEqual(message.call_args.args[2], "success")


if __name__ == "__main__":
    unittest.main()
