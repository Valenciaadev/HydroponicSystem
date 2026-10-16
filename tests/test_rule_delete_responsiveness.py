"""Confirmed soft deletes leave Qt responsive without discarding history or claiming stop."""
from dataclasses import FrozenInstanceError
from datetime import datetime, timezone
from threading import get_ident
import unittest
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, QThreadPool, QTimer, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QMessageBox, QPushButton

from tests import test_rule_toggle_responsiveness as toggle
from tests.test_smart_rule_view import _rule
from models.repositories.automation_repository import AutomationRepository
from models.repositories.smart_rule_repository import SmartRuleRepository, SmartRuleConflictError, SmartRuleNotFoundError
from services.automation_service import AutomationService
from services.smart_rule_service import SmartRuleService
from views import automation_view as automation, smart_rule_view as smart, rule_writes as writes, rule_errors
from views.ui_components import HydroBoxMessageDialog


fixture = toggle.fixture
DELETED = datetime(2026, 10, 16, 12)


class RuleDeleteResponsivenessTests(unittest.TestCase):
    setUpClass = classmethod(fixture.RuleWriteResponsivenessTests.setUpClass.__func__)
    setUp = fixture.RuleWriteResponsivenessTests.setUp
    tearDown = fixture.RuleWriteResponsivenessTests.tearDown
    wait = fixture.RuleWriteResponsivenessTests.wait
    delayed = fixture.RuleWriteResponsivenessTests.delayed
    settled = fixture.RuleWriteResponsivenessTests.settled
    variants = toggle.RuleToggleResponsivenessTests.variants

    @staticmethod
    def result(rule):
        return {**rule, "is_enabled": 0, "version": rule["version"] + 1,
                "deleted_at": DELETED, "next_run_at": None}

    @staticmethod
    def snapshot(versioned, rule):
        return (writes.SmartRuleDeleteSnapshot if versioned else writes.AutomationDeleteSnapshot).capture(rule)

    @staticmethod
    def execute(versioned, operation, snapshot):
        return (writes.delete_smart_rule if versioned else writes.delete_automation)(operation, snapshot)

    def delete(self, module, view, rule):
        with patch.object(module, "exec_message_box", return_value=QMessageBox.Yes):
            view.delete_rule(rule)

    def assert_call(self, versioned, service, rule):
        kwargs = {"expected_version": rule["version"]} if versioned else {}
        service.delete.assert_called_once_with(rule["rule_uuid"], **kwargs)

    def schedule(self, action):
        errors = []
        def guarded():
            try:
                action()
            except BaseException as error:
                errors.append(error)
                dialog = self.app.activeModalWidget()
                if dialog is not None:
                    dialog.reject()
        QTimer.singleShot(0, guarded)
        return errors

    def test_real_delete_button_confirmation_and_worker_keep_qt_alive_and_bounded_delivery(self):
        for versioned, module, view, service, rule, query in self.variants():
            target = dict(rule)
            operation, entered, release, calls = self.delayed(self.result(rule))
            service.delete.side_effect = operation
            query.return_value = []
            deliveries = []
            original = view._rule_write_completed
            view._rule_write_completed = lambda *args: (deliveries.append((get_ident(), args[1])), original(*args))
            def confirm():
                dialog = self.app.activeModalWidget()
                self.assertIsInstance(dialog, HydroBoxMessageDialog)
                self.assertIs(dialog, view._active_rule_dialog)
                service.delete.assert_not_called()
                QTest.mouseClick(next(b for b in dialog.findChildren(QPushButton) if b.text() == "Sí"), Qt.LeftButton)
            errors = self.schedule(confirm)
            QTest.mouseClick(next(b for b in view.findChildren(QPushButton) if b.text() == "Eliminar"), Qt.LeftButton)
            self.assertEqual(errors, [])
            self.assertTrue(entered.wait(1))
            self.assertIsNone(view._active_rule_dialog)
            self.assertEqual(view.refresh_button.text(), "Eliminando…")
            self.assertFalse(view.refresh_button.isEnabled())
            ticks = []
            QTimer.singleShot(0, lambda: ticks.append(get_ident()))
            self.wait(lambda: bool(ticks))
            self.assertEqual(ticks, [get_ident()])
            self.assertTrue(view._rule_write_pending)
            query.assert_not_called()
            release.set()
            self.settled(view)
            self.assert_call(versioned, service, target)
            self.assertNotEqual(calls[0][2], get_ident())
            self.assertEqual(deliveries, [(get_ident(), (True, writes.DELETE_UNCONFIRMED))])
            self.assertEqual(view.notice.text(), writes.DELETE_CONFIRMED)
            self.assertEqual(view.rules, [])
            query.assert_called_once_with()

    def test_real_cancel_defaults_to_no_and_never_dispatches(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            def cancel():
                dialog = self.app.activeModalWidget()
                no = next(b for b in dialog.findChildren(QPushButton) if b.text() == "No")
                self.assertTrue(no.isDefault())
                QTest.mouseClick(no, Qt.LeftButton)
            errors = self.schedule(cancel)
            with patch.object(view._rule_writer, "start") as dispatch:
                view.delete_rule(rule)
            self.settled(view)
            self.assertEqual(errors, [])
            dispatch.assert_not_called()
            service.delete.assert_not_called()
            query.assert_called_once_with()

    def test_target_uuid_and_version_are_captured_before_confirmation_not_from_live_card(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            target = dict(rule)
            service.delete.return_value = self.result(target)
            def confirm(*args, **kwargs):
                self.assertIn(target["name"], args[2])
                rule.update(rule_uuid=fixture.COPIED, version=99, name="Changed")
                return QMessageBox.Yes
            with patch.object(module, "exec_message_box", side_effect=confirm):
                view.delete_rule(rule)
            self.settled(view)
            self.assert_call(versioned, service, target)
            self.assertEqual(view.notice.text(), writes.DELETE_CONFIRMED)

    def test_invalid_target_or_version_never_opens_confirmation_or_dispatches(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            invalids = ({"rule_uuid": self.parent}, {"rule_uuid": "invalid"})
            if versioned:
                invalids += ({"version": True}, {"version": 0})
            for invalid in invalids:
                with patch.object(view, "_run_rule_confirmation") as confirm, \
                     patch.object(module, "exec_message_box") as message:
                    view.delete_rule({**rule, **invalid})
                    self.settled(view)
                confirm.assert_not_called()
                service.delete.assert_not_called()
                self.assertNotIn("Unsupported", repr(message.call_args_list))

    def test_actor_epoch_or_provider_change_during_confirmation_prevents_acceptance(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            for change in ("actor", "epoch", "provider"):
                def confirm(*args, **kwargs):
                    if change == "actor":
                        self.parent.current_id = 9
                    elif change == "epoch":
                        view.hide()
                        view.show()
                    else:
                        self.parent.get_authenticated_user_id = Mock(side_effect=RuntimeError(fixture.PRIVATE))
                    return QMessageBox.Yes
                with patch.object(module, "exec_message_box", side_effect=confirm):
                    view.delete_rule(rule)
                self.assertFalse(view._rule_write_pending)
                service.delete.assert_not_called()
                self.assertIn("No se envió", view.notice.text())
                self.parent.current_id = 7
                self.parent.get_authenticated_user_id = lambda: self.parent.current_id
                view.refresh_async()
                self.settled(view)

    def test_session_change_at_dispatch_prevents_write(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            self.parent.get_authenticated_user_id = Mock(side_effect=[7, 7, 9])
            self.delete(module, view, rule)
            service.delete.assert_not_called()
            self.assertFalse(view._rule_write_pending)
            self.assertIn("No se envió", view.notice.text())
            self.parent.get_authenticated_user_id = lambda: self.parent.current_id

    def test_real_confirmation_closes_on_hide_without_accepting_write(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            errors = self.schedule(view.hide)
            view.delete_rule(rule)
            self.assertEqual(errors, [])
            service.delete.assert_not_called()
            self.assertIsNone(view._active_rule_dialog)
            self.assertFalse(view._rule_write_pending)
            query.assert_not_called()

    def test_pending_delete_blocks_cross_mutations_history_refresh_and_second_confirm(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            operation, entered, release, _ = self.delayed(self.result(rule))
            service.delete.side_effect = operation
            self.delete(module, view, rule)
            self.assertTrue(entered.wait(1))
            with patch.object(view, "_run_rule_confirmation") as confirm:
                for _ in range(3):
                    view.delete_rule(rule)
                    view.toggle_rule(rule)
                    view.create_rule()
                    view.edit_rule(rule)
                    if not versioned:
                        view.duplicate_rule(rule)
                        view.show_history(rule)
                    view.refresh()
                    view._rule_read_finished()
            confirm.assert_not_called()
            for name in ("set_enabled", "create_rule", "create_automation", "update_rule", "update_automation", "duplicate", "list_executions"):
                getattr(service, name).assert_not_called()
            query.assert_not_called()
            self.assertTrue(view._rule_write_pending)
            release.set()
            self.settled(view)
            service.delete.assert_called_once()
            query.assert_called_once_with()

    def test_pool_job_has_only_port_and_immutable_target_and_is_not_cancelled_by_close(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            target = dict(rule)
            service.delete.return_value = self.result(rule)
            jobs, pool = [], QThreadPool.globalInstance()
            with patch("views.background.QThreadPool.globalInstance") as factory:
                factory.return_value.start.side_effect = jobs.append
                self.delete(module, view, rule)
            operation = jobs[0].operation
            self.assertEqual(set(operation.__code__.co_freevars), {"operation", "snapshot"})
            cells = dict(zip(operation.__code__.co_freevars, (c.cell_contents for c in operation.__closure__)))
            self.assertEqual(cells["snapshot"], self.snapshot(versioned, target))
            with self.assertRaises(FrozenInstanceError):
                cells["snapshot"].rule_uuid = fixture.COPIED
            rule.update(rule_uuid=fixture.COPIED, version=99)
            self.parent.current_id = 9
            view.close()
            pool.start(jobs[0])
            self.settled(view)
            self.assert_call(versioned, service, target)
            query.assert_not_called()

    def test_hide_reopen_same_or_new_actor_waits_for_accepted_delete_without_old_notice(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            for owner in (7, 9):
                operation, entered, release, _ = self.delayed(self.result(rule))
                service.delete.side_effect = operation
                self.delete(module, view, rule)
                self.assertTrue(entered.wait(1))
                view.hide()
                self.parent.current_id = owner
                view.show()
                self.assertTrue(view._rule_write_pending)
                release.set()
                self.settled(view)
                self.assertEqual(view._read_owner, owner)
                self.assertTrue(view.notice.isHidden())

    def test_actor_change_without_hide_discards_old_delete_confirmation(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            operation, entered, release, _ = self.delayed(self.result(rule))
            service.delete.side_effect = operation
            self.delete(module, view, rule)
            self.assertTrue(entered.wait(1))
            self.parent.current_id = 9
            release.set()
            self.settled(view)
            self.assertEqual(view._read_owner, 9)
            self.assertTrue(view.notice.isHidden())

    def test_destroying_page_discards_delivery_but_accepted_delete_finishes_once(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            operation, entered, release, calls = self.delayed(self.result(rule))
            service.delete.side_effect = operation
            completed = view._rule_write_completed = Mock()
            self.delete(module, view, rule)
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

    def test_old_read_cannot_release_delete_pending_or_render_stale_cards(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            read, entered, release, _ = self.delayed([rule])
            query.side_effect = lambda: read() if query.call_count == 1 else []
            view.refresh_async()
            self.assertTrue(entered.wait(1))
            operation, write_entered, write_release, _ = self.delayed(self.result(rule))
            service.delete.side_effect = operation
            self.delete(module, view, rule)
            self.assertTrue(write_entered.wait(1))
            release.set()
            self.wait(lambda: not view._reader.running)
            self.assertTrue(view._rule_write_pending)
            self.assertEqual(view.rules, [])
            write_release.set()
            self.settled(view)
            self.assertEqual(query.call_count, 2)

    def test_reconciliation_blocks_next_delete_and_hide_drops_old_notice(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            service.delete.return_value = self.result(rule)
            read, entered, release, _ = self.delayed([])
            query.side_effect = lambda: read() if query.call_count == 1 else []
            self.delete(module, view, rule)
            self.wait(entered.is_set)
            self.assertTrue(view._rule_write_pending)
            self.delete(module, view, rule)
            service.delete.assert_called_once()
            view.hide()
            view.show()
            release.set()
            self.settled(view)
            self.assertTrue(view.notice.isHidden())

    def test_failed_read_or_render_after_confirmed_delete_never_repeats_write(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            for error in (RuntimeError(fixture.PRIVATE), None):
                service.delete.reset_mock()
                service.delete.return_value = self.result(rule)
                query.side_effect, query.return_value = error, None
                self.delete(module, view, rule)
                self.settled(view)
                service.delete.assert_called_once()
                self.assertIn(writes.DELETE_CONFIRMED, view.notice.text())
                self.assertIn("No se pudo actualizar", view.notice.text())

    def test_dispatch_failure_rejection_and_read_dispatch_failure_do_not_replay(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            for writer, reject in ((True, False), (True, True), (False, False)):
                service.delete.reset_mock()
                service.delete.return_value = self.result(rule)
                dispatch = view._rule_writer if writer else view._reader
                with patch.object(dispatch, "start", return_value=False,
                                  side_effect=None if reject else RuntimeError(fixture.PRIVATE)):
                    self.delete(module, view, rule)
                    self.settled(view)
                self.assertEqual(service.delete.call_count, 0 if writer else 1)
                self.assertIn("confirmar" if writer else writes.DELETE_CONFIRMED, view.notice.text())
                self.assertNotIn("SELECT", view.notice.text())

    def test_ambiguous_uuid_state_version_deletion_time_and_private_errors_never_confirm(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            good = self.result(rule)
            for result in (None, True, {}, {**good, "rule_uuid": fixture.COPIED},
                           {**good, "is_enabled": True}, {**good, "is_enabled": "0"},
                           {**good, "version": True}, {**good, "version": 0},
                           {**good, "deleted_at": None}, {**good, "deleted_at": "private"},
                           {**good, "deleted_at": DELETED.replace(tzinfo=timezone.utc)},
                           RuntimeError(fixture.PRIVATE), ValueError(fixture.PRIVATE)):
                service.delete.reset_mock()
                service.delete.side_effect = result if isinstance(result, Exception) else None
                service.delete.return_value = result
                with patch.object(rule_errors, "log_event") as log:
                    self.delete(module, view, rule)
                    self.settled(view)
                service.delete.assert_called_once()
                self.assertIn("confirmar", view.notice.text())
                self.assertNotIn("revert", view.notice.text())
                self.assertNotIn("SELECT", view.notice.text() + repr(log.call_args_list))
                self.assertNotIn("private@example", view.notice.text() + repr(log.call_args_list))
                for call in log.call_args_list:
                    self.assertEqual(call.kwargs["component"], "smart_rules" if versioned else "automation")
                    self.assertEqual(call.kwargs["operation"], "delete")

    def test_family_specific_schedule_and_version_checks_preserve_real_contracts(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            good = self.result(rule)
            invalids = ({**good, "version": rule["version"]}, {**good, "version": rule["version"] + 2}) if versioned else (
                {key: value for key, value in good.items() if key != "next_run_at"}, {**good, "next_run_at": DELETED})
            for invalid in invalids:
                service.delete.return_value = invalid
                self.delete(module, view, rule)
                self.settled(view)
                self.assertIn("confirmar", view.notice.text())
            service.delete.return_value = good if versioned else {**good, "version": 12}
            self.delete(module, view, rule)
            self.settled(view)
            self.assertEqual(view.notice.text(), writes.DELETE_CONFIRMED)

    def test_public_conflict_not_found_and_automation_missing_messages_remain_bounded(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            errors = ((SmartRuleConflictError(fixture.PRIVATE), "La regla cambió"),
                      (SmartRuleNotFoundError(fixture.PRIVATE), "ya no está disponible")) if versioned else (
                      (ValueError("La automatización no existe."), "La automatización no existe."),)
            for error, message in errors:
                service.delete.reset_mock()
                service.delete.side_effect = error
                self.delete(module, view, rule)
                self.settled(view)
                service.delete.assert_called_once()
                self.assertIn(message, view.notice.text())

    def test_real_services_and_repositories_soft_delete_once_preserving_history_and_clock(self):
        for versioned, module, view, unused, rule, query in self.variants():
            connection = Mock()
            repository = (SmartRuleRepository if versioned else AutomationRepository)(connection_factory=lambda: connection)
            service = SmartRuleService(smart_rule_repository=repository) if versioned else AutomationService(automation_repository=repository)
            current = {**rule, "automation_rule_id": 12, "automation_schedule_id": 13, "smart_rule_id": 14}
            fetch_name = "_fetch" if versioned else "_fetch_rule_by_uuid"
            def after_commit(*args, **kwargs):
                connection.commit.assert_called_once_with()
                connection.close.assert_called_once_with()
                return self.result(rule)
            with patch.object(repository, fetch_name, return_value=current) as fetch, \
                 patch.object(repository, "_utc_now_naive", return_value=DELETED) as clock, \
                 patch.object(repository, "get_rule", side_effect=after_commit) as read:
                result = self.execute(versioned, service.delete, self.snapshot(versioned, rule))
            self.assertTrue(result[0])
            clock.assert_called_once_with()
            fetch.assert_called_once_with(connection.cursor.return_value, rule["rule_uuid"], for_update=True)
            read.assert_called_once_with(rule["rule_uuid"], include_deleted=True)
            calls = connection.cursor.return_value.execute.call_args_list
            self.assertEqual(len(calls), 1 if versioned else 2)
            self.assertEqual(calls[-1].args[1], (DELETED, 14 if versioned else 12))
            sql = " ".join(call.args[0] for call in calls)
            self.assertIn("version = version + 1", sql)
            self.assertIn("is_enabled = 0", sql)
            self.assertNotIn("DELETE FROM", sql)
            self.assertNotIn("executions", sql)
            if not versioned:
                self.assertIn("next_run_at = NULL", calls[0].args[0])
                self.assertEqual(calls[0].args[1], (13,))
            connection.rollback.assert_not_called()
            connection.cursor.return_value.close.assert_called_once_with()

    def test_real_post_commit_read_failure_is_not_rollback_or_repeated_delete(self):
        for versioned, module, view, unused, rule, query in self.variants(states=(False,)):
            connection = Mock()
            repository = (SmartRuleRepository if versioned else AutomationRepository)(connection_factory=lambda: connection)
            service = SmartRuleService(smart_rule_repository=repository) if versioned else AutomationService(automation_repository=repository)
            current = {**rule, "automation_rule_id": 12, "automation_schedule_id": 13, "smart_rule_id": 14}
            with patch.object(repository, "_fetch" if versioned else "_fetch_rule_by_uuid", return_value=current), \
                 patch.object(repository, "get_rule", side_effect=RuntimeError(fixture.PRIVATE)) as read:
                result = self.execute(versioned, service.delete, self.snapshot(versioned, rule))
            self.assertFalse(result[0])
            connection.commit.assert_called_once_with()
            connection.close.assert_called_once_with()
            connection.rollback.assert_not_called()
            self.assertEqual(connection.cursor.return_value.execute.call_count, 1 if versioned else 2)
            read.assert_called_once_with(rule["rule_uuid"], include_deleted=True)

    def test_real_smart_conflict_rolls_back_before_update_without_read_or_retry(self):
        connection = Mock()
        repository = SmartRuleRepository(connection_factory=lambda: connection)
        service = SmartRuleService(smart_rule_repository=repository)
        rule = _rule(smart_rule_id=14)
        with patch.object(repository, "_fetch", return_value={**rule, "version": rule["version"] + 1}), \
             patch.object(repository, "get_rule") as read:
            result = writes.delete_smart_rule(service.delete, self.snapshot(True, rule))
        self.assertFalse(result[0])
        self.assertIn("La regla cambió", result[1])
        connection.rollback.assert_called_once_with()
        connection.commit.assert_not_called()
        connection.cursor.return_value.execute.assert_not_called()
        connection.close.assert_called_once_with()
        read.assert_not_called()

    def test_standalone_delete_is_synchronous_and_copies_target_before_confirmation(self):
        for versioned in (False, True):
            service = Mock()
            module, cls, query_name = (smart, smart.SmartRuleView, "list_rules") if versioned else (
                automation, automation.AutomationView, "list_automations")
            rule = _rule() if versioned else dict(fixture.ROW)
            getattr(service, query_name).return_value = [rule]
            view = cls(self.parent, embed=True, service=service, defer_load=False)
            self.views.append(view)
            target = dict(rule)
            def confirm(*args, **kwargs):
                rule.update(rule_uuid=fixture.COPIED, version=99)
                return QMessageBox.Yes
            with patch.object(module, "exec_message_box", side_effect=confirm), \
                 patch.object(view._rule_writer, "start") as dispatch:
                view.delete_rule(rule)
            self.assert_call(versioned, service, target)
            dispatch.assert_not_called()


if __name__ == "__main__":
    unittest.main()
