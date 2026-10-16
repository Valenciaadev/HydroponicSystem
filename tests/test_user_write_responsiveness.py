"""Accepted deactivation is off Qt and single-flight through reconciliation."""
from contextlib import ExitStack
from threading import Event, get_ident
import unittest
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, QThreadPool, QTimer, Qt
from PyQt5.QtTest import QSignalSpy, QTest

from tests import test_user_read_responsiveness as fixture
from views import user_management_view as users, user_writes as writes


class UserWriteResponsivenessTests(unittest.TestCase):
    setUpClass = classmethod(fixture.UserReadResponsivenessTests.setUpClass.__func__)
    wait = fixture.UserReadResponsivenessTests.wait

    def setUp(self):
        fixture.UserReadResponsivenessTests.setUp(self)
        self.stack = ExitStack()
        self.query = self.stack.enter_context(patch.object(users.USER_REPOSITORY, "list_users", return_value=fixture.ROWS))
        self.releases = []

    def tearDown(self):
        try:
            for release in self.releases:
                release.set()
            for view in self.views:
                view.close()
                self.wait(lambda: not view._reader.running and not view._deactivation_writer.running)
                view.deleteLater()
            self.parent.deleteLater()
            self.app.processEvents()
        finally:
            self.stack.close()

    def settled(self, view):
        self.wait(lambda: not view._deactivation_pending and not view._deactivation_writer.running
                  and not view._reader.running)

    def view(self):
        view = users.UserManagementView(self.parent, defer_load=True)
        self.views.append(view)
        view.show()
        self.settled(view)
        self.query.reset_mock()
        return view

    def dialogs(self, view):
        view.open_delete_dialog(view.all_users[0])
        root = view.delete_dialog
        root.accept_deletion()
        return root, root.confirmation_dialog

    def delayed(self, result=True):
        entered, release = Event(), Event()
        self.releases.append(release)
        calls = []
        def operation(target_id):
            calls.append((target_id, get_ident()))
            entered.set()
            if not release.wait(5):
                raise AssertionError("Test write not released")
            if isinstance(result, Exception):
                raise result
            return result
        return operation, entered, release, calls

    def test_blocked_write_keeps_qt_alive_and_delivers_on_qt_with_one_read(self):
        view = self.view()
        user = view.all_users[0]
        root, dialog = self.dialogs(view)
        spy = QSignalSpy(root.user_deleted)
        operation, entered, release, calls = self.delayed()
        delivered = []
        original = view._deactivation_completed
        def completed(*args):
            delivered.append(get_ident())
            return original(*args)
        self.stack.enter_context(patch.object(view, "_deactivation_completed", side_effect=completed))
        with patch.object(users.USER_REPOSITORY, "deactivate_user", side_effect=operation):
            QTest.mouseClick(dialog.confirm_button, Qt.LeftButton)
            self.assertTrue(entered.wait(1))
            user["id"] = 99
            ticks = []
            QTimer.singleShot(0, lambda: ticks.append(True))
            self.wait(lambda: bool(ticks))
            self.assertTrue(view._deactivation_pending)
            self.assertFalse(view.refresh_button.isEnabled())
            self.query.assert_not_called()
            release.set()
            self.settled(view)
        self.assertEqual(calls[0][0], 8)
        self.assertNotEqual(calls[0][1], get_ident())
        self.assertEqual(delivered, [get_ident()])
        self.assertEqual(len(spy), 1)
        self.assertEqual(view.load_notice.text(), "Desactivación confirmada.")
        self.query.assert_called_once_with(active_only=True)

    def test_false_unexpected_results_and_private_errors_are_not_confirmation_or_retry(self):
        for result in (False, None, 1, RuntimeError(fixture.DIAGNOSTIC), ValueError(fixture.DIAGNOSTIC)):
            with self.subTest(result=type(result).__name__):
                view = self.view()
                root, dialog = self.dialogs(view)
                spy = QSignalSpy(root.user_deleted)
                operation, entered, release, calls = self.delayed(result)
                with patch.object(users.USER_REPOSITORY, "deactivate_user", side_effect=operation), \
                     patch.object(writes, "log_event") as log:
                    dialog.delete_user()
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

    def test_last_active_admin_error_keeps_fixed_public_message(self):
        view = self.view()
        _, dialog = self.dialogs(view)
        message = "No se puede desactivar el último administrador activo."
        with patch.object(users.USER_REPOSITORY, "deactivate_user", side_effect=ValueError(message)) as write:
            dialog.delete_user()
            self.settled(view)
        write.assert_called_once_with(8)
        self.assertEqual(view.load_notice.text(), message)

    def test_duplicate_actions_and_refresh_cannot_overlap_or_release_pending_write(self):
        view = self.view()
        root, dialog = self.dialogs(view)
        context = root._user_interaction
        target = dict(view.all_users[0])
        operation, entered, release, calls = self.delayed()
        with patch.object(users.USER_REPOSITORY, "deactivate_user", side_effect=operation):
            dialog.delete_user()
            self.assertTrue(entered.wait(1))
            for _ in range(3):
                dialog.delete_user()
                view.refresh_data()
                view.load_data()
                view.open_registration_dialog()
                view.open_edit_dialog(target)
                view._read_finished()
            self.assertIs(view._user_interaction, context)
            self.assertTrue(view._deactivation_pending)
            self.query.assert_not_called()
            release.set()
            self.settled(view)
        self.assertEqual(len(calls), 1)
        self.query.assert_called_once_with(active_only=True)

    def test_hide_reopen_same_or_new_user_retains_slot_without_old_signal(self):
        for owner in (7, 9):
            with self.subTest(owner=owner):
                self.parent.current_id = 7
                view = self.view()
                root, dialog = self.dialogs(view)
                spy = QSignalSpy(root.user_deleted)
                operation, entered, release, calls = self.delayed()
                with patch.object(users.USER_REPOSITORY, "deactivate_user", side_effect=operation):
                    dialog.delete_user()
                    self.assertTrue(entered.wait(1))
                    view.hide()
                    self.parent.current_id = owner
                    view.show()
                    self.app.processEvents()
                    self.assertTrue(view._deactivation_writer.running)
                    self.assertTrue(view._deactivation_pending)
                    self.query.assert_not_called()
                    release.set()
                    self.settled(view)
                self.assertEqual(len(calls), 1)
                self.assertEqual(len(spy), 0)
                self.assertTrue(view.load_notice.isHidden())
                self.assertNotIn(owner, [row["id"] for row in view.all_users])
                self.query.assert_called_once_with(active_only=True)

    def test_identity_change_without_hide_discards_old_result_and_rereads_current_list(self):
        view = self.view()
        root, dialog = self.dialogs(view)
        spy = QSignalSpy(root.user_deleted)
        operation, entered, release, calls = self.delayed()
        with patch.object(users.USER_REPOSITORY, "deactivate_user", side_effect=operation):
            dialog.delete_user()
            self.assertTrue(entered.wait(1))
            self.parent.current_id = 9
            release.set()
            self.settled(view)
        self.assertEqual(len(calls), 1)
        self.assertEqual(len(spy), 0)
        self.assertEqual(view._users_owner, 9)
        self.assertEqual([row["id"] for row in view.all_users], [7, 8])
        self.assertTrue(view.load_notice.isHidden())

    def test_closed_dialog_does_not_abort_an_accepted_write(self):
        view = self.view()
        root, dialog = self.dialogs(view)
        operation, entered, release, calls = self.delayed()
        with patch.object(users.USER_REPOSITORY, "deactivate_user", side_effect=operation):
            dialog.delete_user()
            self.assertTrue(entered.wait(1))
            root.close()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.assertTrue(sip.isdeleted(root))
            self.assertTrue(view._deactivation_pending)
            release.set()
            self.settled(view)
        self.assertEqual(len(calls), 1)
        self.assertTrue(view.load_notice.isHidden())

    def test_pool_queued_write_still_runs_after_hide_without_widget_capture(self):
        view = self.view()
        _, dialog = self.dialogs(view)
        jobs = []
        pool = QThreadPool.globalInstance()
        with patch("views.background.QThreadPool.globalInstance") as factory, \
             patch.object(users.USER_REPOSITORY, "deactivate_user", return_value=True) as write:
            factory.return_value.start.side_effect = jobs.append
            dialog.delete_user()
            self.assertEqual(len(jobs), 1)
            captured = [cell.cell_contents for cell in jobs[0].operation.__closure__]
            self.assertEqual(set(jobs[0].operation.__code__.co_freevars),
                             {"operation", "target_id", "public_error"})
            self.assertNotIn(view, captured)
            self.assertNotIn(dialog, captured)
            view.hide()
            pool.start(jobs[0])
            self.wait(lambda: not view._deactivation_writer.running)
        write.assert_called_once_with(8)
        self.assertFalse(view._deactivation_pending)
        self.query.assert_not_called()

    def test_destroyed_page_drops_delivery_but_accepted_write_completes(self):
        view = self.view()
        _, dialog = self.dialogs(view)
        operation, entered, release, calls = self.delayed()
        completed = self.stack.enter_context(patch.object(view, "_deactivation_completed"))
        with patch.object(users.USER_REPOSITORY, "deactivate_user", side_effect=operation):
            dialog.delete_user()
            self.assertTrue(entered.wait(1))
            self.views.remove(view)
            view.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.assertTrue(sip.isdeleted(view))
            release.set()
            self.wait(lambda: len(calls) == 1 and QThreadPool.globalInstance().activeThreadCount() == 0)
            self.app.processEvents()
        completed.assert_not_called()
        self.query.assert_not_called()

    def test_failed_refresh_after_confirmed_write_does_not_claim_rollback(self):
        view = self.view()
        _, dialog = self.dialogs(view)
        self.query.side_effect = RuntimeError(fixture.DIAGNOSTIC)
        with patch.object(users.USER_REPOSITORY, "deactivate_user", return_value=True) as write:
            dialog.delete_user()
            self.settled(view)
        write.assert_called_once_with(8)
        self.assertIn("Desactivación confirmada.", view.load_notice.text())
        self.assertIn("No se pudo actualizar", view.load_notice.text())
        self.assertNotIn("revert", view.load_notice.text())
        self.assertNotIn("SELECT", view.load_notice.text())
        self.assertEqual(view._load_status, "error")

    def test_read_started_before_write_cannot_release_busy_or_publish_old_rows(self):
        view = self.view()
        _, dialog = self.dialogs(view)
        read_entered, read_release = Event(), Event()
        self.releases.append(read_release)
        def old_read(**_):
            read_entered.set()
            read_release.wait(5)
            return fixture.ROWS
        self.query.side_effect = lambda **kwargs: old_read(**kwargs) if self.query.call_count == 1 else fixture.ROWS
        view.refresh_data()
        self.assertTrue(read_entered.wait(1))
        operation, entered, release, calls = self.delayed()
        with patch.object(users.USER_REPOSITORY, "deactivate_user", side_effect=operation):
            dialog.delete_user()
            self.assertTrue(entered.wait(1))
            read_release.set()
            self.wait(lambda: not view._reader.running)
            self.assertTrue(view._deactivation_pending)
            self.assertFalse(view.refresh_button.isEnabled())
            self.assertEqual(view.all_users, [])
            self.assertEqual(self.query.call_count, 1)
            release.set()
            self.settled(view)
        self.assertEqual(len(calls), 1)
        self.assertEqual(self.query.call_count, 2)

    def test_pending_reconciliation_blocks_new_forms_until_read_finishes(self):
        view = self.view()
        _, dialog = self.dialogs(view)
        target = dict(view.all_users[0])
        entered, release = Event(), Event()
        self.releases.append(release)
        def read(**_):
            entered.set()
            release.wait(5)
            return fixture.ROWS
        self.query.side_effect = read
        with patch.object(users.USER_REPOSITORY, "deactivate_user", return_value=True):
            dialog.delete_user()
            self.wait(entered.is_set)
            self.assertTrue(view._deactivation_pending)
            self.assertFalse(view._deactivation_writer.running)
            with patch.object(users, "EditDialog") as factory:
                view.open_edit_dialog(target)
            factory.assert_not_called()
            release.set()
            self.settled(view)
        self.assertEqual(view.load_notice.text(), "Desactivación confirmada.")

    def test_failed_dispatch_is_bounded_and_recovers_without_write_or_retry(self):
        for raises in (True, False):
            with self.subTest(raises=raises):
                view = self.view()
                _, dialog = self.dialogs(view)
                with patch.object(view._deactivation_writer, "start", side_effect=RuntimeError(fixture.DIAGNOSTIC) if raises else None,
                                  return_value=False), \
                     patch.object(users.USER_REPOSITORY, "deactivate_user") as write:
                    dialog.delete_user()
                    self.settled(view)
                write.assert_not_called()
                self.assertIn("No se pudo confirmar", view.load_notice.text())
                self.assertNotIn("SELECT", view.load_notice.text())
                self.query.assert_called_once_with(active_only=True)

    def test_identity_unavailable_before_acceptance_never_starts_write(self):
        view = self.view()
        _, dialog = self.dialogs(view)
        self.parent.get_authenticated_user_id = Mock(side_effect=RuntimeError(fixture.DIAGNOSTIC))
        with patch.object(users.USER_REPOSITORY, "deactivate_user") as write:
            dialog.delete_user()
        write.assert_not_called()
        self.assertFalse(view._deactivation_pending)
        self.assertEqual(view.all_users, [])
        self.assertNotIn("SELECT", view.load_notice.text())

    def test_second_identity_check_before_dispatch_can_reject_the_write(self):
        view = self.view()
        _, dialog = self.dialogs(view)
        self.parent.get_authenticated_user_id = Mock(side_effect=[7, 9])
        with patch.object(users.USER_REPOSITORY, "deactivate_user") as write:
            dialog.delete_user()
        write.assert_not_called()
        self.assertFalse(view._deactivation_pending)
        self.assertEqual(view.all_users, [])

    def test_hide_during_reconciliation_discards_old_confirmation_not_read_slot(self):
        view = self.view()
        _, dialog = self.dialogs(view)
        entered, release = Event(), Event()
        self.releases.append(release)
        def old_read(**_):
            entered.set()
            release.wait(5)
            return fixture.ROWS
        self.query.side_effect = lambda **kwargs: old_read(**kwargs) if self.query.call_count == 1 else fixture.ROWS
        with patch.object(users.USER_REPOSITORY, "deactivate_user", return_value=True) as write:
            dialog.delete_user()
            self.wait(entered.is_set)
            view.hide()
            view.show()
            self.app.processEvents()
            self.assertTrue(view._deactivation_pending)
            self.assertEqual(self.query.call_count, 1)
            release.set()
            self.settled(view)
        write.assert_called_once_with(8)
        self.assertEqual(self.query.call_count, 2)
        self.assertTrue(view.load_notice.isHidden())
        self.assertEqual(view._load_status, "ready")


if __name__ == "__main__":
    unittest.main()
