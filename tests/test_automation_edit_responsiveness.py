"""Automation edits snapshot UI intent; domain still owns time and persistence."""
from dataclasses import FrozenInstanceError
from datetime import datetime, time, timezone
from decimal import Decimal
from threading import get_ident
import unittest
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, QThreadPool, QTimer, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QPushButton

from tests import test_rule_creation_responsiveness as creation
from tests import test_rule_write_responsiveness as fixture
from tests.test_visual_review import ACTUATORS
from models.repositories.automation_repository import AutomationRepository
from services.automation_service import AutomationService
from views import automation_view as automation, rule_writes as writes, rule_errors


NOW = datetime(2026, 10, 12, 7)
NEXT = datetime(2026, 10, 12, 8)


class AutomationEditResponsivenessTests(unittest.TestCase):
    setUpClass = classmethod(creation.RuleCreationResponsivenessTests.setUpClass.__func__)
    setUp = creation.RuleCreationResponsivenessTests.setUp
    tearDown = creation.RuleCreationResponsivenessTests.tearDown
    wait = fixture.RuleWriteResponsivenessTests.wait
    delayed = fixture.RuleWriteResponsivenessTests.delayed
    settled = fixture.RuleWriteResponsivenessTests.settled

    def view(self, enabled=False, *, real_editor=False):
        self.parent.current_id = 7
        rule = {**fixture.ROW, "version": 2, "created_by_user_id": 2, "is_enabled": enabled,
                "schedule_type": "weekdays", "weekdays": [1, 3], "time_of_day": time(8),
                "timezone_name": "UTC", "next_run_at": NEXT if enabled else None}
        definition = {**creation.DEFINITION, "name": "Editada", "enabled": enabled, "weekdays": [1, 3],
                      "nutrient_key": None, "duration_seconds": None, "amount_ml": None,
                      "once_at_utc": None, "misfire_grace_seconds": 300}
        service = Mock()
        service.list_automations.return_value = [rule]
        view = automation.AutomationView(self.parent, embed=True, service=service, defer_load=True)
        self.views.append(view)
        view.show()
        self.settled(view)
        service.list_automations.reset_mock()
        if not real_editor:
            self.stack.enter_context(patch.object(view, "_dialog_data", return_value=definition))
        return view, service, rule, definition

    @staticmethod
    def edited(rule):
        return {**rule, "version": rule["version"] + 1, "name": "Editada"}

    def test_real_edit_catalog_editor_save_preserves_state_calendar_and_keeps_qt_alive(self):
        for enabled in (False, True):
            view, service, rule, definition = self.view(enabled, real_editor=True)
            view.actuator_repository, view.nutrient_repository = Mock(), Mock()
            view.actuator_repository.list_actuators.return_value = ACTUATORS
            view.nutrient_repository.list_nutrients.return_value = []
            operation, entered, release, calls = self.delayed({**self.edited(rule), "is_enabled": int(enabled)})
            service.update_automation.side_effect = operation
            errors, attempts, deliveries = [], [], []
            original = view._rule_write_completed
            view._rule_write_completed = lambda *args: (deliveries.append((get_ident(), args[1])), original(*args))
            def fill():
                try:
                    dialog = self.app.activeModalWidget()
                    attempts.append(True)
                    if not isinstance(dialog, automation.AutomationDialog):
                        if len(attempts) > 100:
                            raise AssertionError("Editor did not open")
                        QTimer.singleShot(10, fill)
                        return
                    dialog.name.setText("Editada")
                    button = next(b for b in dialog.findChildren(QPushButton) if b.text() == "Guardar automatización")
                    QTest.mouseClick(button, Qt.LeftButton)
                except BaseException as error:
                    errors.append(error)
                    if self.app.activeModalWidget() is not None:
                        self.app.activeModalWidget().reject()
            QTimer.singleShot(0, fill)
            button = next(b for b in view.findChildren(QPushButton) if b.text() == "Editar")
            QTest.mouseClick(button, Qt.LeftButton)
            self.assertEqual(errors, [])
            self.assertTrue(entered.wait(1))
            ticks = []
            QTimer.singleShot(0, lambda: ticks.append(get_ident()))
            self.wait(lambda: bool(ticks))
            self.assertEqual(ticks, [get_ident()])
            self.assertEqual(view.refresh_button.text(), "Actualizando…")
            self.assertFalse(view.refresh_button.isEnabled())
            self.assertIn("automatización", view.notice.text())
            self.assertIsNone(view._active_rule_dialog)
            service.list_automations.assert_not_called()
            release.set()
            self.settled(view)
            expected = {**definition, "weekdays": (1, 3)}
            self.assertEqual(calls[0][:2], ((rule["rule_uuid"],), expected))
            self.assertNotEqual(calls[0][2], get_ident())
            self.assertEqual(deliveries, [(get_ident(), (True, writes.EDIT_UNCONFIRMED))])
            self.assertEqual(view.notice.text(), "Edición confirmada.")
            service.list_automations.assert_called_once_with()
            service.set_enabled.assert_not_called()

    def test_pool_snapshot_is_frozen_without_widget_or_late_actor_target_or_weekdays(self):
        view, service, rule, definition = self.view(True)
        expected = {**definition, "weekdays": (1, 3)}
        target = rule["rule_uuid"]
        jobs, pool = [], QThreadPool.globalInstance()
        service.update_automation.return_value = self.edited(rule)
        with patch("views.background.QThreadPool.globalInstance") as factory:
            factory.return_value.start.side_effect = jobs.append
            view.edit_rule(rule)
        operation = jobs[0].operation
        self.assertEqual(set(operation.__code__.co_freevars), {"operation", "snapshot"})
        cells = dict(zip(operation.__code__.co_freevars, (c.cell_contents for c in operation.__closure__)))
        snapshot = cells["snapshot"]
        self.assertFalse(hasattr(snapshot, "expected_version"))
        with self.assertRaises(FrozenInstanceError):
            snapshot.rule_uuid = fixture.COPIED
        self.assertNotIn("Editada", repr(snapshot))
        rule.update(rule_uuid=fixture.COPIED, is_enabled=False)
        definition["weekdays"].append(7)
        definition.update(name="Other", created_by_user_id=99, enabled=False)
        self.parent.current_id = 9
        view.close()
        pool.start(jobs[0])
        self.settled(view)
        service.update_automation.assert_called_once_with(target, **expected)
        service.list_automations.assert_not_called()

    def test_target_is_copied_before_modal_not_recaptured_after_acceptance(self):
        view, service, rule, definition = self.view(True)
        target = dict(rule)
        def dialog(opened):
            self.assertIsNot(opened, rule)
            rule.update(rule_uuid=fixture.COPIED, is_enabled=False)
            return definition
        view._dialog_data.side_effect = dialog
        service.update_automation.return_value = self.edited(target)
        view.edit_rule(rule)
        self.settled(view)
        service.update_automation.assert_called_once_with(target["rule_uuid"], **{**definition, "weekdays": (1, 3)})

    def test_invalid_target_non_plain_or_state_changing_definition_never_dispatches(self):
        for change, target in (({"name": self.parent}, {}), ({"weekdays": [self.parent]}, {}),
                               ({"enabled": False}, {}), ({}, {"rule_uuid": "private"}),
                               ({}, {"is_enabled": "1"})):
            view, service, rule, definition = self.view(True)
            rule.update(target)
            definition.update(change)
            with patch.object(automation, "exec_message_box") as message:
                view.edit_rule(rule)
                self.settled(view)
            service.update_automation.assert_not_called()
            self.assertNotIn("Unsupported", repr(message.call_args_list))

    def test_ambiguous_result_state_uuid_version_and_schedule_never_confirm_or_retry(self):
        view, service, rule, _ = self.view(True)
        for result in (None, True, {}, {**rule, "version": 0}, {**rule, "version": True},
                       {**rule, "version": "3"}, {**rule, "rule_uuid": fixture.COPIED},
                       {**rule, "is_enabled": False}, {**rule, "is_enabled": "1"},
                       {**rule, "next_run_at": None}, {**rule, "next_run_at": "private"},
                       {**rule, "next_run_at": NEXT.replace(tzinfo=timezone.utc)},
                       RuntimeError(fixture.PRIVATE), ValueError(fixture.PRIVATE)):
            service.update_automation.reset_mock()
            service.update_automation.side_effect = result if isinstance(result, Exception) else None
            service.update_automation.return_value = result
            with patch.object(rule_errors, "log_event") as log:
                view.edit_rule(rule)
                self.settled(view)
            service.update_automation.assert_called_once()
            self.assertIn("confirmar", view.notice.text())
            self.assertNotIn("revert", view.notice.text())
            self.assertNotIn("SELECT", view.notice.text() + repr(log.call_args_list))
            self.assertNotIn("private@example", view.notice.text() + repr(log.call_args_list))
            for call in log.call_args_list:
                self.assertEqual(call.kwargs["component"], "automation")

    def test_paused_result_requires_explicit_none_schedule_and_no_optimistic_version_is_claimed(self):
        view, service, rule, definition = self.view()
        for result in ({**rule, "next_run_at": NEXT},
                       {key: value for key, value in rule.items() if key != "next_run_at"}):
            service.update_automation.return_value = result
            view.edit_rule(rule)
            self.settled(view)
            self.assertIn("confirmar", view.notice.text())
        service.update_automation.reset_mock()
        service.update_automation.return_value = {**rule, "version": 12}
        view.edit_rule(rule)
        self.settled(view)
        self.assertEqual(view.notice.text(), "Edición confirmada.")
        service.update_automation.assert_called_once_with(rule["rule_uuid"], **{**definition, "weekdays": (1, 3)})

    def test_domain_validation_keeps_automation_public_messages(self):
        for text in ("El calendario once ya venció.", "El actuador no existe o está inactivo."):
            view, service, rule, _ = self.view()
            service.update_automation.side_effect = ValueError(text)
            view.edit_rule(rule)
            self.settled(view)
            self.assertEqual(view.notice.text(), text)
            service.update_automation.assert_called_once()

    def test_edit_blocks_create_duplicate_other_mutations_history_and_refresh(self):
        view, service, rule, _ = self.view()
        operation, entered, release, _ = self.delayed(self.edited(rule))
        service.update_automation.side_effect = operation
        view.edit_rule(rule)
        self.assertTrue(entered.wait(1))
        for _ in range(3):
            view.edit_rule(rule)
            view.create_rule()
            view.duplicate_rule(rule)
            view.toggle_rule(rule)
            view.delete_rule(rule)
            view.show_history(rule)
            view.refresh()
            view._rule_read_finished()
        for name in ("create_automation", "duplicate", "set_enabled", "delete", "list_automations", "list_executions"):
            getattr(service, name).assert_not_called()
        self.assertTrue(view._rule_write_pending)
        release.set()
        self.settled(view)
        service.update_automation.assert_called_once()
        service.list_automations.assert_called_once_with()

    def test_hide_show_same_or_changed_actor_keeps_slot_without_old_notice(self):
        for owner in (7, 9):
            view, service, rule, _ = self.view()
            operation, entered, release, _ = self.delayed(self.edited(rule))
            service.update_automation.side_effect = operation
            view.edit_rule(rule)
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

    def test_actor_change_without_hide_discards_old_confirmation(self):
        view, service, rule, _ = self.view()
        operation, entered, release, _ = self.delayed(self.edited(rule))
        service.update_automation.side_effect = operation
        view.edit_rule(rule)
        self.assertTrue(entered.wait(1))
        self.parent.current_id = 9
        release.set()
        self.settled(view)
        self.assertEqual(view._read_owner, 9)
        self.assertTrue(view.notice.isHidden())

    def test_destroying_page_drops_delivery_not_accepted_write(self):
        view, service, rule, _ = self.view()
        operation, entered, release, calls = self.delayed(self.edited(rule))
        service.update_automation.side_effect = operation
        completed = view._rule_write_completed = Mock()
        view.edit_rule(rule)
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

    def test_stale_read_cannot_release_edit_or_render_old_rows(self):
        view, service, rule, _ = self.view()
        read, entered, release, _ = self.delayed([rule])
        service.list_automations.side_effect = lambda: read() if service.list_automations.call_count == 1 else [self.edited(rule)]
        view.refresh_async()
        self.assertTrue(entered.wait(1))
        operation, write_entered, write_release, _ = self.delayed(self.edited(rule))
        service.update_automation.side_effect = operation
        view.edit_rule(rule)
        self.assertTrue(write_entered.wait(1))
        release.set()
        self.wait(lambda: not view._reader.running)
        self.assertTrue(view._rule_write_pending)
        self.assertEqual(view.rules, [])
        write_release.set()
        self.settled(view)
        self.assertEqual(service.list_automations.call_count, 2)

    def test_read_or_render_failure_after_confirmed_edit_never_repeats_write(self):
        for error in (RuntimeError(fixture.PRIVATE), None):
            view, service, rule, _ = self.view()
            service.update_automation.return_value = self.edited(rule)
            service.list_automations.side_effect = error
            service.list_automations.return_value = None
            view.edit_rule(rule)
            self.settled(view)
            service.update_automation.assert_called_once()
            self.assertIn("Edición confirmada.", view.notice.text())
            self.assertIn("No se pudo actualizar", view.notice.text())

    def test_dispatch_failures_and_rejection_are_bounded_without_replay(self):
        for writer, reject in ((True, False), (True, True), (False, False)):
            view, service, rule, _ = self.view()
            service.update_automation.return_value = self.edited(rule)
            dispatch = view._rule_writer if writer else view._reader
            with patch.object(dispatch, "start", return_value=False,
                              side_effect=None if reject else RuntimeError(fixture.PRIVATE)):
                view.edit_rule(rule)
                self.settled(view)
            self.assertEqual(service.update_automation.call_count, 0 if writer else 1)
            self.assertIn("confirmar" if writer else "Edición confirmada.", view.notice.text())
            self.assertNotIn("SELECT", view.notice.text())

    def test_identity_checks_before_after_editor_and_at_dispatch_prevent_write(self):
        for values in ([9], [7, 9], [7, 7, 9], RuntimeError(fixture.PRIVATE)):
            view, service, rule, _ = self.view()
            self.parent.get_authenticated_user_id = Mock(side_effect=values)
            view.edit_rule(rule)
            service.update_automation.assert_not_called()
            self.assertFalse(view._rule_write_pending)
            self.assertIn("No se envió", view.notice.text())
            self.parent.get_authenticated_user_id = lambda: self.parent.current_id

    def test_real_service_keeps_all_schedules_and_uses_processing_time(self):
        for enabled in (False, True):
            for schedule in ("once", "daily", "weekdays"):
                repository, actuators = Mock(), Mock()
                actuators.get_by_key.return_value = {"actuator_id": 1, "actuator_type": "fan"}
                definition = {**creation.DEFINITION, "enabled": enabled, "schedule_type": schedule,
                              "once_at_utc": NEXT if schedule == "once" else None,
                              "weekdays": [1, 3] if schedule == "weekdays" else [],
                              "time_of_day": None if schedule == "once" else time(8),
                              "timezone_name": None if schedule == "once" else "UTC"}
                rule = {**fixture.ROW, "is_enabled": enabled}
                repository.update_rule.return_value = {**rule, "version": 5, "next_run_at": NEXT if enabled else None}
                service = AutomationService(automation_repository=repository, actuator_repository=actuators)
                with patch.object(service, "_utc_now_naive", return_value=NOW) as clock:
                    result = writes.edit_automation(service.update_automation, writes.AutomationEditSnapshot.capture(rule, definition))
                self.assertTrue(result[0])
                clock.assert_called_once_with()
                args = repository.update_rule.call_args.args
                self.assertEqual(args[0], rule["rule_uuid"])
                self.assertIs(args[1]["is_enabled"], enabled)
                self.assertEqual(args[1]["created_by_user_id"], 7)
                self.assertEqual(args[2]["schedule_type"], schedule)
                self.assertEqual(args[2]["next_run_at"], NEXT if enabled else None)
                self.assertEqual(args[3], [1, 3] if schedule == "weekdays" else [])
                self.assertEqual(repository.update_rule.call_args.kwargs, {})

    def test_real_repository_keeps_creator_transaction_calendar_days_then_read_can_fail(self):
        for enabled in (False, True):
            connection, actuators = Mock(), Mock()
            repository = AutomationRepository(connection_factory=lambda: connection)
            actuators.get_by_key.return_value = {"actuator_id": 1, "actuator_type": "fan"}
            service = AutomationService(automation_repository=repository, actuator_repository=actuators)
            rule = {**fixture.ROW, "is_enabled": enabled}
            definition = {**creation.DEFINITION, "enabled": enabled}
            current = {"automation_rule_id": 12, "automation_schedule_id": 13, "version": 9, "created_by_user_id": 2}
            with patch.object(repository, "_fetch_rule_by_uuid", return_value=current) as fetch, \
                 patch.object(repository, "_insert_weekdays") as days, \
                 patch.object(repository, "get_rule", side_effect=RuntimeError(fixture.PRIVATE)), \
                 patch.object(service, "_utc_now_naive", return_value=NOW), \
                 patch.object(rule_errors, "log_event") as log:
                result = writes.edit_automation(service.update_automation, writes.AutomationEditSnapshot.capture(rule, definition))
            self.assertFalse(result[0])
            cursor = connection.cursor.return_value
            fetch.assert_called_once_with(cursor, rule["rule_uuid"], include_deleted=False, for_update=True)
            first, schedule, delete = cursor.execute.call_args_list
            self.assertIn("version = version + 1", first.args[0])
            self.assertNotIn("created_by_user_id", first.args[0])
            self.assertEqual(first.args[1][-2:], (int(enabled), 12))
            self.assertEqual(schedule.args[1][4], NEXT if enabled else None)
            self.assertEqual(schedule.args[1][-1], 13)
            self.assertIn("DELETE FROM automation_schedule_weekdays", delete.args[0])
            days.assert_called_once_with(cursor, 13, [1, 3])
            connection.commit.assert_called_once_with()
            connection.rollback.assert_not_called()
            connection.close.assert_called_once_with()
            self.assertNotIn("SELECT", repr(log.call_args_list))

    def test_real_domain_preserves_run_for_and_nutrient_dose_definitions_without_hardware(self):
        for action in ("run_for", "nutrient_dose"):
            repository, actuators, nutrients = Mock(), Mock(), Mock()
            actuators.get_by_key.return_value = {"actuator_id": 1, "actuator_type": "fan"}
            nutrients.list_nutrients.return_value = [{"nutrient_key": "flora_grow", "actuator_key": "flora_grow_pump",
                                                     "dosing_actuator_id": 2, "nutrient_id": 3}]
            rule = {**fixture.ROW, "is_enabled": False}
            repository.update_rule.return_value = {**rule, "version": 3}
            definition = {**creation.DEFINITION, "action_key": action, "target_state": None}
            if action == "run_for":
                definition["duration_seconds"] = 120
            else:
                definition.update(actuator_key=None, nutrient_key="flora_grow", amount_ml=Decimal("8.321"))
            service = AutomationService(repository, actuators, nutrients)
            result = writes.edit_automation(service.update_automation, writes.AutomationEditSnapshot.capture(rule, definition))
            self.assertTrue(result[0])
            normalized = repository.update_rule.call_args.args[1]
            self.assertEqual(normalized["action_key"], action)
            self.assertEqual(normalized["duration_seconds"], 120 if action == "run_for" else None)
            self.assertEqual(normalized["amount_ml"], Decimal("8.321") if action == "nutrient_dose" else None)

    def test_cancelled_editor_never_edits_and_rereads_once(self):
        view, service, rule, _ = self.view()
        view._dialog_data.return_value = None
        view.edit_rule(rule)
        self.settled(view)
        service.update_automation.assert_not_called()
        service.list_automations.assert_called_once_with()

    def test_standalone_keeps_synchronous_service_contract_without_version_argument(self):
        service = Mock()
        service.list_automations.return_value = [dict(fixture.ROW)]
        view = automation.AutomationView(self.parent, embed=True, service=service, defer_load=False)
        self.views.append(view)
        with patch.object(view, "_dialog_data", return_value=dict(creation.DEFINITION)), \
             patch.object(view._rule_writer, "start") as dispatch:
            view.edit_rule(dict(fixture.ROW))
        service.update_automation.assert_called_once_with(fixture.SOURCE, **creation.DEFINITION)
        dispatch.assert_not_called()

    def test_reconciliation_keeps_mutations_blocked_and_hide_discards_old_notice(self):
        view, service, rule, _ = self.view()
        service.update_automation.return_value = self.edited(rule)
        read, entered, release, _ = self.delayed([self.edited(rule)])
        service.list_automations.side_effect = lambda: read() if service.list_automations.call_count == 1 else [self.edited(rule)]
        view.edit_rule(rule)
        self.wait(entered.is_set)
        self.assertTrue(view._rule_write_pending)
        view.edit_rule(rule)
        service.update_automation.assert_called_once()
        view.hide()
        view.show()
        release.set()
        self.settled(view)
        self.assertTrue(view.notice.isHidden())


if __name__ == "__main__":
    unittest.main()
