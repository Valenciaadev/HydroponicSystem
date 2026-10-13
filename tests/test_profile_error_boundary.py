"""Own-account failures are bounded, unconfirmed and never retried silently."""
import io
import os
import unittest
from contextlib import redirect_stdout
from time import monotonic
from unittest.mock import Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication
from services.profile_service import ProfileService
from tests import test_preferences as fixtures
from views import identity_errors
from views.settings_dialog import SettingsDialog


PRIVATE = "SELECT private_field; private@example.invalid; password=synthetic-private"


class ProfileErrorBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def wait(self, condition):
        end = monotonic() + 3
        while not condition() and monotonic() < end:
            QTest.qWait(5)
        self.assertTrue(condition())

    def dialog(self, role, repository):
        session = {**fixtures.SESSION, "role_key": role}
        dialog = SettingsDialog(None, session, account=fixtures.ACCOUNT,
                                profile_service=ProfileService(session, repository))
        self.addCleanup(dialog.deleteLater)
        return dialog

    def test_real_queued_repository_failures_never_expose_private_diagnostics(self):
        for role in ("administrator", "operator"):
            for kind in (ValueError, RuntimeError):
                with self.subTest(role=role, kind=kind):
                    repository = Mock()
                    repository.update_own_profile.side_effect = kind(PRIVATE)
                    dialog = self.dialog(role, repository)
                    saved = []
                    dialog.profile_saved.connect(saved.append)
                    output = io.StringIO()
                    with self.assertLogs(identity_errors.LOGGER, level="ERROR") as logs, redirect_stdout(output):
                        dialog.save_profile()
                        self.wait(lambda: not dialog._writer.running)
                        self.assertNotIn("SELECT", dialog.account_status.text())
                    visible = dialog.account_status.text() + repr(logs.output) + output.getvalue()
                    for secret in ("SELECT", "private@example.invalid", "synthetic-private"):
                        self.assertNotIn(secret, visible)
                    self.assertIn("confirmar", dialog.account_status.text())
                    self.assertEqual(saved, [])
                    self.assertEqual(repository.update_own_profile.call_count, 1)
                    self.assertTrue(dialog.profile_button.isEnabled())
                    self.assertEqual(dialog.profile_button.text(), "Guardar mis datos")
                    self.assertEqual(len(logs.records), 1)
                    record = logs.records[0]
                    self.assertEqual(set(record.msg), {
                        "event", "component", "operation", "exception_type", "outcome"})
                    self.assertEqual((record.msg["operation"], record.msg["outcome"]),
                                     ("update_profile", "unconfirmed"))
                    self.assertFalse(record.exc_info)

    def test_duplicate_email_remains_legible_without_sql_or_automatic_retry(self):
        for role in ("administrator", "operator"):
            with self.subTest(role=role):
                repository = Mock()
                error = RuntimeError(PRIVATE)
                error.errno = 1062
                repository.update_own_profile.side_effect = error
                dialog = self.dialog(role, repository)
                with self.assertLogs(identity_errors.LOGGER, level="ERROR"):
                    dialog.save_profile()
                    self.wait(lambda: not dialog._writer.running)
                self.assertEqual(dialog.account_status.text(),
                                 "Ese correo electrónico ya pertenece a otra cuenta.")
                self.assertEqual(repository.update_own_profile.call_count, 1)

    def test_fixed_profile_validation_messages_are_not_arbitrary_value_errors(self):
        for message in (
            "El nombre es obligatorio y debe tener hasta 80 caracteres.",
            "Ingresa un correo electrónico válido.",
            "El teléfono debe tener hasta 20 caracteres y usar números, espacios o + ( ) . -.",
            "Inicia sesión para editar tu cuenta.",
            "Tu cuenta no está disponible para editar.",
            "Ese correo electrónico ya pertenece a otra cuenta.",
        ):
            with self.subTest(message=message):
                self.assertEqual(identity_errors.profile_failure_message(ValueError(message)), message)
                self.assertIn("confirmar", identity_errors.profile_failure_message(RuntimeError(message)))
        self.assertIn("confirmar", identity_errors.profile_failure_message(ValueError(PRIVATE)))

    def test_local_invalid_input_never_starts_repository_or_writer(self):
        repository = Mock()
        dialog = self.dialog("operator", repository)
        dialog.email.setText("incorrecto")
        dialog.save_profile()
        self.assertEqual(dialog.account_status.text(), "Ingresa un correo electrónico válido.")
        self.assertFalse(dialog._writer.running)
        repository.update_own_profile.assert_not_called()

    def test_explicit_retry_uses_original_session_and_only_emits_confirmed_success(self):
        for role in ("administrator", "operator"):
            with self.subTest(role=role):
                repository = Mock()
                repository.update_own_profile.side_effect = [ValueError(PRIVATE), fixtures.ACCOUNT]
                dialog = self.dialog(role, repository)
                saved = []
                dialog.profile_saved.connect(saved.append)
                with self.assertLogs(identity_errors.LOGGER, level="ERROR"):
                    dialog.save_profile()
                    self.wait(lambda: not dialog._writer.running)
                self.assertEqual(saved, [])
                self.assertEqual(repository.update_own_profile.call_count, 1)
                dialog.save_profile()
                self.wait(lambda: not dialog._writer.running)
                self.assertEqual(repository.update_own_profile.call_count, 2)
                self.assertTrue(all(call.args == (7,) for call in repository.update_own_profile.call_args_list))
                self.assertEqual(len(saved), 1)
                self.assertEqual(saved[0]["id"], 7)
                self.assertEqual(dialog.account_status.text(), "Tus datos se guardaron correctamente.")


if __name__ == "__main__":
    unittest.main()
