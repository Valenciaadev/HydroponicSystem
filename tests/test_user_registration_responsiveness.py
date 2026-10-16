"""Managed registration shares the page writer; bootstrap stays synchronous."""
from dataclasses import FrozenInstanceError
from threading import Event, get_ident
import unittest
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, QThreadPool, QTimer, Qt
from PyQt5.QtTest import QTest

from tests import test_user_write_responsiveness as fixture
from tests import test_user_edit_responsiveness as edit_fixture
from tests import test_user_modal_lifecycle as modal_fixture
from tests import test_user_read_responsiveness as records
from views import registration_view as registration, user_management_view as users, user_writes as writes


class UserRegistrationResponsivenessTests(unittest.TestCase):
    # Delegate helpers, not TestCase inheritance (no duplicate discovered tests).
    setUpClass = classmethod(fixture.UserWriteResponsivenessTests.setUpClass.__func__)
    setUp = fixture.UserWriteResponsivenessTests.setUp
    tearDown = fixture.UserWriteResponsivenessTests.tearDown
    wait = fixture.UserWriteResponsivenessTests.wait
    view = fixture.UserWriteResponsivenessTests.view
    settled = fixture.UserWriteResponsivenessTests.settled
    delayed = edit_fixture.UserEditResponsivenessTests.delayed
    registration = modal_fixture.UserModalLifecycleTests.registration

    def test_real_exec_submit_keeps_qt_alive_and_captures_hash_role_and_fields(self):
        view = self.view()
        operation, entered, release, calls = self.delayed({"id": 12, "password": "private-hash"})
        hash_threads, deliveries, observed = [], [], []
        original = view._user_write_completed
        def completed(*args):
            deliveries.append((get_ident(), args[1]))
            return original(*args)
        def submit():
            form = view._user_interaction.root.registration_view
            for name, value in (("first_name", "Ana"), ("paternal_last_name", "Pérez"),
                                ("maternal_last_name", "López"), ("email", "ana@example.invalid"),
                                ("phone", "1234567890"), ("password", "synthetic-password")):
                getattr(form, name + "_input").input_field.setText(value)
            form.role_combo.setCurrentText("Trabajador")
            QTest.mouseClick(form.accept_button, Qt.LeftButton)
            observed.append(entered.wait(1))
            observed.append(form.password_input.input_field.text())
            observed.append(form.accept_button.isEnabled())
            form.first_name_input.input_field.setText("Changed")
            form.email_input.input_field.setText("changed@example.invalid")
            form.role_combo.setCurrentText("Administrador")
            QTimer.singleShot(0, lambda: (observed.append(get_ident()), release.set()))
        self.stack.enter_context(patch.object(view, "_user_write_completed", side_effect=completed))
        with patch.object(registration.USER_REPOSITORY, "create_user", side_effect=operation), \
             patch.object(registration, "hash_password", side_effect=lambda value: (hash_threads.append((value, get_ident())), "hash")[1]), \
             patch.object(registration, "show_message") as message:
            QTimer.singleShot(0, submit)
            view.open_registration_dialog()  # Real nested Qt loop, not a mocked exec.
            self.settled(view)
        self.assertEqual(observed, [True, "", False, get_ident()])
        self.assertEqual(calls[0][0], ())
        self.assertEqual(calls[0][1], dict(first_name="Ana", paternal_last_name="Pérez",
                         maternal_last_name="López", email="ana@example.invalid", phone="1234567890",
                         password_hash="hash", role_key="operator", status_key="active"))
        self.assertNotEqual(calls[0][2], get_ident())
        self.assertEqual(hash_threads, [("synthetic-password", calls[0][2])])
        self.assertEqual(deliveries, [(get_ident(), (True, writes.REGISTRATION_UNCONFIRMED))])
        self.assertEqual(view.load_notice.text(), "Registro confirmado.")
        message.assert_not_called()
        self.query.assert_called_once_with(active_only=True)

    def test_delayed_hash_is_off_qt_and_accepted_create_survives_session_change(self):
        view = self.view()
        _, form = self.registration(view)
        hashing, entered, release, calls = self.delayed("hash")
        with patch.object(registration, "hash_password", side_effect=hashing), \
             patch.object(registration.USER_REPOSITORY, "create_user", return_value={"id": 12}) as create:
            form.register_action()
            self.assertTrue(entered.wait(1))
            ticks = []
            QTimer.singleShot(0, lambda: ticks.append(get_ident()))
            self.wait(lambda: bool(ticks))
            self.assertEqual(ticks, [get_ident()])
            self.assertNotEqual(calls[0][2], get_ident())
            create.assert_not_called()
            view.hide()
            self.parent.current_id = 9
            view.show()
            self.assertTrue(view._user_write_pending)
            release.set()
            self.settled(view)
        create.assert_called_once()
        self.assertEqual(view._users_owner, 9)
        self.assertTrue(view.load_notice.isHidden())

    def test_real_exec_cancel_accepts_dialog_but_does_not_abort_create_or_double_read(self):
        view = self.view()
        operation, entered, release, calls = self.delayed({"id": 12})
        def submit_and_close():
            form = view._user_interaction.root.registration_view
            for name, value in (("first_name", "Ana"), ("paternal_last_name", "Pérez"),
                                ("maternal_last_name", "López"), ("email", "ana@example.invalid"),
                                ("phone", "1234567890"), ("password", "synthetic-password")):
                getattr(form, name + "_input").input_field.setText(value)
            form.role_combo.setCurrentText("Trabajador")
            form.accept_button.click()
            form.on_cancel()  # Existing close_dialog accepts, unlike window-X.
        with patch.object(registration, "hash_password", return_value="hash"), \
             patch.object(registration.USER_REPOSITORY, "create_user", side_effect=operation):
            QTimer.singleShot(0, submit_and_close)
            view.open_registration_dialog()
            self.assertTrue(entered.wait(1))
            self.assertTrue(view._user_writer.running)
            self.assertTrue(view._user_write_pending)
            self.query.assert_not_called()
            release.set()
            self.settled(view)
        self.assertEqual(len(calls), 1)
        self.query.assert_called_once_with(active_only=True)
        self.assertTrue(view.load_notice.isHidden())

    def test_hash_failure_never_creates_and_private_errors_stay_bounded(self):
        view = self.view()
        _, form = self.registration(view)
        with patch.object(registration, "hash_password", side_effect=ValueError(records.DIAGNOSTIC)), \
             patch.object(registration.USER_REPOSITORY, "create_user") as create, \
             patch.object(writes, "log_event") as log:
            form.register_action()
            self.settled(view)
        create.assert_not_called()
        self.assertIn("confirmar", view.load_notice.text())
        for private in ("SELECT", "private@example.invalid", "synthetic-private"):
            self.assertNotIn(private, view.load_notice.text() + repr(log.call_args_list))

    def test_unexpected_rows_and_post_commit_read_failure_are_not_success_or_retry(self):
        for result in (None, True, False, 12, {}, {"id": 0}, {"id": -1}, {"id": True}, {"id": "12"},
                       RuntimeError(records.DIAGNOSTIC), ValueError(records.DIAGNOSTIC)):
            with self.subTest(result=repr(type(result))):
                view = self.view()
                _, form = self.registration(view)
                operation, entered, release, calls = self.delayed(result)
                with patch.object(registration, "hash_password", return_value="hash"), \
                     patch.object(registration.USER_REPOSITORY, "create_user", side_effect=operation), \
                     patch.object(writes, "log_event") as log:
                    form.register_action()
                    self.assertTrue(entered.wait(1))
                    release.set()
                    self.settled(view)
                self.assertEqual(len(calls), 1)
                self.assertIn("confirmar", view.load_notice.text())
                self.assertNotIn("revert", view.load_notice.text())
                self.assertNotIn("SELECT", view.load_notice.text() + repr(log.call_args_list))
                self.query.assert_called_once_with(active_only=True)

    def test_duplicate_email_and_known_validation_keep_public_messages(self):
        duplicate = RuntimeError(records.DIAGNOSTIC)
        duplicate.errno = 1062
        for error, text in ((duplicate, "El correo electrónico ya está registrado. Usa uno diferente."),
                            (ValueError("El nombre es obligatorio."), "El nombre es obligatorio.")):
            with self.subTest(error=type(error).__name__):
                view = self.view()
                _, form = self.registration(view)
                with patch.object(registration, "hash_password", return_value="hash"), \
                     patch.object(registration.USER_REPOSITORY, "create_user", side_effect=error) as create:
                    form.register_action()
                    self.settled(view)
                create.assert_called_once()
                self.assertEqual(view.load_notice.text(), text)

    def test_duplicates_cross_writes_forms_and_refresh_share_one_slot(self):
        view = self.view()
        target = dict(view.all_users[0])
        root, form = self.registration(view)
        context = root._user_interaction
        operation, entered, release, calls = self.delayed({"id": 12})
        with patch.object(registration, "hash_password", return_value="hash"), \
             patch.object(registration.USER_REPOSITORY, "create_user", side_effect=operation), \
             patch.object(users.USER_REPOSITORY, "update_user") as edit, \
             patch.object(registration, "show_message") as message, \
             patch.object(users.USER_REPOSITORY, "deactivate_user") as delete:
            form.register_action()
            self.assertTrue(entered.wait(1))
            for _ in range(3):
                form.register_action()
                view.refresh_data()
                view.load_data()
                view._read_finished()
                view.open_registration_dialog()
                view.open_edit_dialog(target)
                view.open_delete_dialog(target)
                self.assertFalse(view._start_user_deactivation(context, 8, delete, users._public_user_error))
                self.assertFalse(view._start_user_edit(context, None, edit, Mock(), users._public_user_error))
            self.assertIs(view._user_interaction, context)
            self.assertFalse(view.refresh_button.isEnabled())
            self.query.assert_not_called()
            release.set()
            self.settled(view)
        self.assertEqual(len(calls), 1)
        edit.assert_not_called()
        delete.assert_not_called()
        message.assert_not_called()
        self.query.assert_called_once_with(active_only=True)

    def test_hide_reopen_same_or_new_actor_does_not_revive_old_result(self):
        for owner in (7, 9):
            with self.subTest(owner=owner):
                self.parent.current_id = 7
                view = self.view()
                _, form = self.registration(view)
                operation, entered, release, calls = self.delayed({"id": 12})
                with patch.object(registration, "hash_password", return_value="hash"), \
                     patch.object(registration.USER_REPOSITORY, "create_user", side_effect=operation):
                    form.register_action()
                    self.assertTrue(entered.wait(1))
                    view.hide()
                    self.parent.current_id = owner
                    view.show()
                    self.assertTrue(view._user_write_pending)
                    self.query.assert_not_called()
                    release.set()
                    self.settled(view)
                self.assertEqual(len(calls), 1)
                self.assertTrue(view.load_notice.isHidden())
                self.assertNotIn(owner, [row["id"] for row in view.all_users])

    def test_actor_change_without_hide_discards_old_notice(self):
        view = self.view()
        _, form = self.registration(view)
        operation, entered, release, _ = self.delayed({"id": 12})
        with patch.object(registration, "hash_password", return_value="hash"), \
             patch.object(registration.USER_REPOSITORY, "create_user", side_effect=operation):
            form.register_action()
            self.assertTrue(entered.wait(1))
            self.parent.current_id = 9
            release.set()
            self.settled(view)
        self.assertEqual(view._users_owner, 9)
        self.assertTrue(view.load_notice.isHidden())

    def test_queue_owns_plain_frozen_snapshot_after_root_is_closed(self):
        view = self.view()
        root, form = self.registration(view)
        jobs = []
        pool = QThreadPool.globalInstance()
        with patch.object(registration, "hash_password", return_value="hash"), \
             patch.object(registration.USER_REPOSITORY, "create_user", return_value={"id": 12}) as create:
            with patch("views.background.QThreadPool.globalInstance") as factory:
                factory.return_value.start.side_effect = jobs.append
                form.register_action()
            operation = jobs[0].operation
            self.assertEqual(set(operation.__code__.co_freevars),
                             {"operation", "snapshot", "password_hasher", "public_error"})
            captured = dict(zip(operation.__code__.co_freevars,
                                (cell.cell_contents for cell in operation.__closure__)))
            snapshot = captured["snapshot"]
            self.assertIsInstance(snapshot, writes.UserRegistrationSnapshot)
            with self.assertRaises(FrozenInstanceError):
                snapshot.role_key = "administrator"
            for private in ("ana@example.invalid", "synthetic-private", "1234567890"):
                self.assertNotIn(private, repr(snapshot))
            root.close()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.assertTrue(sip.isdeleted(root))
            self.assertTrue(view._user_write_pending)
            pool.start(jobs[0])
            self.settled(view)
        create.assert_called_once()
        self.assertTrue(view.load_notice.isHidden())

    def test_destroyed_page_drops_delivery_not_an_accepted_create(self):
        view = self.view()
        _, form = self.registration(view)
        operation, entered, release, calls = self.delayed({"id": 12})
        completed = self.stack.enter_context(patch.object(view, "_user_write_completed"))
        with patch.object(registration, "hash_password", return_value="hash"), \
             patch.object(registration.USER_REPOSITORY, "create_user", side_effect=operation):
            form.register_action()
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

    def test_failed_list_after_confirmed_registration_never_claims_rollback(self):
        view = self.view()
        _, form = self.registration(view)
        self.query.side_effect = RuntimeError(records.DIAGNOSTIC)
        with patch.object(registration, "hash_password", return_value="hash"), \
             patch.object(registration.USER_REPOSITORY, "create_user", return_value={"id": 12}) as create:
            form.register_action()
            self.settled(view)
        create.assert_called_once()
        self.assertIn("Registro confirmado.", view.load_notice.text())
        self.assertIn("No se pudo actualizar", view.load_notice.text())
        self.assertNotIn("revert", view.load_notice.text())

    def test_reconciliation_keeps_all_forms_blocked_until_read_finishes(self):
        view = self.view()
        target = dict(view.all_users[0])
        _, form = self.registration(view)
        read, entered, release, _ = self.delayed(records.ROWS)
        self.query.side_effect = read
        with patch.object(registration, "hash_password", return_value="hash"), \
             patch.object(registration.USER_REPOSITORY, "create_user", return_value={"id": 12}):
            form.register_action()
            self.wait(entered.is_set)
            self.assertFalse(view._user_writer.running)
            self.assertTrue(view._user_write_pending)
            with patch.object(users, "RegistrationDialog") as create, patch.object(users, "EditDialog") as edit, \
                 patch.object(users, "DeleteDialog") as delete:
                view.open_registration_dialog()
                view.open_edit_dialog(target)
                view.open_delete_dialog(target)
            for factory in (create, edit, delete):
                factory.assert_not_called()
            release.set()
            self.settled(view)
        self.assertEqual(view.load_notice.text(), "Registro confirmado.")

    def test_old_read_cannot_release_pending_create_or_publish_old_rows(self):
        view = self.view()
        _, form = self.registration(view)
        read, read_entered, read_release, _ = self.delayed(records.ROWS)
        self.query.side_effect = lambda **kwargs: read(**kwargs) if self.query.call_count == 1 else records.ROWS
        view.refresh_data()
        self.assertTrue(read_entered.wait(1))
        operation, entered, release, _ = self.delayed({"id": 12})
        with patch.object(registration, "hash_password", return_value="hash"), \
             patch.object(registration.USER_REPOSITORY, "create_user", side_effect=operation):
            form.register_action()
            self.assertTrue(entered.wait(1))
            read_release.set()
            self.wait(lambda: not view._reader.running)
            self.assertTrue(view._user_write_pending)
            self.assertFalse(view.refresh_button.isEnabled())
            self.assertEqual(view.all_users, [])
            release.set()
            self.settled(view)
        self.assertEqual(self.query.call_count, 2)

    def test_failed_or_rejected_dispatch_never_hashes_or_creates(self):
        for raises in (False, True):
            with self.subTest(raises=raises):
                view = self.view()
                _, form = self.registration(view)
                with patch.object(view._user_writer, "start", return_value=False,
                                  side_effect=RuntimeError(records.DIAGNOSTIC) if raises else None), \
                     patch.object(registration, "hash_password") as hashing, \
                     patch.object(registration.USER_REPOSITORY, "create_user") as create:
                    form.register_action()
                    self.settled(view)
                hashing.assert_not_called()
                create.assert_not_called()
                self.assertIn("confirmar", view.load_notice.text())
                self.assertNotIn("SELECT", view.load_notice.text())

    def test_both_identity_checks_before_acceptance_prevent_hash_and_sql(self):
        for values in ([9], [7, 9], RuntimeError(records.DIAGNOSTIC)):
            with self.subTest(values=type(values).__name__):
                self.parent.current_id = 7
                view = self.view()
                _, form = self.registration(view)
                self.parent.get_authenticated_user_id = Mock(side_effect=values)
                with patch.object(registration, "hash_password") as hashing, \
                     patch.object(registration.USER_REPOSITORY, "create_user") as create:
                    form.register_action()
                hashing.assert_not_called()
                create.assert_not_called()
                self.assertFalse(view._user_write_pending)
                self.parent.get_authenticated_user_id = lambda: self.parent.current_id

    def test_validation_happens_before_acceptance_hash_or_sql(self):
        view = self.view()
        _, form = self.registration(view)
        for field, value in (("email", "invalid"), ("password", "short"), ("phone", "invalid")):
            input_field = getattr(form, field + "_input").input_field
            original = input_field.text()
            input_field.setText(value)
            with patch.object(registration, "hash_password") as hashing, \
                 patch.object(registration.USER_REPOSITORY, "create_user") as create, \
                 patch.object(registration, "show_message") as message:
                form.register_action()
            hashing.assert_not_called()
            create.assert_not_called()
            message.assert_called_once()
            self.assertFalse(view._user_write_pending)
            input_field.setText(original)

    def test_real_repository_post_commit_read_failure_does_not_create_twice(self):
        connection = Mock()
        connection.cursor.return_value.fetchone.side_effect = [{"role_id": 2}, {"user_status_id": 1}]
        connection.cursor.return_value.lastrowid = 12
        repository = users.UserRepository(connection_factory=lambda: connection)
        snapshot = writes.UserRegistrationSnapshot("Ana", "Pérez", "López", "ana@example.invalid",
                                                   "1234567890", "synthetic-password", "operator")
        with patch.object(repository, "get_by_id", side_effect=RuntimeError(records.DIAGNOSTIC)) as read, \
             patch.object(writes, "log_event") as log:
            result = writes.persist_user_registration(repository.create_user, snapshot, Mock(return_value="hash"),
                                                       registration.registration_failure_message)
        self.assertFalse(result[0])
        connection.commit.assert_called_once_with()
        connection.start_transaction.assert_called_once_with()
        self.assertEqual(connection.cursor.return_value.execute.call_count, 4)
        read.assert_called_once_with(12)
        connection.close.assert_called_once_with()
        self.assertNotIn("SELECT", repr(log.call_args_list))

    def test_hide_during_reconciliation_discards_notice_not_read_slot(self):
        view = self.view()
        _, form = self.registration(view)
        read, entered, release, _ = self.delayed(records.ROWS)
        self.query.side_effect = lambda **kwargs: read(**kwargs) if self.query.call_count == 1 else records.ROWS
        with patch.object(registration, "hash_password", return_value="hash"), \
             patch.object(registration.USER_REPOSITORY, "create_user", return_value={"id": 12}) as create:
            form.register_action()
            self.wait(entered.is_set)
            view.hide()
            view.show()
            self.assertTrue(view._user_write_pending)
            release.set()
            self.settled(view)
        create.assert_called_once()
        self.assertEqual(self.query.call_count, 2)
        self.assertTrue(view.load_notice.isHidden())


if __name__ == "__main__":
    unittest.main()
