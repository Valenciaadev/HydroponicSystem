"""Accepted edits: immutable form snapshot, hash/SQL off Qt, no retry/rollback claim."""
from dataclasses import FrozenInstanceError
from threading import Event, get_ident
import unittest
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, QThreadPool, QTimer, Qt
from PyQt5.QtTest import QSignalSpy, QTest
from PyQt5.QtWidgets import QDialog, QPushButton

from tests import test_user_write_responsiveness as fixture
from tests import test_user_read_responsiveness as records
from views import user_management_view as users, user_writes as writes


class UserEditResponsivenessTests(unittest.TestCase):
    # Reuse lifecycle utilities, NOT TestCase inheritance/duplicate discovery.
    setUpClass = classmethod(fixture.UserWriteResponsivenessTests.setUpClass.__func__)
    setUp = fixture.UserWriteResponsivenessTests.setUp
    tearDown = fixture.UserWriteResponsivenessTests.tearDown
    wait = fixture.UserWriteResponsivenessTests.wait
    view = fixture.UserWriteResponsivenessTests.view
    settled = fixture.UserWriteResponsivenessTests.settled

    def edit(self, view, password=""):
        view.open_edit_dialog(view.all_users[0])
        dialog = view.edit_dialog
        for name, text in (("first_name", "Ana"), ("paternal_last_name", "Pérez"),
                           ("maternal_last_name", "López"), ("email", "ana@example.invalid"),
                           ("password", password)):
            getattr(dialog, name + "_input").input_field.setText(text)
        return dialog

    def delayed(self, result=None):
        entered, release = Event(), Event()
        self.releases.append(release)
        calls = []
        def operation(*args, **kwargs):
            calls.append((args, kwargs, get_ident()))
            entered.set()
            if not release.wait(5):
                raise AssertionError("Test operation not released")
            if isinstance(result, Exception):
                raise result
            return result
        return operation, entered, release, calls

    def test_real_save_confirmation_captures_snapshot_hash_and_sql_off_qt(self):
        view = self.view()
        dialog = self.edit(view, "synthetic-password")
        spy = QSignalSpy(dialog.data_updated)
        operation, entered, release, calls = self.delayed({"id": 8, "password": "private-hash"})
        hash_threads, deliveries = [], []
        original = view._user_write_completed
        def completed(*args):
            deliveries.append((get_ident(), args[1]))
            return original(*args)
        def accept():
            confirmation = dialog.findChildren(QDialog)[0]
            next(button for button in confirmation.findChildren(QPushButton)
                 if "Aceptar" in button.text()).click()
        self.stack.enter_context(patch.object(view, "_user_write_completed", side_effect=completed))
        with patch.object(users.USER_REPOSITORY, "update_user", side_effect=operation), \
             patch.object(users, "hash_password", side_effect=lambda value: (hash_threads.append((value, get_ident())), "hash")[1]):
            QTimer.singleShot(0, accept)
            QTest.mouseClick(dialog.save_button, Qt.LeftButton)
            self.assertTrue(entered.wait(1))
            dialog.user["id"] = 99
            dialog.email_input.input_field.setText("changed@example.invalid")
            dialog.first_name_input.input_field.setText("Other")
            self.assertEqual(dialog.password_input.input_field.text(), "")
            self.assertFalse(dialog.save_button.isEnabled())
            ticks = []
            QTimer.singleShot(0, lambda: ticks.append(True))
            self.wait(lambda: bool(ticks))
            self.query.assert_not_called()
            release.set()
            self.settled(view)
        self.assertEqual(calls[0][0], (8,))
        self.assertEqual(calls[0][1], dict(first_name="Ana", paternal_last_name="Pérez",
                         maternal_last_name="López", email="ana@example.invalid", password_hash="hash"))
        self.assertNotEqual(calls[0][2], get_ident())
        self.assertEqual(hash_threads, [("synthetic-password", calls[0][2])])
        self.assertEqual(deliveries, [(get_ident(), (True, writes.EDIT_UNCONFIRMED))])
        self.assertEqual(len(spy), 1)
        self.assertEqual(view.load_notice.text(), "Edición confirmada.")
        self.query.assert_called_once_with(active_only=True)

    def test_blank_password_preserves_hash_without_calling_hasher(self):
        view = self.view()
        dialog = self.edit(view)
        with patch.object(users, "hash_password") as hashing, \
             patch.object(users.USER_REPOSITORY, "update_user", return_value={"id": 8}) as write:
            dialog.save_changes()
            self.settled(view)
        hashing.assert_not_called()
        self.assertIsNone(write.call_args.kwargs["password_hash"])
        self.assertEqual(view.load_notice.text(), "Edición confirmada.")

    def test_delayed_hash_keeps_qt_alive_and_accepted_sql_survives_session_change(self):
        view = self.view()
        dialog = self.edit(view, "synthetic-password")
        spy = QSignalSpy(dialog.data_updated)
        hashing, entered, release, calls = self.delayed("hash")
        with patch.object(users, "hash_password", side_effect=hashing), \
             patch.object(users.USER_REPOSITORY, "update_user", return_value={"id": 8}) as write:
            dialog.save_changes()
            self.assertTrue(entered.wait(1))
            ticks = []
            QTimer.singleShot(0, lambda: ticks.append(True))
            self.wait(lambda: bool(ticks))
            write.assert_not_called()
            self.assertNotEqual(calls[0][2], get_ident())
            view.hide()
            self.parent.current_id = 9
            view.show()
            self.assertTrue(view._user_write_pending)
            release.set()
            self.settled(view)
        write.assert_called_once()
        self.assertEqual(write.call_args.args, (8,))
        self.assertEqual(len(spy), 0)
        self.assertTrue(view.load_notice.isHidden())
        self.assertEqual(view._users_owner, 9)

    def test_hash_failure_is_private_and_never_writes(self):
        view = self.view()
        dialog = self.edit(view, "synthetic-password")
        with patch.object(users, "hash_password", side_effect=RuntimeError(records.DIAGNOSTIC)) as hashing, \
             patch.object(users.USER_REPOSITORY, "update_user") as write, \
             patch.object(writes, "log_event") as log:
            dialog.save_changes()
            self.settled(view)
        hashing.assert_called_once_with("synthetic-password")
        write.assert_not_called()
        self.assertIn("No se pudo confirmar", view.load_notice.text())
        self.assertNotIn("synthetic-password", repr(log.call_args_list))
        self.assertNotIn("SELECT", view.load_notice.text() + repr(log.call_args_list))

    def test_unexpected_rows_and_post_commit_read_errors_remain_ambiguous(self):
        for result in (None, False, True, {}, {"id": 9}, {"id": "8"},
                       RuntimeError(records.DIAGNOSTIC), ValueError(records.DIAGNOSTIC)):
            with self.subTest(result=type(result).__name__):
                view = self.view()
                dialog = self.edit(view)
                spy = QSignalSpy(dialog.data_updated)
                operation, entered, release, calls = self.delayed(result)
                with patch.object(users.USER_REPOSITORY, "update_user", side_effect=operation), \
                     patch.object(writes, "log_event") as log:
                    dialog.save_changes()
                    self.assertTrue(entered.wait(1))
                    release.set()
                    self.settled(view)
                self.assertEqual(len(calls), 1)
                self.assertEqual(len(spy), 0)
                self.assertIn("No se pudo confirmar", view.load_notice.text())
                self.assertNotIn("revert", view.load_notice.text())
                for private in ("SELECT", "private@example.invalid", "synthetic-private"):
                    self.assertNotIn(private, view.load_notice.text() + repr(log.call_args_list))
                self.query.assert_called_once_with(active_only=True)

    def test_known_public_validation_error_is_preserved(self):
        view = self.view()
        dialog = self.edit(view)
        with patch.object(users.USER_REPOSITORY, "update_user", side_effect=ValueError("El usuario no existe.")):
            dialog.save_changes()
            self.settled(view)
        self.assertEqual(view.load_notice.text(), "El usuario no existe.")

    def test_pending_edit_blocks_cross_writes_forms_refresh_and_duplicates(self):
        view = self.view()
        dialog = self.edit(view)
        target, interaction = dict(dialog.user), dialog._user_interaction
        operation, entered, release, calls = self.delayed({"id": 8})
        with patch.object(users.USER_REPOSITORY, "update_user", side_effect=operation), \
             patch.object(users.USER_REPOSITORY, "deactivate_user") as deactivate:
            dialog.save_changes()
            self.assertTrue(entered.wait(1))
            for _ in range(3):
                dialog.save_changes()
                view.refresh_data()
                view.load_data()
                view.open_registration_dialog()
                view.open_edit_dialog(target)
                view.open_delete_dialog(target)
                view._read_finished()
                self.assertFalse(view._start_user_deactivation(interaction, 8, deactivate, users._public_user_error))
            self.assertIs(view._user_interaction, interaction)
            self.assertFalse(view.refresh_button.isEnabled())
            self.query.assert_not_called()
            release.set()
            self.settled(view)
        deactivate.assert_not_called()
        self.assertEqual(len(calls), 1)
        self.query.assert_called_once_with(active_only=True)

    def test_hide_reopen_same_or_other_actor_discards_old_confirmation(self):
        for owner in (7, 9):
            with self.subTest(owner=owner):
                self.parent.current_id = 7
                view = self.view()
                dialog = self.edit(view)
                spy = QSignalSpy(dialog.data_updated)
                operation, entered, release, calls = self.delayed({"id": 8})
                with patch.object(users.USER_REPOSITORY, "update_user", side_effect=operation):
                    dialog.save_changes()
                    self.assertTrue(entered.wait(1))
                    view.hide()
                    self.parent.current_id = owner
                    view.show()
                    self.assertTrue(view._user_write_pending)
                    self.query.assert_not_called()
                    release.set()
                    self.settled(view)
                self.assertEqual(len(calls), 1)
                self.assertEqual(len(spy), 0)
                self.assertTrue(view.load_notice.isHidden())
                self.assertNotIn(owner, [row["id"] for row in view.all_users])

    def test_actor_change_without_hide_discards_old_delivery(self):
        view = self.view()
        dialog = self.edit(view)
        spy = QSignalSpy(dialog.data_updated)
        operation, entered, release, calls = self.delayed({"id": 8})
        with patch.object(users.USER_REPOSITORY, "update_user", side_effect=operation):
            dialog.save_changes()
            self.assertTrue(entered.wait(1))
            self.parent.current_id = 9
            release.set()
            self.settled(view)
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(spy), 0)
        self.assertEqual(view._users_owner, 9)
        self.assertTrue(view.load_notice.isHidden())

    def test_queued_job_owns_frozen_plain_snapshot_not_widgets_after_close(self):
        view = self.view()
        dialog = self.edit(view, "synthetic-password")
        jobs = []
        pool = QThreadPool.globalInstance()
        with patch.object(users, "hash_password", return_value="hash"), \
             patch.object(users.USER_REPOSITORY, "update_user", return_value={"id": 8}) as write:
            with patch("views.background.QThreadPool.globalInstance") as factory:
                factory.return_value.start.side_effect = jobs.append
                dialog.save_changes()
            job = jobs[0]
            self.assertEqual(set(job.operation.__code__.co_freevars),
                             {"operation", "snapshot", "password_hasher", "public_error"})
            captured = dict(zip(job.operation.__code__.co_freevars,
                                (cell.cell_contents for cell in job.operation.__closure__)))
            snapshot = captured["snapshot"]
            self.assertIsInstance(snapshot, writes.UserEditSnapshot)
            with self.assertRaises(FrozenInstanceError):
                snapshot.target_id = 99
            self.assertNotIn("synthetic-password", repr(snapshot))
            self.assertNotIn("ana@example.invalid", repr(snapshot))
            dialog.close()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.assertTrue(sip.isdeleted(dialog))
            self.assertTrue(view._user_write_pending)
            pool.start(job)
            self.settled(view)
        write.assert_called_once()
        self.assertTrue(view.load_notice.isHidden())

    def test_destroyed_page_drops_delivery_not_accepted_sql(self):
        view = self.view()
        dialog = self.edit(view)
        operation, entered, release, calls = self.delayed({"id": 8})
        completed = self.stack.enter_context(patch.object(view, "_user_write_completed"))
        with patch.object(users.USER_REPOSITORY, "update_user", side_effect=operation):
            dialog.save_changes()
            self.assertTrue(entered.wait(1))
            self.views.remove(view)
            view.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.assertTrue(sip.isdeleted(view))
            release.set()
            self.wait(lambda: QThreadPool.globalInstance().activeThreadCount() == 0)
            self.app.processEvents()
        self.assertEqual(len(calls), 1)
        completed.assert_not_called()
        self.query.assert_not_called()

    def test_failed_refresh_after_confirmed_edit_never_claims_rollback(self):
        view = self.view()
        dialog = self.edit(view)
        self.query.side_effect = RuntimeError(records.DIAGNOSTIC)
        with patch.object(users.USER_REPOSITORY, "update_user", return_value={"id": 8}) as write:
            dialog.save_changes()
            self.settled(view)
        write.assert_called_once()
        self.assertIn("Edición confirmada.", view.load_notice.text())
        self.assertIn("No se pudo actualizar", view.load_notice.text())
        self.assertNotIn("revert", view.load_notice.text())
        self.assertNotIn("SELECT", view.load_notice.text())

    def test_pending_reconciliation_blocks_all_forms(self):
        view = self.view()
        dialog = self.edit(view)
        target = dict(dialog.user)
        read, entered, release, _ = self.delayed(records.ROWS)
        self.query.side_effect = read
        with patch.object(users.USER_REPOSITORY, "update_user", return_value={"id": 8}):
            dialog.save_changes()
            self.wait(entered.is_set)
            self.assertFalse(view._user_writer.running)
            self.assertTrue(view._user_write_pending)
            with patch.object(users, "EditDialog") as edit, patch.object(users, "DeleteDialog") as delete, \
                 patch.object(users, "RegistrationDialog") as registration:
                view.open_edit_dialog(target)
                view.open_delete_dialog(target)
                view.open_registration_dialog()
            edit.assert_not_called()
            delete.assert_not_called()
            registration.assert_not_called()
            release.set()
            self.settled(view)
        self.assertEqual(view.load_notice.text(), "Edición confirmada.")

    def test_failed_dispatch_never_hashes_or_writes_or_retries(self):
        for raises in (False, True):
            with self.subTest(raises=raises):
                view = self.view()
                dialog = self.edit(view, "synthetic-password")
                with patch.object(view._user_writer, "start", return_value=False,
                                  side_effect=RuntimeError(records.DIAGNOSTIC) if raises else None), \
                     patch.object(users, "hash_password") as hashing, \
                     patch.object(users.USER_REPOSITORY, "update_user") as write:
                    dialog.save_changes()
                    self.settled(view)
                hashing.assert_not_called()
                write.assert_not_called()
                self.assertIn("No se pudo confirmar", view.load_notice.text())
                self.assertNotIn("SELECT", view.load_notice.text())

    def test_old_read_cannot_release_pending_edit_or_publish_old_rows(self):
        view = self.view()
        dialog = self.edit(view)
        old_read, read_entered, read_release, _ = self.delayed(records.ROWS)
        self.query.side_effect = lambda **kwargs: old_read(**kwargs) if self.query.call_count == 1 else records.ROWS
        view.refresh_data()
        self.assertTrue(read_entered.wait(1))
        operation, entered, release, calls = self.delayed({"id": 8})
        with patch.object(users.USER_REPOSITORY, "update_user", side_effect=operation):
            dialog.save_changes()
            self.assertTrue(entered.wait(1))
            read_release.set()
            self.wait(lambda: not view._reader.running)
            self.assertTrue(view._user_write_pending)
            self.assertFalse(view.refresh_button.isEnabled())
            self.assertEqual(view.all_users, [])
            release.set()
            self.settled(view)
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.query.call_count, 2)

    def test_hide_during_reconciliation_discards_old_confirmation(self):
        view = self.view()
        dialog = self.edit(view)
        old_read, entered, release, _ = self.delayed(records.ROWS)
        self.query.side_effect = lambda **kwargs: old_read(**kwargs) if self.query.call_count == 1 else records.ROWS
        with patch.object(users.USER_REPOSITORY, "update_user", return_value={"id": 8}) as write:
            dialog.save_changes()
            self.wait(entered.is_set)
            view.hide()
            view.show()
            self.assertTrue(view._user_write_pending)
            release.set()
            self.settled(view)
        write.assert_called_once()
        self.assertEqual(self.query.call_count, 2)
        self.assertTrue(view.load_notice.isHidden())

    def test_real_repository_post_commit_read_failure_does_not_retry_sql(self):
        connection = Mock()
        connection.cursor.return_value.fetchone.return_value = {"id": 8}
        repository = users.UserRepository(connection_factory=lambda: connection)
        snapshot = writes.UserEditSnapshot(8, "Ana", "Pérez", "López", "ana@example.invalid", "")
        with patch.object(repository, "get_by_id", side_effect=RuntimeError(records.DIAGNOSTIC)) as read, \
             patch.object(writes, "log_event") as log:
            result = writes.persist_user_edit(repository.update_user, snapshot, Mock(), users._public_user_error)
        self.assertEqual(result, (False, writes.EDIT_UNCONFIRMED))
        connection.commit.assert_called_once_with()
        connection.start_transaction.assert_called_once_with()
        read.assert_called_once_with(8)
        self.assertEqual(connection.cursor.return_value.execute.call_count, 3)
        connection.close.assert_called_once_with()
        self.assertNotIn("SELECT", repr(log.call_args_list))

    def test_identity_checks_reject_before_acceptance_without_hash_or_sql(self):
        for values in ([9], [7, 9], RuntimeError(records.DIAGNOSTIC)):
            with self.subTest(values=type(values).__name__):
                self.parent.current_id = 7
                view = self.view()
                dialog = self.edit(view, "synthetic-password")
                self.parent.get_authenticated_user_id = Mock(side_effect=values)
                with patch.object(users, "hash_password") as hashing, \
                     patch.object(users.USER_REPOSITORY, "update_user") as write:
                    dialog.save_changes()
                hashing.assert_not_called()
                write.assert_not_called()
                self.assertFalse(view._user_write_pending)
                self.parent.get_authenticated_user_id = lambda: self.parent.current_id


if __name__ == "__main__":
    unittest.main()
