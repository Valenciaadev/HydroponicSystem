"""Versioned Smart Rule edits retain state/identity without blocking Qt."""
from dataclasses import FrozenInstanceError
from threading import get_ident
import unittest
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, QThreadPool, QTimer, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QPushButton

from tests import test_smart_rule_creation_responsiveness as creation
from tests import test_rule_write_responsiveness as fixture
from tests.test_smart_rule_view import _rule, SENSORS, ACTUATORS
from models.repositories.smart_rule_repository import SmartRuleRepository, SmartRuleConflictError, SmartRuleNotFoundError
from services.smart_rule_service import SmartRuleService
from views import smart_rule_view as smart, rule_writes as writes, rule_errors


class SmartRuleEditResponsivenessTests(unittest.TestCase):
    setUpClass = classmethod(creation.SmartRuleCreationResponsivenessTests.setUpClass.__func__)
    setUp = creation.SmartRuleCreationResponsivenessTests.setUp
    tearDown = creation.SmartRuleCreationResponsivenessTests.tearDown
    wait = fixture.RuleWriteResponsivenessTests.wait
    delayed = fixture.RuleWriteResponsivenessTests.delayed
    settled = fixture.RuleWriteResponsivenessTests.settled

    def view(self, enabled=False, *, real_editor=False):
        self.parent.current_id = 7
        rule = _rule(is_enabled=enabled, created_by_user_id=2)
        definition = {**creation.DEFINITION, "name": "Editada", "is_enabled": enabled}
        service = Mock()
        service.list_rules.return_value = [rule]
        view = smart.SmartRuleView(self.parent, embed=True, service=service, defer_load=True)
        self.views.append(view)
        view.show()
        self.settled(view)
        service.list_rules.reset_mock()
        if not real_editor:
            self.stack.enter_context(patch.object(view, "_dialog_data", return_value=definition))
        return view, service, rule, definition

    @staticmethod
    def edited(rule):
        return {**rule, "version": rule["version"] + 1, "name": "Editada"}

    def test_real_edit_catalog_editor_save_preserves_active_or_paused_and_keeps_qt_alive(self):
        for enabled in (False, True):
            view, service, rule, definition = self.view(enabled, real_editor=True)
            view.sensor_repository, view.actuator_repository = Mock(), Mock()
            view.sensor_repository.list_sensors.return_value = SENSORS
            view.actuator_repository.list_actuators.return_value = ACTUATORS
            operation, entered, release, calls = self.delayed({**self.edited(rule), "is_enabled": int(enabled)})
            service.update_rule.side_effect = operation
            errors, attempts, deliveries = [], [], []
            original = view._rule_write_completed
            view._rule_write_completed = lambda *args: (deliveries.append((get_ident(), args[1])), original(*args))
            def fill():
                try:
                    dialog = self.app.activeModalWidget()
                    attempts.append(True)
                    if not isinstance(dialog, smart.SmartRuleDialog):
                        if len(attempts) > 100:
                            raise AssertionError("Editor did not open")
                        QTimer.singleShot(10, fill)
                        return
                    dialog.name.setText("Editada")
                    dialog.hysteresis.setValue(0.5)
                    button = next(b for b in dialog.findChildren(QPushButton) if b.text() == "Guardar regla")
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
            self.assertIn("regla inteligente", view.notice.text())
            self.assertIsNone(view._active_rule_dialog)
            service.list_rules.assert_not_called()
            release.set()
            self.settled(view)
            self.assertEqual(calls[0][:2], ((rule["rule_uuid"],), {"expected_version": 2, **definition}))
            self.assertNotEqual(calls[0][2], get_ident())
            self.assertEqual(deliveries, [(get_ident(), (True, writes.EDIT_UNCONFIRMED))])
            self.assertEqual(view.notice.text(), "Edición confirmada.")
            service.list_rules.assert_called_once_with()
            service.set_enabled.assert_not_called()

    def test_queued_snapshot_is_frozen_and_has_no_widget_or_late_actor_target_version(self):
        view, service, rule, definition = self.view(True)
        expected = dict(definition)
        target = dict(rule)
        jobs, pool = [], QThreadPool.globalInstance()
        service.update_rule.return_value = self.edited(rule)
        with patch("views.background.QThreadPool.globalInstance") as factory:
            factory.return_value.start.side_effect = jobs.append
            view.edit_rule(rule)
        operation = jobs[0].operation
        self.assertEqual(set(operation.__code__.co_freevars), {"operation", "snapshot"})
        cells = dict(zip(operation.__code__.co_freevars, (c.cell_contents for c in operation.__closure__)))
        snapshot = cells["snapshot"]
        with self.assertRaises(FrozenInstanceError):
            snapshot.expected_version = 99
        self.assertNotIn("Editada", repr(snapshot))
        rule.update(rule_uuid=fixture.COPIED, version=99, is_enabled=False)
        definition.update(name="Other", created_by_user_id=99, is_enabled=False)
        self.parent.current_id = 9
        view.close()
        pool.start(jobs[0])
        self.settled(view)
        service.update_rule.assert_called_once_with(target["rule_uuid"], expected_version=2, **expected)
        service.list_rules.assert_not_called()

    def test_target_is_copied_before_modal_not_recaptured_after_acceptance(self):
        view, service, rule, definition = self.view(True)
        target = dict(rule)
        def dialog(opened):
            self.assertIsNot(opened, rule)
            rule.update(rule_uuid=fixture.COPIED, version=99, is_enabled=False)
            return definition
        view._dialog_data.side_effect = dialog
        service.update_rule.return_value = self.edited(target)
        view.edit_rule(rule)
        self.settled(view)
        service.update_rule.assert_called_once_with(target["rule_uuid"], expected_version=2, **definition)

    def test_invalid_target_non_plain_or_state_changing_definition_never_dispatches(self):
        for change, target in (({"name": self.parent}, {}), ({"is_enabled": False}, {}),
                               ({}, {"version": True}), ({}, {"rule_uuid": "private"}),
                               ({}, {"is_enabled": "1"})):
            view, service, rule, definition = self.view(True)
            rule.update(target)
            definition.update(change)
            with patch.object(smart, "exec_message_box") as message:
                view.edit_rule(rule)
                self.settled(view)
            service.update_rule.assert_not_called()
            self.assertNotIn("Unsupported", repr(message.call_args_list))

    def test_ambiguous_result_must_match_target_state_and_exact_successor_version(self):
        view, service, rule, _ = self.view(True)
        for result in (None, True, {}, {**rule, "version": 2}, {**rule, "version": 4},
                       {**rule, "version": "3"}, {**rule, "version": True},
                       {**self.edited(rule), "rule_uuid": fixture.COPIED},
                       {**self.edited(rule), "is_enabled": False},
                       {**self.edited(rule), "is_enabled": "1"},
                       RuntimeError(fixture.PRIVATE), ValueError(fixture.PRIVATE)):
            service.update_rule.reset_mock()
            service.update_rule.side_effect = result if isinstance(result, Exception) else None
            service.update_rule.return_value = result
            with patch.object(rule_errors, "log_event") as log:
                view.edit_rule(rule)
                self.settled(view)
            service.update_rule.assert_called_once()
            self.assertIn("confirmar", view.notice.text())
            self.assertNotIn("revert", view.notice.text())
            self.assertNotIn("SELECT", view.notice.text() + repr(log.call_args_list))
            self.assertNotIn("private@example", view.notice.text() + repr(log.call_args_list))

    def test_conflict_not_found_and_validation_keep_public_smart_rule_messages(self):
        for error, message in ((SmartRuleConflictError(fixture.PRIVATE), "La regla cambió"),
                               (SmartRuleNotFoundError(fixture.PRIVATE), "ya no está disponible"),
                               (ValueError("El sensor no existe o esta inactivo."), "El sensor no existe")):
            view, service, rule, _ = self.view()
            service.update_rule.side_effect = error
            view.edit_rule(rule)
            self.settled(view)
            self.assertIn(message, view.notice.text())
            service.update_rule.assert_called_once()

    def test_edit_blocks_all_mutations_and_refresh_until_reconciled(self):
        view, service, rule, _ = self.view()
        operation, entered, release, _ = self.delayed(self.edited(rule))
        service.update_rule.side_effect = operation
        view.edit_rule(rule)
        self.assertTrue(entered.wait(1))
        for _ in range(3):
            view.edit_rule(rule)
            view.create_rule()
            view.toggle_rule(rule)
            view.delete_rule(rule)
            view.refresh()
            view._rule_read_finished()
        for name in ("create_rule", "set_enabled", "delete", "list_rules"):
            getattr(service, name).assert_not_called()
        self.assertTrue(view._rule_write_pending)
        release.set()
        self.settled(view)
        service.update_rule.assert_called_once()
        service.list_rules.assert_called_once_with()

    def test_hide_show_same_or_changed_actor_keeps_write_slot_not_old_notice(self):
        for owner in (7, 9):
            view, service, rule, _ = self.view()
            operation, entered, release, _ = self.delayed(self.edited(rule))
            service.update_rule.side_effect = operation
            view.edit_rule(rule)
            self.assertTrue(entered.wait(1))
            view.hide()
            self.parent.current_id = owner
            view.show()
            self.assertTrue(view._rule_write_pending)
            service.list_rules.assert_not_called()
            release.set()
            self.settled(view)
            self.assertEqual(view._read_owner, owner)
            self.assertTrue(view.notice.isHidden())

    def test_actor_change_without_hide_discards_old_confirmation(self):
        view, service, rule, _ = self.view()
        operation, entered, release, _ = self.delayed(self.edited(rule))
        service.update_rule.side_effect = operation
        view.edit_rule(rule)
        self.assertTrue(entered.wait(1))
        self.parent.current_id = 9
        release.set()
        self.settled(view)
        self.assertEqual(view._read_owner, 9)
        self.assertTrue(view.notice.isHidden())

    def test_destroying_page_does_not_abort_or_deliver_the_accepted_edit(self):
        view, service, rule, _ = self.view()
        operation, entered, release, calls = self.delayed(self.edited(rule))
        service.update_rule.side_effect = operation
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
        service.list_rules.side_effect = lambda: read() if service.list_rules.call_count == 1 else [self.edited(rule)]
        view.refresh_async()
        self.assertTrue(entered.wait(1))
        operation, write_entered, write_release, _ = self.delayed(self.edited(rule))
        service.update_rule.side_effect = operation
        view.edit_rule(rule)
        self.assertTrue(write_entered.wait(1))
        release.set()
        self.wait(lambda: not view._reader.running)
        self.assertTrue(view._rule_write_pending)
        self.assertEqual(view.rules, [])
        write_release.set()
        self.settled(view)
        self.assertEqual(service.list_rules.call_count, 2)

    def test_read_or_render_failure_after_confirmed_edit_never_repeats_write(self):
        for error in (RuntimeError(fixture.PRIVATE), None):
            view, service, rule, _ = self.view()
            service.update_rule.return_value = self.edited(rule)
            service.list_rules.side_effect = error
            service.list_rules.return_value = None
            view.edit_rule(rule)
            self.settled(view)
            service.update_rule.assert_called_once()
            self.assertIn("Edición confirmada.", view.notice.text())
            self.assertIn("No se pudo actualizar", view.notice.text())

    def test_write_and_read_dispatch_failures_are_bounded_and_not_replayed(self):
        for writer in (True, False):
            view, service, rule, _ = self.view()
            service.update_rule.return_value = self.edited(rule)
            dispatch = view._rule_writer if writer else view._reader
            with patch.object(dispatch, "start", side_effect=RuntimeError(fixture.PRIVATE)):
                view.edit_rule(rule)
                self.settled(view)
            self.assertEqual(service.update_rule.call_count, 0 if writer else 1)
            self.assertIn("confirmar" if writer else "Edición confirmada.", view.notice.text())
            self.assertNotIn("SELECT", view.notice.text())

    def test_identity_checks_before_after_editor_and_at_dispatch_prevent_edit(self):
        for values in ([9], [7, 9], [7, 7, 9], RuntimeError(fixture.PRIVATE)):
            view, service, rule, _ = self.view()
            self.parent.get_authenticated_user_id = Mock(side_effect=values)
            view.edit_rule(rule)
            service.update_rule.assert_not_called()
            self.assertFalse(view._rule_write_pending)
            self.assertIn("No se envió", view.notice.text())
            self.parent.get_authenticated_user_id = lambda: self.parent.current_id

    def test_real_repository_commits_once_keeps_creator_and_state_then_read_can_fail(self):
        for enabled in (False, True):
            rule = _rule(is_enabled=enabled, smart_rule_id=12, created_by_user_id=2)
            definition = {**creation.DEFINITION, "is_enabled": enabled}
            connection, sensors, actuators = Mock(), Mock(), Mock()
            repository = SmartRuleRepository(connection_factory=lambda: connection)
            sensors.get_sensor_by_key.return_value = {"sensor_id": 1}
            actuators.get_by_key.return_value = {"actuator_id": 2, "actuator_type": "fan"}
            service = SmartRuleService(repository, sensors, actuators)
            with patch.object(repository, "_fetch", return_value=rule) as fetch, \
                 patch.object(repository, "get_rule", side_effect=RuntimeError(fixture.PRIVATE)), \
                 patch.object(rule_errors, "log_event") as log:
                result = writes.edit_smart_rule(service.update_rule, writes.SmartRuleEditSnapshot.capture(rule, definition))
            self.assertFalse(result[0])
            fetch.assert_called_once_with(connection.cursor.return_value, rule["rule_uuid"], for_update=True)
            sql, values = connection.cursor.return_value.execute.call_args.args
            self.assertIn("version = version + 1", sql)
            self.assertNotIn("created_by_user_id", sql)
            self.assertEqual(values[-2:], (int(enabled), 12))
            connection.commit.assert_called_once_with()
            connection.rollback.assert_not_called()
            connection.close.assert_called_once_with()
            self.assertNotIn("SELECT", repr(log.call_args_list))

    def test_real_repository_version_conflict_rolls_back_without_update_or_retry(self):
        rule = _rule(smart_rule_id=12)
        definition = dict(creation.DEFINITION)
        connection, sensors, actuators = Mock(), Mock(), Mock()
        repository = SmartRuleRepository(connection_factory=lambda: connection)
        sensors.get_sensor_by_key.return_value = {"sensor_id": 1}
        actuators.get_by_key.return_value = {"actuator_id": 2, "actuator_type": "fan"}
        service = SmartRuleService(repository, sensors, actuators)
        with patch.object(repository, "_fetch", return_value={**rule, "version": 3}):
            result = writes.edit_smart_rule(service.update_rule, writes.SmartRuleEditSnapshot.capture(rule, definition))
        self.assertFalse(result[0])
        self.assertIn("La regla cambió", result[1])
        connection.cursor.return_value.execute.assert_not_called()
        connection.commit.assert_not_called()
        connection.rollback.assert_called_once_with()
        connection.close.assert_called_once_with()

    def test_cancelled_editor_never_edits_and_rereads_once(self):
        view, service, rule, _ = self.view()
        view._dialog_data.return_value = None
        view.edit_rule(rule)
        self.settled(view)
        service.update_rule.assert_not_called()
        service.list_rules.assert_called_once_with()

    def test_standalone_keeps_synchronous_service_contract_and_version(self):
        service = Mock()
        service.list_rules.return_value = [_rule()]
        view = smart.SmartRuleView(self.parent, embed=True, service=service, defer_load=False)
        self.views.append(view)
        with patch.object(view, "_dialog_data", return_value=dict(creation.DEFINITION)), \
             patch.object(view._rule_writer, "start") as dispatch:
            view.edit_rule(_rule())
        service.update_rule.assert_called_once_with(_rule()["rule_uuid"], expected_version=2, **creation.DEFINITION)
        dispatch.assert_not_called()

    def test_pending_read_reconciliation_blocks_new_edits_and_drops_notice_after_hide(self):
        view, service, rule, _ = self.view()
        service.update_rule.return_value = self.edited(rule)
        read, entered, release, _ = self.delayed([self.edited(rule)])
        service.list_rules.side_effect = lambda: read() if service.list_rules.call_count == 1 else [self.edited(rule)]
        view.edit_rule(rule)
        self.wait(entered.is_set)
        self.assertTrue(view._rule_write_pending)
        view.edit_rule(rule)
        service.update_rule.assert_called_once()
        view.hide()
        view.show()
        release.set()
        self.settled(view)
        self.assertTrue(view.notice.isHidden())


if __name__ == "__main__":
    unittest.main()
