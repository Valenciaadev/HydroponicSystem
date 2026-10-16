"""Paused Automation creation captures plain definitions before dispatch."""
from contextlib import ExitStack
from dataclasses import FrozenInstanceError
from datetime import datetime, time
from decimal import Decimal
from threading import get_ident
import unittest
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, QThreadPool, QTimer, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QPushButton

from tests import test_rule_write_responsiveness as fixture
from tests.test_visual_review import ACTUATORS
from views import automation_view as automation, rule_writes as writes, rule_errors
from services.automation_service import AutomationService
from models.repositories.automation_repository import AutomationRepository


DEFINITION = dict(name="Nueva", actuator_key="fan", action_key="set_state", target_state=1,
                  schedule_type="weekdays", time_of_day=time(8), timezone_name="UTC",
                  weekdays=[1, 3], created_by_user_id=7, enabled=False)
CREATED = {**fixture.COPY, "created_by_user_id": 7}


class RuleCreationResponsivenessTests(unittest.TestCase):
    setUpClass = classmethod(fixture.RuleWriteResponsivenessTests.setUpClass.__func__)
    wait = fixture.RuleWriteResponsivenessTests.wait
    delayed = fixture.RuleWriteResponsivenessTests.delayed
    settled = fixture.RuleWriteResponsivenessTests.settled

    def setUp(self):
        fixture.RuleWriteResponsivenessTests.setUp(self)
        self.stack = ExitStack()

    def tearDown(self):
        try:
            fixture.RuleWriteResponsivenessTests.tearDown(self)
        finally:
            self.stack.close()

    def view(self, *, real_editor=False):
        view, service = fixture.RuleWriteResponsivenessTests.view(self)
        definition = {**DEFINITION, "weekdays": [1, 3]}
        if not real_editor:
            self.stack.enter_context(patch.object(view, "_dialog_data", return_value=definition))
        return view, service, definition

    def test_real_new_button_catalogs_and_editor_capture_creator_and_paused_definition(self):
        view, service, _ = self.view(real_editor=True)
        view.actuator_repository = Mock()
        view.actuator_repository.list_actuators.return_value = ACTUATORS
        view.nutrient_repository = Mock()
        view.nutrient_repository.list_nutrients.return_value = []
        operation, entered, release, calls = self.delayed(CREATED)
        service.create_automation.side_effect = operation
        deliveries, callback_errors = [], []
        original = view._rule_write_completed
        view._rule_write_completed = lambda *args: (deliveries.append((get_ident(), args[1])), original(*args))
        attempts = []
        def fill_editor():
            try:
                dialog = self.app.activeModalWidget()
                attempts.append(True)
                if not isinstance(dialog, automation.AutomationDialog):
                    if len(attempts) > 100:
                        raise AssertionError("Editor did not open")
                    QTimer.singleShot(10, fill_editor)
                    return
                dialog.name.setText("Nueva")
                dialog.action.setCurrentIndex(dialog.action.findData("set_state"))
                dialog.actuator.setCurrentIndex(dialog.actuator.findData("fan"))
                dialog.schedule_type.setCurrentIndex(dialog.schedule_type.findData("weekdays"))
                for day, checkbox in dialog.weekday_checks.items():
                    checkbox.setChecked(day in (1, 3))
                button = next(b for b in dialog.findChildren(QPushButton) if b.text() == "Guardar automatización")
                QTest.mouseClick(button, Qt.LeftButton)
            except BaseException as error:
                callback_errors.append(error)
                if self.app.activeModalWidget() is not None:
                    self.app.activeModalWidget().reject()
        QTimer.singleShot(0, fill_editor)
        button = next(b for b in view.findChildren(QPushButton) if b.text() == "Nueva automatización")
        QTest.mouseClick(button, Qt.LeftButton)
        self.assertEqual(callback_errors, [])
        self.assertTrue(entered.wait(1))
        ticks = []
        QTimer.singleShot(0, lambda: ticks.append(get_ident()))
        self.wait(lambda: bool(ticks))
        self.assertEqual(ticks, [get_ident()])
        self.assertFalse(view.refresh_button.isEnabled())
        self.assertEqual(view.refresh_button.text(), "Creando…")
        self.assertIsNone(view._active_rule_dialog)
        service.list_automations.assert_not_called()
        release.set()
        self.settled(view)
        self.assertNotEqual(calls[0][2], get_ident())
        self.assertEqual(calls[0][1]["created_by_user_id"], 7)
        self.assertIs(calls[0][1]["enabled"], False)
        self.assertEqual(calls[0][1]["weekdays"], (1, 3))
        self.assertEqual(deliveries, [(get_ident(), (True, writes.CREATE_UNCONFIRMED))])
        self.assertEqual(view.notice.text(), "Creación confirmada como pausada.")
        service.list_automations.assert_called_once_with()
        service.set_enabled.assert_not_called()

    def test_mutable_definition_and_weekdays_cannot_change_dispatched_snapshot(self):
        view, service, definition = self.view()
        operation, entered, release, calls = self.delayed(CREATED)
        service.create_automation.side_effect = operation
        view.create_rule()
        self.assertTrue(entered.wait(1))
        definition.update(name="Changed", created_by_user_id=99, enabled=True)
        definition["weekdays"].append(7)
        release.set()
        self.settled(view)
        self.assertEqual(calls[0][1], {**DEFINITION, "weekdays": (1, 3)})

    def test_non_plain_values_and_unexpected_enabled_definition_never_dispatch(self):
        for invalid in ({"enabled": True}, {"name": self.parent}, {"weekdays": [self.parent]}):
            view, service, definition = self.view()
            definition.update(invalid)
            with patch.object(automation, "exec_message_box") as message:
                view.create_rule()
                self.settled(view)
            service.create_automation.assert_not_called()
            service.set_enabled.assert_not_called()
            self.assertFalse(view._rule_write_pending)
            self.assertNotIn("Unsupported", repr(message.call_args_list))

    def test_unexpected_rows_or_private_errors_are_ambiguous_not_retried(self):
        for result in (None, False, True, {}, {**CREATED, "rule_uuid": "private"},
                       {**CREATED, "is_enabled": 1}, {**CREATED, "is_enabled": "0"},
                       {**CREATED, "next_run_at": datetime(2027, 1, 1)},
                       RuntimeError(fixture.PRIVATE), ValueError(fixture.PRIVATE)):
            view, service, _ = self.view()
            service.create_automation.side_effect = result if isinstance(result, Exception) else None
            service.create_automation.return_value = result
            with patch.object(rule_errors, "log_event") as log:
                view.create_rule()
                self.settled(view)
            service.create_automation.assert_called_once()
            self.assertIn("confirmar", view.notice.text())
            self.assertNotIn("revert", view.notice.text())
            for private in ("SELECT", "private@example.invalid", "synthetic-private"):
                self.assertNotIn(private, view.notice.text() + repr(log.call_args_list))

    def test_fixed_domain_validation_keeps_public_message(self):
        view, service, _ = self.view()
        service.create_automation.side_effect = ValueError("El nombre es obligatorio.")
        view.create_rule()
        self.settled(view)
        self.assertEqual(view.notice.text(), "El nombre es obligatorio.")

    def test_all_other_mutations_history_and_refresh_share_the_pending_guard(self):
        view, service, _ = self.view()
        operation, entered, release, calls = self.delayed(CREATED)
        service.create_automation.side_effect = operation
        view.create_rule()
        self.assertTrue(entered.wait(1))
        for _ in range(3):
            view.create_rule()
            view.edit_rule(dict(fixture.ROW))
            view.toggle_rule(dict(fixture.ROW))
            view.delete_rule(dict(fixture.ROW))
            view.duplicate_rule(dict(fixture.ROW))
            view.show_history()
            view.refresh()
            view._rule_read_finished()
        for name in ("update_automation", "set_enabled", "delete", "duplicate", "list_history", "list_automations"):
            getattr(service, name).assert_not_called()
        self.assertTrue(view._rule_write_pending)
        release.set()
        self.settled(view)
        self.assertEqual(len(calls), 1)
        service.list_automations.assert_called_once_with()

    def test_hide_show_same_or_new_actor_retains_slot_without_old_notice(self):
        for owner in (7, 9):
            view, service, _ = self.view()
            operation, entered, release, _ = self.delayed(CREATED)
            service.create_automation.side_effect = operation
            view.create_rule()
            self.assertTrue(entered.wait(1))
            view.hide()
            self.parent.current_id = owner
            view.show()
            self.assertTrue(view._rule_write_pending)
            service.list_automations.assert_not_called()
            release.set()
            self.settled(view)
            self.assertEqual(view._read_owner, owner)
            self.assertTrue(view.notice.isHidden())

    def test_actor_change_without_hide_discards_notice_then_reads_current_owner(self):
        view, service, _ = self.view()
        operation, entered, release, _ = self.delayed(CREATED)
        service.create_automation.side_effect = operation
        view.create_rule()
        self.assertTrue(entered.wait(1))
        self.parent.current_id = 9
        release.set()
        self.settled(view)
        self.assertEqual(view._read_owner, 9)
        self.assertTrue(view.notice.isHidden())

    def test_queued_creation_has_only_port_frozen_snapshot_and_survives_close(self):
        view, service, _ = self.view()
        service.create_automation.return_value = CREATED
        jobs, pool = [], QThreadPool.globalInstance()
        with patch("views.background.QThreadPool.globalInstance") as factory:
            factory.return_value.start.side_effect = jobs.append
            view.create_rule()
        operation = jobs[0].operation
        self.assertEqual(set(operation.__code__.co_freevars), {"operation", "snapshot"})
        captured = dict(zip(operation.__code__.co_freevars, (cell.cell_contents for cell in operation.__closure__)))
        snapshot = captured["snapshot"]
        self.assertIsInstance(snapshot, writes.AutomationCreateSnapshot)
        with self.assertRaises(FrozenInstanceError):
            snapshot.fields = ()
        self.assertEqual(dict(snapshot.fields)["weekdays"], (1, 3))
        view.close()
        pool.start(jobs[0])
        self.settled(view)
        service.create_automation.assert_called_once()
        service.list_automations.assert_not_called()

    def test_destroyed_page_drops_delivery_not_accepted_creation(self):
        view, service, _ = self.view()
        operation, entered, release, calls = self.delayed(CREATED)
        service.create_automation.side_effect = operation
        completed = view._rule_write_completed = Mock()
        view.create_rule()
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

    def test_read_or_render_failure_after_confirmed_creation_never_claims_rollback(self):
        for error in (RuntimeError(fixture.PRIVATE), None):
            view, service, _ = self.view()
            service.create_automation.return_value = CREATED
            service.list_automations.side_effect = error
            service.list_automations.return_value = None
            view.create_rule()
            self.settled(view)
            self.assertIn("Creación confirmada como pausada.", view.notice.text())
            self.assertIn("No se pudo actualizar", view.notice.text())
            self.assertNotIn("revert", view.notice.text())
            self.assertNotIn("SELECT", view.notice.text())
            service.create_automation.assert_called_once()

    def test_old_read_cannot_release_write_or_publish_stale_rows(self):
        view, service, _ = self.view()
        read, read_entered, read_release, _ = self.delayed([dict(fixture.ROW)])
        service.list_automations.side_effect = lambda: read() if service.list_automations.call_count == 1 else [dict(CREATED)]
        view.refresh_async()
        self.assertTrue(read_entered.wait(1))
        operation, entered, release, _ = self.delayed(CREATED)
        service.create_automation.side_effect = operation
        view.create_rule()
        self.assertTrue(entered.wait(1))
        read_release.set()
        self.wait(lambda: not view._reader.running)
        self.assertTrue(view._rule_write_pending)
        self.assertFalse(view.refresh_button.isEnabled())
        self.assertEqual(view.rules, [])
        release.set()
        self.settled(view)
        self.assertEqual(service.list_automations.call_count, 2)

    def test_reconciliation_keeps_all_mutations_blocked(self):
        view, service, _ = self.view()
        service.create_automation.return_value = CREATED
        read, entered, release, _ = self.delayed([dict(CREATED)])
        service.list_automations.side_effect = read
        view.create_rule()
        self.wait(entered.is_set)
        self.assertTrue(view._rule_write_pending)
        self.assertFalse(view._rule_writer.running)
        view.create_rule()
        view.duplicate_rule(dict(fixture.ROW))
        service.create_automation.assert_called_once()
        service.duplicate.assert_not_called()
        release.set()
        self.settled(view)

    def test_dispatch_failure_or_rejection_never_calls_create(self):
        for raises in (False, True):
            view, service, _ = self.view()
            with patch.object(view._rule_writer, "start", return_value=False,
                              side_effect=RuntimeError(fixture.PRIVATE) if raises else None):
                view.create_rule()
                self.settled(view)
            service.create_automation.assert_not_called()
            self.assertIn("confirmar", view.notice.text())
            self.assertNotIn("SELECT", view.notice.text())

    def test_identity_checks_before_and_after_definition_and_dispatch_prevent_write(self):
        for values in ([9], [7, 9], [7, 7, 9], RuntimeError(fixture.PRIVATE)):
            view, service, _ = self.view()
            self.parent.get_authenticated_user_id = Mock(side_effect=values)
            view.create_rule()
            service.create_automation.assert_not_called()
            self.assertFalse(view._rule_write_pending)
            self.assertIn("No se envió", view.notice.text())
            self.parent.get_authenticated_user_id = lambda: self.parent.current_id

    def test_real_domain_creation_keeps_actor_paused_and_unscheduled_on_post_commit_failure(self):
        connection = Mock()
        repository = AutomationRepository(connection_factory=lambda: connection)
        actuators = Mock()
        actuators.get_by_key.return_value = {"actuator_id": 1, "actuator_type": "fan"}
        with patch.object(repository, "_insert_rule", return_value=1) as insert, \
             patch.object(repository, "_insert_schedule", return_value=2) as schedule, \
             patch.object(repository, "_insert_weekdays") as weekdays, \
             patch.object(repository, "get_rule", side_effect=RuntimeError(fixture.PRIVATE)) as read, \
             patch.object(rule_errors, "log_event") as log:
            service = AutomationService(automation_repository=repository, actuator_repository=actuators)
            result = writes.create_automation(service.create_automation, writes.AutomationCreateSnapshot.capture(DEFINITION))
        self.assertFalse(result[0])
        self.assertIs(insert.call_args.args[1]["is_enabled"], False)
        self.assertEqual(insert.call_args.args[1]["created_by_user_id"], 7)
        self.assertIsNone(schedule.call_args.args[2]["next_run_at"])
        connection.start_transaction.assert_called_once_with()
        connection.commit.assert_called_once_with()
        connection.close.assert_called_once_with()
        read.assert_called_once()
        weekdays.assert_called_once_with(connection.cursor.return_value, 2, [1, 3])
        self.assertNotIn("SELECT", repr(log.call_args_list))

    def test_hide_during_reconciliation_discards_old_notice(self):
        view, service, _ = self.view()
        service.create_automation.return_value = CREATED
        read, entered, release, _ = self.delayed([dict(CREATED)])
        service.list_automations.side_effect = lambda: read() if service.list_automations.call_count == 1 else [dict(CREATED)]
        view.create_rule()
        self.wait(entered.is_set)
        view.hide()
        view.show()
        self.assertTrue(view._rule_write_pending)
        release.set()
        self.settled(view)
        service.create_automation.assert_called_once()
        self.assertEqual(service.list_automations.call_count, 2)
        self.assertTrue(view.notice.isHidden())

    def test_cancelled_editor_never_creates_and_rereads_only_once(self):
        view, service, _ = self.view()
        view._dialog_data.return_value = None
        view.create_rule()
        self.settled(view)
        service.create_automation.assert_not_called()
        service.list_automations.assert_called_once_with()
        self.assertTrue(view.notice.isHidden())

    def test_reconciliation_dispatch_failure_does_not_repeat_confirmed_create(self):
        view, service, _ = self.view()
        service.create_automation.return_value = CREATED
        with patch.object(view._reader, "start", side_effect=RuntimeError(fixture.PRIVATE)):
            view.create_rule()
            self.settled(view)
        service.create_automation.assert_called_once()
        self.assertIn("Creación confirmada como pausada.", view.notice.text())
        self.assertIn("No se pudo actualizar", view.notice.text())


if __name__ == "__main__":
    unittest.main()
