"""Accepted Automation duplicate stays paused; SQL runs off Qt once per page."""
from threading import Event, get_ident
import unittest
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, QThreadPool, QTimer, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QPushButton

from tests import test_rule_read_responsiveness as fixture
from tests.test_visual_review import RULES
from models.repositories.automation_repository import AutomationRepository
from services.automation_service import AutomationService
from views import automation_view as automation, rule_writes as writes, rule_errors


SOURCE = "aabbccdd-1111-4111-8111-000000000001"
COPIED = "bbccddee-1111-4111-8111-000000000002"
ROW = {**RULES[0], "rule_uuid": SOURCE}
COPY = {**ROW, "rule_uuid": COPIED, "name": "Copia", "is_enabled": 0, "next_run_at": None}
PRIVATE = "SELECT private_field; private@example.invalid; password=synthetic-private"


class RuleWriteResponsivenessTests(unittest.TestCase):
    setUpClass = classmethod(fixture.RuleReadResponsivenessTests.setUpClass.__func__)
    setUp = fixture.RuleReadResponsivenessTests.setUp
    wait = fixture.RuleReadResponsivenessTests.wait

    def tearDown(self):
        for release in self.releases:
            release.set()
        for view in self.views:
            view.close()
            self.wait(lambda: not view._reader.running and not view._rule_writer.running)
            view.deleteLater()
        self.parent.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.app.processEvents()

    def view(self):
        self.parent.current_id = 7
        service = Mock()
        service.list_automations.return_value = [dict(ROW)]
        view = automation.AutomationView(self.parent, embed=True, service=service, defer_load=True)
        self.views.append(view)
        view.show()
        self.settled(view)
        service.list_automations.reset_mock()
        return view, service

    def settled(self, view):
        self.wait(lambda: not view._rule_write_pending and not view._rule_writer.running and not view._reader.running)

    def delayed(self, value):
        entered, release = Event(), Event()
        self.releases.append(release)
        calls = []
        def operation(*args, **kwargs):
            calls.append((args, kwargs, get_ident()))
            entered.set()
            if not release.wait(5):
                raise AssertionError("Test operation not released")
            if isinstance(value, Exception):
                raise value
            return value
        return operation, entered, release, calls

    def test_real_duplicate_button_keeps_qt_alive_captures_id_and_delivers_only_bool(self):
        view, service = self.view()
        source = view.rules[0]
        operation, entered, release, calls = self.delayed(COPY)
        service.duplicate.side_effect = operation
        service.list_automations.return_value = [dict(ROW), dict(COPY)]
        deliveries = []
        original = view._rule_write_completed
        view._rule_write_completed = lambda *args: (deliveries.append((get_ident(), args[1])), original(*args))
        button = next(b for b in view.findChildren(QPushButton) if b.text() == "Duplicar")
        QTest.mouseClick(button, Qt.LeftButton)
        self.assertTrue(entered.wait(1))
        source["rule_uuid"] = COPIED
        ticks = []
        QTimer.singleShot(0, lambda: ticks.append(get_ident()))
        self.wait(lambda: bool(ticks))
        self.assertEqual(ticks, [get_ident()])
        self.assertTrue(view._rule_write_pending)
        self.assertFalse(view.refresh_button.isEnabled())
        self.assertEqual(view.refresh_button.text(), "Duplicando…")
        service.list_automations.assert_not_called()
        release.set()
        self.settled(view)
        self.assertEqual(calls[0][0], (SOURCE,))
        self.assertNotEqual(calls[0][2], get_ident())
        self.assertEqual(deliveries, [(get_ident(), (True, writes.UNCONFIRMED))])
        self.assertEqual(view.notice.text(), "Copia confirmada como pausada.")
        service.list_automations.assert_called_once_with()
        service.set_enabled.assert_not_called()

    def test_unexpected_or_enabled_results_and_private_errors_never_confirm_or_retry(self):
        for result in (False, None, 1, {}, {**COPY, "rule_uuid": SOURCE.upper()},
                       {**COPY, "rule_uuid": "not-a-uuid"}, {**COPY, "is_enabled": 1},
                       {**COPY, "is_enabled": "0"}, {**COPY, "next_run_at": "future"},
                       {key: value for key, value in COPY.items() if key != "next_run_at"},
                       RuntimeError(PRIVATE), ValueError(PRIVATE)):
            with self.subTest(result=type(result).__name__):
                view, service = self.view()
                service.duplicate.side_effect = result if isinstance(result, Exception) else None
                service.duplicate.return_value = result
                with patch.object(rule_errors, "log_event") as log:
                    view.duplicate_rule(dict(ROW))
                    self.settled(view)
                service.duplicate.assert_called_once_with(SOURCE)
                self.assertIn("confirmar", view.notice.text())
                self.assertNotIn("revert", view.notice.text())
                for private in ("SELECT", "private@example.invalid", "synthetic-private"):
                    self.assertNotIn(private, view.notice.text() + repr(log.call_args_list))

    def test_known_validation_message_stays_public(self):
        view, service = self.view()
        service.duplicate.side_effect = ValueError("La automatización no existe.")
        view.duplicate_rule(dict(ROW))
        self.settled(view)
        self.assertEqual(view.notice.text(), "La automatización no existe.")
        service.duplicate.assert_called_once_with(SOURCE)

    def test_duplicate_and_all_other_actions_and_refresh_cannot_overlap_write(self):
        view, service = self.view()
        operation, entered, release, calls = self.delayed(COPY)
        service.duplicate.side_effect = operation
        view.duplicate_rule(dict(ROW))
        self.assertTrue(entered.wait(1))
        for _ in range(3):
            view.duplicate_rule(dict(ROW))
            view.create_rule()
            view.edit_rule(dict(ROW))
            view.toggle_rule(dict(ROW))
            view.delete_rule(dict(ROW))
            view.show_history()
            view.refresh()
            view.refresh_async()
            view._rule_read_finished()
        self.assertTrue(view._rule_write_pending)
        self.assertFalse(view.refresh_button.isEnabled())
        service.list_automations.assert_not_called()
        self.assertIsNone(view._active_rule_dialog)
        for name in ("create_automation", "update_automation", "set_enabled", "delete", "list_history"):
            getattr(service, name).assert_not_called()
        release.set()
        self.settled(view)
        self.assertEqual(len(calls), 1)
        service.list_automations.assert_called_once_with()

    def test_hide_show_same_or_other_actor_retains_slot_without_old_confirmation(self):
        for owner in (7, 9):
            with self.subTest(owner=owner):
                view, service = self.view()
                operation, entered, release, calls = self.delayed(COPY)
                service.duplicate.side_effect = operation
                view.duplicate_rule(dict(ROW))
                self.assertTrue(entered.wait(1))
                view.hide()
                self.parent.current_id = owner
                view.show()
                self.assertTrue(view._rule_write_pending)
                service.list_automations.assert_not_called()
                release.set()
                self.settled(view)
                self.assertEqual(len(calls), 1)
                self.assertEqual(view._read_owner, owner)
                self.assertTrue(view.notice.isHidden())

    def test_actor_change_without_hide_discards_result_then_reads_current_owner(self):
        view, service = self.view()
        operation, entered, release, _ = self.delayed(COPY)
        service.duplicate.side_effect = operation
        view.duplicate_rule(dict(ROW))
        self.assertTrue(entered.wait(1))
        self.parent.current_id = 9
        release.set()
        self.settled(view)
        self.assertEqual(view._read_owner, 9)
        self.assertTrue(view.notice.isHidden())

    def test_queued_duplicate_owns_port_and_id_only_and_runs_after_close(self):
        view, service = self.view()
        service.duplicate.return_value = COPY
        jobs = []
        pool = QThreadPool.globalInstance()
        with patch("views.background.QThreadPool.globalInstance") as factory:
            factory.return_value.start.side_effect = jobs.append
            view.duplicate_rule(dict(ROW))
        self.assertEqual(set(jobs[0].operation.__code__.co_freevars), {"operation", "source_uuid"})
        view.close()
        self.assertTrue(view._rule_writer.running)
        pool.start(jobs[0])
        self.settled(view)
        service.duplicate.assert_called_once_with(SOURCE)
        service.list_automations.assert_not_called()

    def test_destroyed_page_drops_ui_delivery_not_the_accepted_duplicate(self):
        view, service = self.view()
        operation, entered, release, calls = self.delayed(COPY)
        service.duplicate.side_effect = operation
        completed = Mock()
        view._rule_write_completed = completed
        view.duplicate_rule(dict(ROW))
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
        service.list_automations.assert_not_called()

    def test_failed_reconciliation_after_confirmed_copy_never_claims_rollback(self):
        view, service = self.view()
        service.duplicate.return_value = COPY
        service.list_automations.side_effect = RuntimeError(PRIVATE)
        view.duplicate_rule(dict(ROW))
        self.settled(view)
        self.assertIn("Copia confirmada como pausada.", view.notice.text())
        self.assertIn("No se pudo actualizar", view.notice.text())
        self.assertNotIn("revert", view.notice.text())
        self.assertNotIn("SELECT", view.notice.text())
        service.duplicate.assert_called_once_with(SOURCE)

    def test_failed_render_after_copy_is_distinguished_from_write_result(self):
        view, service = self.view()
        service.duplicate.return_value = COPY
        service.list_automations.return_value = None
        view.duplicate_rule(dict(ROW))
        self.settled(view)
        self.assertEqual(view._read_status, "error")
        self.assertIn("Copia confirmada como pausada.", view.notice.text())
        self.assertIn("No se pudo actualizar", view.notice.text())

    def test_old_read_cannot_release_pending_write_or_publish_old_rows(self):
        view, service = self.view()
        read, read_entered, read_release, _ = self.delayed([dict(ROW)])
        service.list_automations.side_effect = lambda: read() if service.list_automations.call_count == 1 else [dict(ROW)]
        view.refresh_async()
        self.assertTrue(read_entered.wait(1))
        operation, entered, release, _ = self.delayed(COPY)
        service.duplicate.side_effect = operation
        view.duplicate_rule(dict(ROW))
        self.assertTrue(entered.wait(1))
        read_release.set()
        self.wait(lambda: not view._reader.running)
        self.assertTrue(view._rule_write_pending)
        self.assertFalse(view.refresh_button.isEnabled())
        self.assertEqual(view.rules, [])
        release.set()
        self.settled(view)
        self.assertEqual(service.list_automations.call_count, 2)

    def test_reconciliation_blocks_new_mutations_until_read_finishes(self):
        view, service = self.view()
        service.duplicate.return_value = COPY
        read, entered, release, _ = self.delayed([dict(ROW), dict(COPY)])
        service.list_automations.side_effect = read
        view.duplicate_rule(dict(ROW))
        self.wait(entered.is_set)
        self.assertFalse(view._rule_writer.running)
        self.assertTrue(view._rule_write_pending)
        view.duplicate_rule(dict(ROW))
        view.create_rule()
        view.toggle_rule(dict(ROW))
        service.duplicate.assert_called_once_with(SOURCE)
        service.create_automation.assert_not_called()
        service.set_enabled.assert_not_called()
        release.set()
        self.settled(view)
        self.assertEqual(view.notice.text(), "Copia confirmada como pausada.")

    def test_failed_dispatch_is_bounded_and_never_duplicates_or_retries(self):
        for raises in (False, True):
            with self.subTest(raises=raises):
                view, service = self.view()
                with patch.object(view._rule_writer, "start", return_value=False,
                                  side_effect=RuntimeError(PRIVATE) if raises else None):
                    view.duplicate_rule(dict(ROW))
                    self.settled(view)
                service.duplicate.assert_not_called()
                self.assertIn("confirmar", view.notice.text())
                self.assertNotIn("SELECT", view.notice.text())
                service.list_automations.assert_called_once_with()

    def test_pre_acceptance_identity_checks_prevent_service_call(self):
        for values in ([9], [7, 9], [7, 7, 9], RuntimeError(PRIVATE)):
            with self.subTest(values=type(values).__name__):
                view, service = self.view()
                self.parent.get_authenticated_user_id = Mock(side_effect=values)
                view.duplicate_rule(dict(ROW))
                service.duplicate.assert_not_called()
                self.assertFalse(view._rule_write_pending)
                self.assertIn("No se envió", view.notice.text())
                self.parent.get_authenticated_user_id = lambda: self.parent.current_id

    def test_hide_during_reconciliation_cannot_revive_old_notice(self):
        view, service = self.view()
        service.duplicate.return_value = COPY
        read, entered, release, _ = self.delayed([dict(ROW)])
        service.list_automations.side_effect = lambda: read() if service.list_automations.call_count == 1 else [dict(ROW)]
        view.duplicate_rule(dict(ROW))
        self.wait(entered.is_set)
        view.hide()
        view.show()
        self.assertTrue(view._rule_write_pending)
        release.set()
        self.settled(view)
        service.duplicate.assert_called_once_with(SOURCE)
        self.assertEqual(service.list_automations.call_count, 2)
        self.assertTrue(view.notice.isHidden())

    def test_real_domain_copy_keeps_creator_paused_and_unscheduled_on_post_commit_read_failure(self):
        connection = Mock()
        repository = AutomationRepository(connection_factory=lambda: connection)
        source = {**ROW, "actuator_id": 1, "nutrient_id": None, "amount_ml": None,
                  "duration_seconds": None, "created_by_user_id": 5,
                  "once_at_utc": None, "timezone_name": "UTC", "misfire_grace_seconds": 300,
                  "weekdays": []}
        with patch.object(repository, "get_rule", side_effect=[source, RuntimeError(PRIVATE)]) as read, \
             patch.object(repository, "_fetch_rule_by_uuid", return_value=source), \
             patch.object(repository, "_insert_rule", return_value=1) as insert, \
             patch.object(repository, "_insert_schedule", return_value=2) as schedule, \
             patch.object(repository, "_insert_weekdays") as weekdays, \
             patch.object(rule_errors, "log_event") as log:
            service = AutomationService(automation_repository=repository)
            confirmed, message = writes.duplicate_automation(service.duplicate, SOURCE)
        self.assertFalse(confirmed)
        self.assertIn("confirmar", message)
        self.assertFalse(insert.call_args.args[1]["is_enabled"])
        self.assertEqual(insert.call_args.args[1]["created_by_user_id"], 5)
        self.assertIsNone(schedule.call_args.args[2]["next_run_at"])
        self.assertEqual(read.call_count, 2)  # Source, then one post-commit copy READ.
        connection.start_transaction.assert_called_once_with()
        connection.commit.assert_called_once_with()
        connection.close.assert_called_once_with()
        weekdays.assert_called_once_with(connection.cursor.return_value, 2, [])
        self.assertNotIn("SELECT", repr(log.call_args_list))

    def test_reconciliation_dispatch_failure_is_bounded_and_releases_presentation_guard(self):
        view, service = self.view()
        service.duplicate.return_value = COPY
        with patch.object(view._reader, "start", side_effect=RuntimeError(PRIVATE)):
            view.duplicate_rule(dict(ROW))
            self.settled(view)
        service.duplicate.assert_called_once_with(SOURCE)
        self.assertIn("Copia confirmada como pausada.", view.notice.text())
        self.assertIn("No se pudo actualizar", view.notice.text())
        self.assertNotIn("SELECT", view.notice.text())


if __name__ == "__main__":
    unittest.main()
