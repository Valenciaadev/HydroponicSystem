"""Accepted paused Smart Rule creation never carries Qt state into its worker."""
from contextlib import ExitStack
from dataclasses import FrozenInstanceError
from decimal import Decimal
from threading import get_ident
import unittest
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, QThreadPool, QTimer, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QPushButton

from tests import test_rule_write_responsiveness as fixture
from tests.test_smart_rule_view import _rule, SENSORS, ACTUATORS
from views import smart_rule_view as smart, rule_writes as writes, rule_errors
from models.repositories.smart_rule_repository import SmartRuleRepository
from services.smart_rule_service import SmartRuleService


DEFINITION = dict(name="Nueva", sensor_key="air_temperature", direction_key="above",
                  threshold_value=Decimal("28.50"), hysteresis=Decimal("0.50"),
                  debounce_seconds=30, cooldown_seconds=300, freshness_seconds=120,
                  priority=50, actuator_key="fan", active_state=1, inactive_state=0,
                  is_enabled=False, created_by_user_id=7)
CREATED = _rule(rule_uuid=fixture.COPIED, version=1, created_by_user_id=7)


class SmartRuleCreationResponsivenessTests(unittest.TestCase):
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
        self.parent.current_id = 7
        service = Mock()
        service.list_rules.return_value = [_rule()]
        view = smart.SmartRuleView(self.parent, embed=True, service=service, defer_load=True)
        self.views.append(view)
        view.show()
        self.settled(view)
        service.list_rules.reset_mock()
        definition = dict(DEFINITION)
        if not real_editor:
            self.stack.enter_context(patch.object(view, "_dialog_data", return_value=definition))
        return view, service, definition

    def test_real_new_button_catalogs_editor_and_save_keep_qt_alive_and_capture_actor(self):
        view, service, _ = self.view(real_editor=True)
        view.sensor_repository = Mock()
        view.sensor_repository.list_sensors.return_value = SENSORS
        view.actuator_repository = Mock()
        view.actuator_repository.list_actuators.return_value = ACTUATORS
        operation, entered, release, calls = self.delayed(CREATED)
        service.create_rule.side_effect = operation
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
                dialog.name.setText("Nueva")
                dialog.threshold.setValue(28.5)
                button = next(b for b in dialog.findChildren(QPushButton) if b.text() == "Guardar regla")
                QTest.mouseClick(button, Qt.LeftButton)
            except BaseException as error:
                errors.append(error)
                if self.app.activeModalWidget() is not None:
                    self.app.activeModalWidget().reject()
        QTimer.singleShot(0, fill)
        button = next(b for b in view.findChildren(QPushButton) if b.text() == "Nueva regla")
        QTest.mouseClick(button, Qt.LeftButton)
        self.assertEqual(errors, [])
        self.assertTrue(entered.wait(1))
        ticks = []
        QTimer.singleShot(0, lambda: ticks.append(get_ident()))
        self.wait(lambda: bool(ticks))
        self.assertEqual(ticks, [get_ident()])
        self.assertEqual(view.refresh_button.text(), "Creando…")
        self.assertIn("regla inteligente", view.notice.text())
        self.assertFalse(view.refresh_button.isEnabled())
        self.assertIsNone(view._active_rule_dialog)
        service.list_rules.assert_not_called()
        release.set()
        self.settled(view)
        self.assertNotEqual(calls[0][2], get_ident())
        self.assertEqual(calls[0][1], DEFINITION)
        self.assertEqual(deliveries, [(get_ident(), (True, writes.CREATE_UNCONFIRMED))])
        self.assertEqual(view.notice.text(), "Creación confirmada como pausada.")
        service.list_rules.assert_called_once_with()
        service.set_enabled.assert_not_called()

    def test_snapshot_is_frozen_and_later_definition_or_actor_changes_cannot_change_write(self):
        view, service, definition = self.view()
        jobs, pool = [], QThreadPool.globalInstance()
        service.create_rule.return_value = CREATED
        with patch("views.background.QThreadPool.globalInstance") as factory:
            factory.return_value.start.side_effect = jobs.append
            view.create_rule()
        operation = jobs[0].operation
        self.assertEqual(set(operation.__code__.co_freevars), {"operation", "snapshot"})
        cells = dict(zip(operation.__code__.co_freevars, (c.cell_contents for c in operation.__closure__)))
        self.assertIsInstance(cells["snapshot"], writes.SmartRuleCreateSnapshot)
        with self.assertRaises(FrozenInstanceError):
            cells["snapshot"].fields = ()
        definition.update(name="Changed", threshold_value=Decimal("99"), created_by_user_id=99, is_enabled=True)
        self.parent.current_id = 9
        view.close()
        pool.start(jobs[0])
        self.settled(view)
        service.create_rule.assert_called_once_with(**DEFINITION)
        service.list_rules.assert_not_called()

    def test_non_plain_or_enabled_definition_is_rejected_before_dispatch(self):
        for invalid in ({"is_enabled": True}, {"name": self.parent}, {"priority": [self.parent]}):
            view, service, definition = self.view()
            definition.update(invalid)
            with patch.object(smart, "exec_message_box") as message:
                view.create_rule()
                self.settled(view)
            service.create_rule.assert_not_called()
            service.set_enabled.assert_not_called()
            self.assertNotIn("Unsupported", repr(message.call_args_list))

    def test_unexpected_row_state_version_or_private_error_never_confirms_or_retries(self):
        for result in (None, True, {}, {**CREATED, "rule_uuid": "private"},
                       {**CREATED, "is_enabled": 1}, {**CREATED, "is_enabled": "0"},
                       {**CREATED, "version": 0}, {**CREATED, "version": True},
                       {**CREATED, "version": "1"},
                       {key: value for key, value in CREATED.items() if key != "version"},
                       RuntimeError(fixture.PRIVATE), ValueError(fixture.PRIVATE)):
            view, service, _ = self.view()
            service.create_rule.side_effect = result if isinstance(result, Exception) else None
            service.create_rule.return_value = result
            with patch.object(rule_errors, "log_event") as log:
                view.create_rule()
                self.settled(view)
            service.create_rule.assert_called_once()
            self.assertIn("confirmar", view.notice.text())
            self.assertNotIn("revert", view.notice.text())
            for private in ("SELECT", "private@example.invalid", "synthetic-private"):
                self.assertNotIn(private, view.notice.text() + repr(log.call_args_list))
            for call in log.call_args_list:
                self.assertEqual(call.kwargs["component"], "smart_rules")

    def test_smart_domain_validation_keeps_its_own_public_message(self):
        view, service, _ = self.view()
        service.create_rule.side_effect = ValueError("El sensor no existe o esta inactivo.")
        view.create_rule()
        self.settled(view)
        self.assertEqual(view.notice.text(), "El sensor no existe o esta inactivo.")

    def test_pending_creation_blocks_other_mutations_refresh_and_reentry(self):
        view, service, _ = self.view()
        operation, entered, release, calls = self.delayed(CREATED)
        service.create_rule.side_effect = operation
        view.create_rule()
        self.assertTrue(entered.wait(1))
        for _ in range(3):
            view.create_rule()
            view.edit_rule(_rule())
            view.toggle_rule(_rule())
            view.delete_rule(_rule())
            view.refresh()
            view._rule_read_finished()
        for name in ("update_rule", "set_enabled", "delete", "list_rules"):
            getattr(service, name).assert_not_called()
        self.assertTrue(view._rule_write_pending)
        release.set()
        self.settled(view)
        self.assertEqual(len(calls), 1)
        service.list_rules.assert_called_once_with()

    def test_hide_show_same_or_other_actor_keeps_slot_without_old_confirmation(self):
        for owner in (7, 9):
            view, service, _ = self.view()
            operation, entered, release, _ = self.delayed(CREATED)
            service.create_rule.side_effect = operation
            view.create_rule()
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
        view, service, _ = self.view()
        operation, entered, release, _ = self.delayed(CREATED)
        service.create_rule.side_effect = operation
        view.create_rule()
        self.assertTrue(entered.wait(1))
        self.parent.current_id = 9
        release.set()
        self.settled(view)
        self.assertEqual(view._read_owner, 9)
        self.assertTrue(view.notice.isHidden())

    def test_destroying_page_discards_delivery_not_the_accepted_write(self):
        view, service, _ = self.view()
        operation, entered, release, calls = self.delayed(CREATED)
        service.create_rule.side_effect = operation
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

    def test_old_read_cannot_release_write_or_publish_stale_rows(self):
        view, service, _ = self.view()
        read, read_entered, read_release, _ = self.delayed([_rule()])
        service.list_rules.side_effect = lambda: read() if service.list_rules.call_count == 1 else [dict(CREATED)]
        view.refresh_async()
        self.assertTrue(read_entered.wait(1))
        operation, entered, release, _ = self.delayed(CREATED)
        service.create_rule.side_effect = operation
        view.create_rule()
        self.assertTrue(entered.wait(1))
        read_release.set()
        self.wait(lambda: not view._reader.running)
        self.assertTrue(view._rule_write_pending)
        self.assertEqual(view.rules, [])
        release.set()
        self.settled(view)
        self.assertEqual(service.list_rules.call_count, 2)

    def test_reconciliation_keeps_mutations_blocked_until_its_read_finishes(self):
        view, service, _ = self.view()
        service.create_rule.return_value = CREATED
        read, entered, release, _ = self.delayed([dict(CREATED)])
        service.list_rules.side_effect = read
        view.create_rule()
        self.wait(entered.is_set)
        self.assertTrue(view._rule_write_pending)
        view.create_rule()
        view.toggle_rule(_rule())
        service.create_rule.assert_called_once()
        service.set_enabled.assert_not_called()
        release.set()
        self.settled(view)

    def test_read_or_render_failure_after_confirmed_creation_is_not_a_write_failure(self):
        for error in (RuntimeError(fixture.PRIVATE), None):
            view, service, _ = self.view()
            service.create_rule.return_value = CREATED
            service.list_rules.side_effect = error
            service.list_rules.return_value = None
            view.create_rule()
            self.settled(view)
            service.create_rule.assert_called_once()
            self.assertIn("Creación confirmada como pausada.", view.notice.text())
            self.assertIn("No se pudo actualizar", view.notice.text())
            self.assertNotIn("revert", view.notice.text())

    def test_write_dispatch_failure_or_rejection_is_bounded_and_never_calls_service(self):
        for raises in (False, True):
            view, service, _ = self.view()
            with patch.object(view._rule_writer, "start", return_value=False,
                              side_effect=RuntimeError(fixture.PRIVATE) if raises else None):
                view.create_rule()
                self.settled(view)
            service.create_rule.assert_not_called()
            self.assertIn("confirmar", view.notice.text())
            self.assertNotIn("SELECT", view.notice.text())

    def test_reconciliation_dispatch_failure_never_repeats_confirmed_creation(self):
        view, service, _ = self.view()
        service.create_rule.return_value = CREATED
        with patch.object(view._reader, "start", side_effect=RuntimeError(fixture.PRIVATE)):
            view.create_rule()
            self.settled(view)
        service.create_rule.assert_called_once()
        self.assertIn("Creación confirmada como pausada.", view.notice.text())
        self.assertIn("No se pudo actualizar", view.notice.text())

    def test_identity_checks_before_after_definition_and_at_dispatch_prevent_write(self):
        for values in ([9], [7, 9], [7, 7, 9], RuntimeError(fixture.PRIVATE)):
            view, service, _ = self.view()
            self.parent.get_authenticated_user_id = Mock(side_effect=values)
            view.create_rule()
            service.create_rule.assert_not_called()
            self.assertFalse(view._rule_write_pending)
            self.assertIn("No se envió", view.notice.text())
            self.parent.get_authenticated_user_id = lambda: self.parent.current_id

    def test_real_domain_commits_actor_paused_then_reports_post_commit_read_failure_once(self):
        connection = Mock()
        repository = SmartRuleRepository(connection_factory=lambda: connection)
        sensors, actuators = Mock(), Mock()
        sensors.get_sensor_by_key.return_value = {"sensor_id": 1}
        actuators.get_by_key.return_value = {"actuator_id": 2, "actuator_type": "fan"}
        service = SmartRuleService(repository, sensors, actuators)
        with patch.object(repository, "get_rule", side_effect=RuntimeError(fixture.PRIVATE)) as read, \
             patch.object(rule_errors, "log_event") as log:
            result = writes.create_smart_rule(service.create_rule, writes.SmartRuleCreateSnapshot.capture(DEFINITION))
        self.assertFalse(result[0])
        values = connection.cursor.return_value.execute.call_args.args[1]
        self.assertEqual(values[-2:], (7, 0))
        self.assertEqual(values[4:6], (Decimal("28.5000"), Decimal("0.5000")))
        connection.start_transaction.assert_called_once_with()
        connection.commit.assert_called_once_with()
        connection.rollback.assert_not_called()
        connection.close.assert_called_once_with()
        read.assert_called_once()
        self.assertNotIn("SELECT", repr(log.call_args_list))

    def test_cancelled_definition_never_creates_and_rereads_once(self):
        view, service, _ = self.view()
        view._dialog_data.return_value = None
        view.create_rule()
        self.settled(view)
        service.create_rule.assert_not_called()
        service.list_rules.assert_called_once_with()

    def test_hide_during_reconciliation_cannot_revive_old_notice(self):
        view, service, _ = self.view()
        service.create_rule.return_value = CREATED
        read, entered, release, _ = self.delayed([dict(CREATED)])
        service.list_rules.side_effect = lambda: read() if service.list_rules.call_count == 1 else [dict(CREATED)]
        view.create_rule()
        self.wait(entered.is_set)
        view.hide()
        view.show()
        release.set()
        self.settled(view)
        service.create_rule.assert_called_once()
        self.assertTrue(view.notice.isHidden())

    def test_standalone_compatibility_keeps_synchronous_service_contract(self):
        service = Mock()
        service.list_rules.return_value = [_rule()]
        view = smart.SmartRuleView(self.parent, embed=True, service=service, defer_load=False)
        self.views.append(view)
        with patch.object(view, "_dialog_data", return_value=dict(DEFINITION)), \
             patch.object(view._rule_writer, "start") as dispatch:
            view.create_rule()
        service.create_rule.assert_called_once_with(**DEFINITION)
        dispatch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
