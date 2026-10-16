"""Cancelable catalog preparation on actual deferred editor paths; no DB/HIL."""
import unittest
from datetime import timedelta
from threading import Event, get_ident
from time import monotonic
from unittest.mock import Mock, patch

from PyQt5.QtCore import QCoreApplication, QEvent, QSize, QTimer, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog, QPushButton, QWidget

from tests.test_smart_rule_view import SENSORS, ACTUATORS, _rule
from tests.test_visual_review import RULES, build_home, wait_for_home_reads
from views import automation_view as automation, smart_rule_view as smart
from views.rule_catalogs import RuleCatalogDialog
from views import rule_writes


DIAGNOSTIC = "SELECT private_field; private@example.invalid; password=synthetic-private"
NUTRIENTS = [{"nutrient_key": "flora_grow", "name": "Grow"}]


class RuleCatalogResponsivenessTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.parent = QWidget()
        self.parent.current_id = 7
        self.parent.get_authenticated_user_id = lambda: self.parent.current_id
        self.views, self.timers, self.releases, self.errors = [], [], [], []

    def tearDown(self):
        for timer in self.timers:
            timer.stop()
        for release in self.releases:
            release.set()
        for view in self.views:
            view.close()
            self.wait(lambda: not view._reader.running and not view._editor_catalog_reader.running
                      and not view._rule_writer.running)
            view.deleteLater()
        self.parent.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        self.app.processEvents()
        self.assertEqual(self.errors, [])

    def wait(self, predicate):
        deadline = monotonic() + 3
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def wait_write(self, view):
        self.wait(lambda: not view._rule_writer.running and not view._rule_write_pending
                  and not view._reader.running)

    def stage(self, predicate, action):
        """Poll between modal loops, never block a timer waiting for exec to return."""
        timer = QTimer(self.parent)
        self.timers.append(timer)
        deadline = monotonic() + 3
        def tick():
            try:
                if predicate():
                    timer.stop()
                    action()
                elif monotonic() >= deadline:
                    raise AssertionError("Timed out waiting for modal stage")
            except BaseException as error:
                timer.stop()
                self.errors.append(error)
                for release in self.releases:
                    release.set()
                dialog = self.app.activeModalWidget()
                if dialog is not None:
                    dialog.reject()
        timer.timeout.connect(tick)
        timer.start(5)

    def variants(self, *, defer=True):
        for module, cls, query, rule, editor in (
            (automation, automation.AutomationView, "list_automations",
             {**RULES[0], "time_of_day": timedelta(hours=8), "timezone_name": "UTC"}, automation.AutomationDialog),
            (smart, smart.SmartRuleView, "list_rules", _rule(), smart.SmartRuleDialog),
        ):
            self.parent.current_id = 7
            service, catalog = Mock(), Mock()
            getattr(service, query).return_value = [rule]
            catalog.list_actuators.return_value = ACTUATORS
            catalog.list_sensors.return_value = SENSORS
            catalog.list_nutrients.return_value = NUTRIENTS
            options = {"nutrient_repository": catalog} if module is automation else {"sensor_repository": catalog}
            view = cls(self.parent, embed=True, defer_load=defer, service=service,
                       actuator_repository=catalog, **options)
            self.views.append(view)
            view.show()
            self.wait(lambda: not view._reader.running)
            first = catalog.list_actuators if module is automation else catalog.list_sensors
            second = catalog.list_nutrients if module is automation else catalog.list_actuators
            first_rows = ACTUATORS if module is automation else SENSORS
            with self.subTest(component=module.__name__):
                yield module, view, first, second, first_rows, rule, editor

    def blocked(self, rows, *, fail=False):
        entered, release = Event(), Event()
        self.releases.append(release)
        def query(**kwargs):
            self.assertEqual(kwargs, {"active_only": True})
            entered.set()
            if not release.wait(3):
                raise TimeoutError("fixture release missing")
            if fail:
                raise RuntimeError(DIAGNOSTIC)
            return rows
        return query, entered, release

    def loader(self, view):
        return isinstance(view._active_rule_dialog, RuleCatalogDialog)

    def editor(self, view, cls):
        return isinstance(view._active_rule_dialog, cls)

    def assert_no_write(self, view):
        view.service.create_automation.assert_not_called()
        view.service.create_rule.assert_not_called()
        view.service.update_automation.assert_not_called()
        view.service.update_rule.assert_not_called()

    def test_hidden_constructors_never_query_editor_catalogs(self):
        for module, view, first, second, rows, rule, editor in self.variants():
            first.assert_not_called()
            second.assert_not_called()
            view.hide()
            first.assert_not_called()
            self.assertFalse(view._editor_catalog_reader.running)

    def test_actual_create_click_loads_catalog_and_opens_real_editor_then_cancels(self):
        for deferred in (False, True):
            for module, view, first, second, rows, rule, editor in self.variants(defer=deferred):
                opened = []
                def cancel():
                    opened.append(type(view._active_rule_dialog))
                    view._active_rule_dialog.reject()
                self.stage(lambda: self.editor(view, editor), cancel)
                button = next(button for button in view.findChildren(QPushButton)
                              if button.text() in ("Nueva automatización", "Nueva regla"))
                with patch("sys.excepthook") as unhandled:
                    QTest.mouseClick(button, Qt.LeftButton)
                    self.assertEqual(unhandled.call_count, 0)
                self.assertEqual(opened, [editor])
                self.wait(lambda: not view._editor_catalog_reader.running)
                first.assert_called_once_with(active_only=True)
                second.assert_called_once_with(active_only=True)
                self.assert_no_write(view)
                self.assertIsNone(view._active_rule_dialog)

    def test_delayed_catalog_keeps_ui_alive_queries_off_ui_and_constructs_editor_on_ui(self):
        for module, view, first, second, rows, rule, editor in self.variants():
            read, entered, release = self.blocked(rows)
            caller, workers, constructed = get_ident(), [], []
            def query(**kwargs):
                workers.append(get_ident())
                return read(**kwargs)
            first.side_effect = query
            def inspect_loading():
                self.assertTrue(view._editor_catalog_reader.running)
                self.assertFalse(view._active_rule_dialog.retry.isEnabled())
                self.assertFalse(release.is_set())
                self.assertEqual(get_ident(), caller)
                release.set()
                self.stage(lambda: self.editor(view, editor), lambda: view._active_rule_dialog.reject())
            def make(*args, **kwargs):
                constructed.append(get_ident())
                return editor(*args, **kwargs)
            self.stage(lambda: self.loader(view) and entered.is_set(), inspect_loading)
            with patch.object(module, editor.__name__, side_effect=make):
                view.create_rule()
            self.assertTrue(all(worker != caller for worker in workers))
            self.assertEqual(constructed, [caller])
            self.assert_no_write(view)

    def test_confirmed_create_preserves_payload_and_single_write(self):
        for module, view, first, second, rows, rule, editor in self.variants():
            def save():
                dialog = view._active_rule_dialog
                dialog.name.setText("Ensayo")
                dialog._validate_and_accept()
            self.stage(lambda: self.editor(view, editor), save)
            view.create_rule()
            target = view.service.create_automation if module is automation else view.service.create_rule
            self.wait_write(view)
            target.assert_called_once()
            self.assertEqual(target.call_args.kwargs["created_by_user_id"], 7)
            self.assertEqual(target.call_args.kwargs["name"], "Ensayo")
            self.assertEqual(first.call_count, 1)
            self.assertEqual(second.call_count, 1)

    def test_confirmed_edit_keeps_version_and_selected_keys(self):
        for module, view, first, second, rows, rule, editor in self.variants():
            self.stage(lambda: self.editor(view, editor), lambda: view._active_rule_dialog.accept())
            view.edit_rule(rule)
            target = view.service.update_automation if module is automation else view.service.update_rule
            self.wait_write(view)
            target.assert_called_once()
            self.assertEqual(target.call_args.args[0], rule["rule_uuid"])
            self.assertEqual(target.call_args.kwargs["actuator_key"], "fan")
            if module is smart:
                self.assertEqual(target.call_args.kwargs["expected_version"], rule["version"])
                self.assertEqual(target.call_args.kwargs["sensor_key"], rule["sensor_key"])

    def test_confirmed_create_and_edit_really_wait_for_retained_write_before_assertions(self):
        for editing in (False, True):
            for module, view, first, second, rows, rule, editor in self.variants():
                name = ("edit_automation" if editing else "create_automation") if module is automation else (
                    "edit_smart_rule" if editing else "create_smart_rule")
                original = getattr(rule_writes, name)
                entered, release = Event(), Event()
                self.releases.append(release)
                def held(*args):
                    entered.set()
                    if not release.wait(3):
                        raise AssertionError("Test WRITE not released")
                    return original(*args)
                def save():
                    dialog = view._active_rule_dialog
                    if not editing:
                        dialog.name.setText("Ensayo")
                    dialog._validate_and_accept()
                self.stage(lambda: self.editor(view, editor), save)
                with patch.object(rule_writes, name, held):
                    (view.edit_rule(rule) if editing else view.create_rule())
                    self.assertTrue(entered.wait(1))
                    target = (view.service.update_automation if module is automation else view.service.update_rule) if editing else (
                        view.service.create_automation if module is automation else view.service.create_rule)
                    target.assert_not_called()
                    self.assertTrue(view._rule_write_pending)
                    self.assertTrue(view._rule_writer.running)
                    ticks = []
                    QTimer.singleShot(0, lambda: ticks.append(get_ident()))
                    self.wait(lambda: bool(ticks))
                    self.assertEqual(ticks, [get_ident()])
                    release.set()
                    self.wait_write(view)
                target.assert_called_once()
                self.assertEqual(target.call_args.kwargs["created_by_user_id"], 7)
                self.assertEqual(target.call_args.kwargs["actuator_key"], "fan")
                if editing:
                    self.assertEqual(target.call_args.args[0], rule["rule_uuid"])
                    if module is smart:
                        self.assertEqual(target.call_args.kwargs["expected_version"], rule["version"])

    def test_cancel_drops_late_success_but_keeps_sql_slot_until_finished(self):
        for module, view, first, second, rows, rule, editor in self.variants():
            read, entered, release = self.blocked(rows)
            first.side_effect = read
            self.stage(lambda: self.loader(view) and entered.is_set(), lambda: view._active_rule_dialog.reject())
            with patch.object(module, editor.__name__, wraps=editor) as factory:
                view.create_rule()
                self.assertTrue(view._editor_catalog_reader.running)
                release.set()
                self.wait(lambda: not view._editor_catalog_reader.running)
                factory.assert_not_called()
            self.assertIsNone(view._editor_catalog_request)
            self.assertIsNone(view._active_rule_dialog)
            self.assert_no_write(view)

    def test_cancel_drops_late_error_without_opening_an_error_modal(self):
        for module, view, first, second, rows, rule, editor in self.variants():
            read, entered, release = self.blocked(rows, fail=True)
            first.side_effect = read
            self.stage(lambda: self.loader(view) and entered.is_set(), lambda: view._active_rule_dialog.reject())
            with patch.object(view, "_error") as error:
                view.create_rule()
                release.set()
                self.wait(lambda: not view._editor_catalog_reader.running)
            error.assert_not_called()
            self.assert_no_write(view)

    def test_first_query_error_has_inline_retry_no_auto_retry_and_no_partial_editor(self):
        for module, view, first, second, rows, rule, editor in self.variants():
            first.side_effect = RuntimeError(DIAGNOSTIC)
            def cancel_error():
                dialog = view._active_rule_dialog
                QTest.qWait(25)
                self.assertEqual(first.call_count, 1)
                second.assert_not_called()
                self.assertNotIn("SELECT", dialog.status.text())
                dialog.reject()
            self.stage(lambda: self.loader(view) and view._active_rule_dialog.retry.isEnabled(), cancel_error)
            with self.assertLogs("hydrobox", level="ERROR") as logs, patch.object(module, editor.__name__, wraps=editor) as factory:
                view.create_rule()
            factory.assert_not_called()
            self.assertNotIn("SELECT", repr(logs.output))
            self.assert_no_write(view)

    def test_second_query_error_never_constructs_a_half_loaded_editor(self):
        for module, view, first, second, rows, rule, editor in self.variants():
            second.side_effect = RuntimeError(DIAGNOSTIC)
            self.stage(lambda: self.loader(view) and view._active_rule_dialog.retry.isEnabled(), lambda: view._active_rule_dialog.reject())
            with self.assertLogs("hydrobox", level="ERROR"), patch.object(module, editor.__name__, wraps=editor) as factory:
                view.create_rule()
            factory.assert_not_called()
            self.assertEqual(first.call_count, 1)
            self.assert_no_write(view)

    def test_explicit_retry_recovers_after_invalid_none_snapshot(self):
        for module, view, first, second, rows, rule, editor in self.variants():
            first.return_value = None
            def retry():
                first.return_value = rows
                view._active_rule_dialog.retry.click()
                self.stage(lambda: self.editor(view, editor), lambda: view._active_rule_dialog.reject())
            self.stage(lambda: self.loader(view) and view._active_rule_dialog.retry.isEnabled(), retry)
            with self.assertLogs("hydrobox", level="ERROR"):
                view.create_rule()
            self.assertEqual(first.call_count, 2)
            self.assert_no_write(view)

    def test_empty_catalogs_are_normal_and_existing_form_validation_prevents_save(self):
        for module, view, first, second, rows, rule, editor in self.variants():
            first.return_value = second.return_value = []
            def check():
                dialog = view._active_rule_dialog
                dialog.name.setText("Ensayo")
                dialog._validate_and_accept()
                self.assertTrue(dialog.isVisible())
                self.assertIn("No hay", dialog.validation_message.text())
                dialog.reject()
            self.stage(lambda: self.editor(view, editor), check)
            view.create_rule()
            self.assert_no_write(view)

    def test_repeated_loading_requests_coalesce_without_overlapping_sql(self):
        for module, view, first, second, rows, rule, editor in self.variants():
            read, entered, release = self.blocked(rows)
            first.side_effect = read
            def request_again():
                dialog = view._active_rule_dialog
                for _ in range(5):
                    dialog.request()
                self.assertEqual(first.call_count, 1)
                first.side_effect = None
                release.set()
                self.stage(lambda: self.editor(view, editor), lambda: view._active_rule_dialog.reject())
            self.stage(lambda: self.loader(view) and entered.is_set(), request_again)
            view.create_rule()
            self.assertEqual(first.call_count, 2)
            self.assert_no_write(view)

    def test_reopen_while_old_query_runs_waits_then_uses_new_catalog_only(self):
        for module, view, first, second, rows, rule, editor in self.variants():
            read, entered, release = self.blocked(rows)
            first.side_effect = read
            self.stage(lambda: self.loader(view) and entered.is_set(), lambda: view._active_rule_dialog.reject())
            view.create_rule()
            first.side_effect = None
            first.return_value = [{**rows[0], "name": "Catálogo nuevo"}]
            def release_old():
                self.assertEqual(first.call_count, 1)
                release.set()
                def check():
                    dialog = view._active_rule_dialog
                    combo = dialog.actuator if module is automation else dialog.sensor
                    self.assertIn("Catálogo nuevo", combo.currentText())
                    dialog.reject()
                self.stage(lambda: self.editor(view, editor), check)
            self.stage(lambda: self.loader(view), release_old)
            view.create_rule()
            self.assertEqual(first.call_count, 2)
            self.assert_no_write(view)

    def test_session_change_during_query_rejects_preparation_and_never_opens_editor(self):
        for module, view, first, second, rows, rule, editor in self.variants():
            read, entered, release = self.blocked(rows)
            first.side_effect = read
            def change():
                self.parent.current_id = 8
                release.set()
            self.stage(lambda: self.loader(view) and entered.is_set(), change)
            with self.assertLogs("hydrobox", level="ERROR"), patch.object(module, editor.__name__, wraps=editor) as factory:
                view.create_rule()
            factory.assert_not_called()
            self.assertIn("No se envió", view.notice.text())
            self.assert_no_write(view)

    def test_page_hide_cancels_loader_and_late_data_cannot_open_editor(self):
        for module, view, first, second, rows, rule, editor in self.variants():
            read, entered, release = self.blocked(rows)
            first.side_effect = read
            self.stage(lambda: self.loader(view) and entered.is_set(), view.hide)
            with patch.object(module, editor.__name__, wraps=editor) as factory:
                view.create_rule()
                release.set()
                self.wait(lambda: not view._editor_catalog_reader.running)
            factory.assert_not_called()
            self.assertFalse(view._accept_reads)
            self.assert_no_write(view)

    def test_loaded_editor_keeps_second_session_guard_before_write(self):
        for module, view, first, second, rows, rule, editor in self.variants():
            def accept_as_other():
                self.parent.current_id = 8
                view._active_rule_dialog.name.setText("Vieja intención")
                view._active_rule_dialog.accept()
            self.stage(lambda: self.editor(view, editor), accept_as_other)
            with self.assertLogs("hydrobox", level="ERROR"):
                view.create_rule()
            self.assert_no_write(view)

    def test_loader_accept_failure_is_bounded_and_never_retries_query_or_write(self):
        for module, view, first, second, rows, rule, editor in self.variants():
            read, entered, release = self.blocked(rows)
            first.side_effect = read
            def fail_accept():
                dialog = view._active_rule_dialog
                dialog.accept = Mock(side_effect=RuntimeError(DIAGNOSTIC))
                release.set()
                def cancel():
                    self.assertEqual(first.call_count, 1)
                    dialog.reject()
                self.stage(lambda: dialog.retry.isEnabled(), cancel)
            self.stage(lambda: self.loader(view) and entered.is_set(), fail_accept)
            with self.assertLogs("hydrobox", level="ERROR"):
                view.create_rule()
            self.assert_no_write(view)

    def test_actual_home_close_detaches_pending_catalog_and_worker_role_has_no_editor(self):
        with build_home(QSize(1536, 864)) as home:
            home.change_view(6)
            wait_for_home_reads(home)
            view = home.automation_widget
            read, entered, release = self.blocked(ACTUATORS)
            self.stage(lambda: self.loader(view) and entered.is_set(), home.close)
            with patch.object(view.actuator_repository, "list_actuators", side_effect=read), \
                 patch.object(view.nutrient_repository, "list_nutrients", return_value=NUTRIENTS), \
                 patch.object(view.service, "create_automation") as create:
                view.create_rule()
                self.assertTrue(view._editor_catalog_reader.running)
                release.set()
                self.wait(lambda: not view._editor_catalog_reader.running)
                create.assert_not_called()
            self.assertIsNone(view._active_rule_dialog)
        with build_home(QSize(1536, 864), is_admin=False) as home:
            self.assertFalse(hasattr(home, "automation_widget"))


if __name__ == "__main__":
    unittest.main()
