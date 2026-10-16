"""Enable/pause writes retain domain semantics without blocking Qt or claiming ACK."""
from dataclasses import FrozenInstanceError
from datetime import datetime, timezone
from threading import get_ident
import unittest
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, QThreadPool, QTimer, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QPushButton

from tests import test_rule_write_responsiveness as fixture
from tests.test_smart_rule_view import _rule
from models.repositories.automation_repository import AutomationRepository
from models.repositories.smart_rule_repository import SmartRuleRepository, SmartRuleConflictError, SmartRuleNotFoundError
from services.automation_service import AutomationService
from services.smart_rule_service import SmartRuleService
from views import automation_view as automation, smart_rule_view as smart, rule_writes as writes, rule_errors


NOW, NEXT = datetime(2026, 10, 12, 7), datetime(2026, 10, 12, 8)


class RuleToggleResponsivenessTests(unittest.TestCase):
    setUpClass = classmethod(fixture.RuleWriteResponsivenessTests.setUpClass.__func__)
    setUp = fixture.RuleWriteResponsivenessTests.setUp
    tearDown = fixture.RuleWriteResponsivenessTests.tearDown
    wait = fixture.RuleWriteResponsivenessTests.wait
    delayed = fixture.RuleWriteResponsivenessTests.delayed
    settled = fixture.RuleWriteResponsivenessTests.settled

    def variants(self, *, states=(False, True), families=(False, True)):
        for versioned in families:
            for enabled in states:
                self.parent.current_id = 7
                module, cls, query_name = (smart, smart.SmartRuleView, "list_rules") if versioned else (
                    automation, automation.AutomationView, "list_automations")
                rule = _rule() if versioned else {**fixture.ROW, "version": 2}
                rule = {**rule, "is_enabled": enabled, "next_run_at": NEXT if enabled else None}
                service = Mock()
                query = getattr(service, query_name)
                query.return_value = [rule]
                view = cls(self.parent, embed=True, service=service, defer_load=True)
                self.views.append(view)
                view.show()
                self.settled(view)
                query.reset_mock()
                with self.subTest(versioned=versioned, enabled=enabled):
                    yield versioned, module, view, service, rule, query

    @staticmethod
    def result(rule):
        enabled = not bool(rule["is_enabled"])
        return {**rule, "is_enabled": int(enabled), "version": rule["version"] + 1,
                "next_run_at": NEXT if enabled else None}

    @staticmethod
    def snapshot(versioned, rule):
        return (writes.SmartRuleToggleSnapshot if versioned else writes.AutomationToggleSnapshot).capture(rule)

    @staticmethod
    def execute(versioned, operation, snapshot):
        return (writes.toggle_smart_rule if versioned else writes.toggle_automation)(operation, snapshot)

    def assert_call(self, versioned, service, rule):
        kwargs = {"expected_version": rule["version"]} if versioned else {}
        service.set_enabled.assert_called_once_with(rule["rule_uuid"], not bool(rule["is_enabled"]), **kwargs)

    def test_real_enable_and_pause_buttons_keep_qt_alive_and_deliver_only_bounded_result(self):
        for versioned, module, view, service, rule, query in self.variants():
            target = dict(rule)
            operation, entered, release, calls = self.delayed(self.result(rule))
            service.set_enabled.side_effect = operation
            deliveries = []
            original = view._rule_write_completed
            view._rule_write_completed = lambda *args: (deliveries.append((get_ident(), args[1])), original(*args))
            button = next(b for b in view.findChildren(QPushButton) if b.text() == ("Pausar" if rule["is_enabled"] else "Activar"))
            QTest.mouseClick(button, Qt.LeftButton)
            self.assertTrue(entered.wait(1))
            ticks = []
            QTimer.singleShot(0, lambda: ticks.append(get_ident()))
            self.wait(lambda: bool(ticks))
            self.assertEqual(ticks, [get_ident()])
            self.assertEqual(view.refresh_button.text(), "Actualizando…")
            self.assertFalse(view.refresh_button.isEnabled())
            self.assertTrue(view._rule_write_pending)
            query.assert_not_called()
            release.set()
            self.settled(view)
            self.assert_call(versioned, service, target)
            self.assertNotEqual(calls[0][2], get_ident())
            self.assertEqual(deliveries, [(get_ident(), (True, writes.TOGGLE_UNCONFIRMED))])
            self.assertEqual(view.notice.text(), writes.TOGGLE_CONFIRMED)
            query.assert_called_once_with()
            service.create_rule.assert_not_called()
            service.create_automation.assert_not_called()

    def test_pool_snapshot_has_only_port_and_frozen_uuid_desired_state_and_optional_version(self):
        for versioned, module, view, service, rule, query in self.variants():
            target = dict(rule)
            service.set_enabled.return_value = self.result(rule)
            jobs, pool = [], QThreadPool.globalInstance()
            with patch("views.background.QThreadPool.globalInstance") as factory:
                factory.return_value.start.side_effect = jobs.append
                view.toggle_rule(rule)
            operation = jobs[0].operation
            self.assertEqual(set(operation.__code__.co_freevars), {"operation", "snapshot"})
            cells = dict(zip(operation.__code__.co_freevars, (c.cell_contents for c in operation.__closure__)))
            self.assertEqual(cells["snapshot"], self.snapshot(versioned, target))
            with self.assertRaises(FrozenInstanceError):
                cells["snapshot"].enabled = False
            rule.update(rule_uuid=fixture.COPIED, version=99, is_enabled=not target["is_enabled"])
            self.parent.current_id = 9
            view.close()
            pool.start(jobs[0])
            self.settled(view)
            self.assert_call(versioned, service, target)
            query.assert_not_called()

    def test_invalid_uuid_state_or_smart_version_is_rejected_before_dispatch(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            invalids = ({"rule_uuid": self.parent}, {"is_enabled": "0"}, {"is_enabled": self.parent})
            if versioned:
                invalids += ({"version": True}, {"version": 0})
            for invalid in invalids:
                with patch.object(module, "exec_message_box") as message:
                    view.toggle_rule({**rule, **invalid})
                    self.settled(view)
                service.set_enabled.assert_not_called()
                self.assertNotIn("Unsupported", repr(message.call_args_list))

    def test_ambiguous_uuid_state_version_and_private_errors_never_confirm_or_retry(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            good = self.result(rule)
            for result in (None, True, {}, {**good, "rule_uuid": fixture.COPIED},
                           {**good, "is_enabled": False}, {**good, "is_enabled": "1"},
                           {**good, "version": True}, {**good, "version": 0}, {**good, "version": "3"},
                           RuntimeError(fixture.PRIVATE), ValueError(fixture.PRIVATE)):
                service.set_enabled.reset_mock()
                service.set_enabled.side_effect = result if isinstance(result, Exception) else None
                service.set_enabled.return_value = result
                with patch.object(rule_errors, "log_event") as log:
                    view.toggle_rule(rule)
                    self.settled(view)
                service.set_enabled.assert_called_once()
                self.assertIn("confirmar", view.notice.text())
                self.assertNotIn("revert", view.notice.text())
                self.assertNotIn("SELECT", view.notice.text() + repr(log.call_args_list))
                self.assertNotIn("private@example", view.notice.text() + repr(log.call_args_list))
                for call in log.call_args_list:
                    self.assertEqual(call.kwargs["component"], "smart_rules" if versioned else "automation")

    def test_automation_requires_schedule_matching_target_state_without_version_fence(self):
        for versioned, module, view, service, rule, query in self.variants(families=(False,)):
            good = self.result(rule)
            invalid_runs = (None, "private", NEXT.replace(tzinfo=timezone.utc)) if not rule["is_enabled"] else (NEXT,)
            for next_run in invalid_runs:
                service.set_enabled.return_value = {**good, "next_run_at": next_run}
                view.toggle_rule(rule)
                self.settled(view)
                self.assertIn("confirmar", view.notice.text())
            service.set_enabled.return_value = {key: value for key, value in good.items() if key != "next_run_at"}
            view.toggle_rule(rule)
            self.settled(view)
            self.assertIn("confirmar", view.notice.text())
            service.set_enabled.return_value = {**good, "version": 12}
            view.toggle_rule(rule)
            self.settled(view)
            self.assertEqual(view.notice.text(), writes.TOGGLE_CONFIRMED)

    def test_smart_accepts_idempotent_version_but_not_unrelated_version(self):
        for versioned, module, view, service, rule, query in self.variants(families=(True,)):
            for version, confirmed in ((2, True), (3, True), (1, False), (4, False)):
                service.set_enabled.return_value = {**self.result(rule), "version": version}
                view.toggle_rule(rule)
                self.settled(view)
                self.assertEqual(view.notice.text() == writes.TOGGLE_CONFIRMED, confirmed)

    def test_conflict_not_found_and_expired_calendar_keep_public_domain_messages(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            errors = ((SmartRuleConflictError(fixture.PRIVATE), "La regla cambió"),
                      (SmartRuleNotFoundError(fixture.PRIVATE), "ya no está disponible")) if versioned else (
                      (ValueError("El calendario once ya venció."), "El calendario once ya venció."),)
            for error, message in errors:
                service.set_enabled.reset_mock()
                service.set_enabled.side_effect = error
                view.toggle_rule(rule)
                self.settled(view)
                service.set_enabled.assert_called_once()
                self.assertIn(message, view.notice.text())

    def test_pending_toggle_blocks_all_writes_history_and_refresh(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            operation, entered, release, _ = self.delayed(self.result(rule))
            service.set_enabled.side_effect = operation
            view.toggle_rule(rule)
            self.assertTrue(entered.wait(1))
            for _ in range(3):
                view.toggle_rule(rule)
                view.create_rule()
                view.edit_rule(rule)
                view.delete_rule(rule)
                if not versioned:
                    view.duplicate_rule(rule)
                    view.show_history(rule)
                view.refresh()
                view._rule_read_finished()
            for name in ("create_rule", "create_automation", "update_rule", "update_automation", "delete", "duplicate", "list_executions"):
                getattr(service, name).assert_not_called()
            query.assert_not_called()
            self.assertTrue(view._rule_write_pending)
            release.set()
            self.settled(view)
            service.set_enabled.assert_called_once()
            query.assert_called_once_with()

    def test_hide_show_same_or_changed_actor_keeps_slot_without_old_notice(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            for owner in (7, 9):
                operation, entered, release, _ = self.delayed(self.result(rule))
                service.set_enabled.side_effect = operation
                view.toggle_rule(rule)
                self.assertTrue(entered.wait(1))
                view.hide()
                self.parent.current_id = owner
                view.show()
                self.assertTrue(view._rule_write_pending)
                release.set()
                self.settled(view)
                self.assertEqual(view._read_owner, owner)
                self.assertTrue(view.notice.isHidden())

    def test_actor_change_without_hide_discards_old_confirmation(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            operation, entered, release, _ = self.delayed(self.result(rule))
            service.set_enabled.side_effect = operation
            view.toggle_rule(rule)
            self.assertTrue(entered.wait(1))
            self.parent.current_id = 9
            release.set()
            self.settled(view)
            self.assertEqual(view._read_owner, 9)
            self.assertTrue(view.notice.isHidden())

    def test_destroying_page_drops_delivery_not_accepted_write(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            operation, entered, release, calls = self.delayed(self.result(rule))
            service.set_enabled.side_effect = operation
            completed = view._rule_write_completed = Mock()
            view.toggle_rule(rule)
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

    def test_stale_read_cannot_release_toggle_or_render_old_rows(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            read, entered, release, _ = self.delayed([rule])
            query.side_effect = lambda: read() if query.call_count == 1 else [self.result(rule)]
            view.refresh_async()
            self.assertTrue(entered.wait(1))
            operation, write_entered, write_release, _ = self.delayed(self.result(rule))
            service.set_enabled.side_effect = operation
            view.toggle_rule(rule)
            self.assertTrue(write_entered.wait(1))
            release.set()
            self.wait(lambda: not view._reader.running)
            self.assertTrue(view._rule_write_pending)
            self.assertEqual(view.rules, [])
            write_release.set()
            self.settled(view)
            self.assertEqual(query.call_count, 2)

    def test_read_or_render_failure_after_confirmed_toggle_never_repeats_write(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            for error in (RuntimeError(fixture.PRIVATE), None):
                service.set_enabled.reset_mock()
                service.set_enabled.return_value = self.result(rule)
                query.side_effect, query.return_value = error, None
                view.toggle_rule(rule)
                self.settled(view)
                service.set_enabled.assert_called_once()
                self.assertIn(writes.TOGGLE_CONFIRMED, view.notice.text())
                self.assertIn("No se pudo actualizar", view.notice.text())

    def test_dispatch_failure_rejection_and_read_dispatch_failure_do_not_replay(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            for writer, reject in ((True, False), (True, True), (False, False)):
                service.set_enabled.reset_mock()
                service.set_enabled.return_value = self.result(rule)
                dispatch = view._rule_writer if writer else view._reader
                with patch.object(dispatch, "start", return_value=False,
                                  side_effect=None if reject else RuntimeError(fixture.PRIVATE)):
                    view.toggle_rule(rule)
                    self.settled(view)
                self.assertEqual(service.set_enabled.call_count, 0 if writer else 1)
                self.assertIn("confirmar" if writer else writes.TOGGLE_CONFIRMED, view.notice.text())
                self.assertNotIn("SELECT", view.notice.text())

    def test_identity_checks_before_action_and_at_dispatch_prevent_write(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            for values in ([9], [7, 9], [7, 7, 9], RuntimeError(fixture.PRIVATE)):
                self.parent.get_authenticated_user_id = Mock(side_effect=values)
                view.toggle_rule(rule)
                service.set_enabled.assert_not_called()
                self.assertFalse(view._rule_write_pending)
                self.assertIn("No se envió", view.notice.text())
                self.parent.get_authenticated_user_id = lambda: self.parent.current_id

    def test_real_automation_service_calculates_enable_time_and_pause_skips_calendar_read(self):
        for enabled in (False, True):
            rule = {**fixture.ROW, "version": 2, "is_enabled": enabled}
            repository = Mock()
            repository.get_rule.return_value = {**rule, "schedule_type": "once", "once_at_utc": NEXT,
                                                 "time_of_day": None, "timezone_name": None, "weekdays": []}
            repository.set_enabled.return_value = self.result(rule)
            service = AutomationService(automation_repository=repository)
            with patch.object(service, "_utc_now_naive", return_value=NOW) as clock:
                result = writes.toggle_automation(service.set_enabled, self.snapshot(False, rule))
            self.assertTrue(result[0])
            if enabled:
                clock.assert_not_called()
                repository.get_rule.assert_not_called()
                repository.set_enabled.assert_called_once_with(rule["rule_uuid"], False)
            else:
                clock.assert_called_once_with()
                repository.set_enabled.assert_called_once_with(rule["rule_uuid"], True, next_run_at=NEXT)

    def test_real_automation_expired_once_never_reaches_write(self):
        repository = Mock()
        rule = {**fixture.ROW, "is_enabled": False, "schedule_type": "once", "once_at_utc": NOW,
                "time_of_day": None, "timezone_name": None, "weekdays": []}
        repository.get_rule.return_value = rule
        service = AutomationService(automation_repository=repository)
        with patch.object(service, "_utc_now_naive", return_value=NEXT):
            result = writes.toggle_automation(service.set_enabled, self.snapshot(False, rule))
        self.assertFalse(result[0])
        self.assertEqual(result[1], "El calendario once ya venció.")
        repository.set_enabled.assert_not_called()

    def test_real_automation_repository_commits_rule_and_schedule_then_read_can_fail(self):
        for enabled in (False, True):
            connection = Mock()
            repository = AutomationRepository(connection_factory=lambda: connection)
            rule = {**fixture.ROW, "is_enabled": enabled, "schedule_type": "once", "once_at_utc": NEXT,
                    "time_of_day": None, "timezone_name": None, "weekdays": []}
            service = AutomationService(automation_repository=repository)
            reads = [rule, RuntimeError(fixture.PRIVATE)] if not enabled else [RuntimeError(fixture.PRIVATE)]
            with patch.object(repository, "_fetch_rule_by_uuid", return_value={"automation_rule_id": 12, "automation_schedule_id": 13}), \
                 patch.object(repository, "get_rule", side_effect=reads), \
                 patch.object(service, "_utc_now_naive", return_value=NOW):
                result = writes.toggle_automation(service.set_enabled, self.snapshot(False, rule))
            self.assertFalse(result[0])
            first, schedule = connection.cursor.return_value.execute.call_args_list
            self.assertEqual(first.args[1], (int(not enabled), 12))
            self.assertEqual(schedule.args[1], (None if enabled else NEXT, 13))
            connection.commit.assert_called_once_with()
            connection.rollback.assert_not_called()
            connection.close.assert_called_once_with()

    def test_real_smart_repository_change_noop_and_conflict_keep_version_contract(self):
        for initial, current, conflict in ((False, False, False), (True, True, False),
                                           (False, True, False), (True, False, False), (False, False, True)):
            connection = Mock()
            repository = SmartRuleRepository(connection_factory=lambda: connection)
            service = SmartRuleService(smart_rule_repository=repository)
            rule = _rule(is_enabled=initial, smart_rule_id=12)
            fetched = {**rule, "is_enabled": current, "version": 3 if conflict else 2}
            changed = current != (not initial)
            returned = {**rule, "is_enabled": not initial, "version": 2 + int(changed)}
            with patch.object(repository, "_fetch", return_value=fetched) as fetch, \
                 patch.object(repository, "get_rule", return_value=returned) as read:
                result = writes.toggle_smart_rule(service.set_enabled, self.snapshot(True, rule))
            fetch.assert_called_once_with(connection.cursor.return_value, rule["rule_uuid"], for_update=True)
            self.assertEqual(result[0], not conflict)
            if conflict:
                connection.rollback.assert_called_once_with()
                connection.commit.assert_not_called()
                read.assert_not_called()
                self.assertIn("La regla cambió", result[1])
            else:
                connection.commit.assert_called_once_with()
                connection.rollback.assert_not_called()
                read.assert_called_once_with(rule["rule_uuid"])
            if conflict or not changed:
                connection.cursor.return_value.execute.assert_not_called()
            else:
                connection.cursor.return_value.execute.assert_called_once()
                self.assertEqual(connection.cursor.return_value.execute.call_args.args[1], (int(not initial), 12))
            connection.close.assert_called_once_with()

    def test_real_smart_post_commit_read_failure_is_not_a_rollback_or_retry(self):
        connection = Mock()
        repository = SmartRuleRepository(connection_factory=lambda: connection)
        service = SmartRuleService(smart_rule_repository=repository)
        rule = _rule(is_enabled=False, smart_rule_id=12)
        with patch.object(repository, "_fetch", return_value=rule), \
             patch.object(repository, "get_rule", side_effect=RuntimeError(fixture.PRIVATE)):
            result = writes.toggle_smart_rule(service.set_enabled, self.snapshot(True, rule))
        self.assertFalse(result[0])
        connection.commit.assert_called_once_with()
        connection.rollback.assert_not_called()
        connection.cursor.return_value.execute.assert_called_once()
        connection.close.assert_called_once_with()

    def test_standalone_keeps_synchronous_calls_and_family_version_semantics(self):
        for versioned in (False, True):
            service = Mock()
            cls, query = (smart.SmartRuleView, "list_rules") if versioned else (automation.AutomationView, "list_automations")
            rule = _rule() if versioned else dict(fixture.ROW)
            getattr(service, query).return_value = [rule]
            view = cls(self.parent, embed=True, service=service, defer_load=False)
            self.views.append(view)
            with patch.object(view._rule_writer, "start") as dispatch:
                view.toggle_rule(rule)
            self.assert_call(versioned, service, rule)
            dispatch.assert_not_called()

    def test_reconciliation_blocks_next_toggle_and_hide_drops_old_notice(self):
        for versioned, module, view, service, rule, query in self.variants(states=(False,)):
            service.set_enabled.return_value = self.result(rule)
            read, entered, release, _ = self.delayed([self.result(rule)])
            query.side_effect = lambda: read() if query.call_count == 1 else [self.result(rule)]
            view.toggle_rule(rule)
            self.wait(entered.is_set)
            self.assertTrue(view._rule_write_pending)
            view.toggle_rule(rule)
            service.set_enabled.assert_called_once()
            view.hide()
            view.show()
            release.set()
            self.settled(view)
            self.assertTrue(view.notice.isHidden())


if __name__ == "__main__":
    unittest.main()
