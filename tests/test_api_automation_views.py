"""Optional Automation API page/editor; synthetic transport and Qt, no DB."""
from copy import deepcopy
from threading import Event, get_ident
from time import monotonic
import unittest
from unittest.mock import Mock, patch

from PyQt5.QtCore import QCoreApplication, QEvent, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLabel, QMessageBox, QPushButton, QTableWidget, QWidget

from controllers.api_automation_controller import APIAutomationController
from services.api_automation_source import APIAutomationSource
from services.api_client import APIError
from tests.test_api_automation_writes import AutomationWriteFixture
from tests.test_api_automations import RULE
from tests.test_api_automation_history import HISTORY
from tests.test_api_catalogs import ACTUATOR, NUTRIENT
from tests.test_api_monitoring import OTHER_UUID, page
from tests.test_camera_api import KEY_UUID
from views.automation_view import AutomationDialog, AutomationView
from views.rule_history import RuleExecutionHistoryDialog


class APIAutomationViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.f = AutomationWriteFixture()
        self.f.identity['scopes'].append('catalog:read')
        self.f.session.invalidate()
        self.f.session.sign_in('api@example.invalid', 'synthetic-password')
        self.f.transport.request.reset_mock()
        self.source = APIAutomationSource(self.f.session)
        self.controller = APIAutomationController(self.f.session)
        self.actuators = [{**deepcopy(ACTUATOR), 'actuator_key': 'fan', 'actuator_type': 'fan'},
                          {**deepcopy(ACTUATOR), 'actuator_key': 'flora_grow_pump', 'actuator_type': 'dosing_pump'}]
        self.nutrients = [deepcopy(NUTRIENT)]
        self.pages = None
        self.list_hook = None
        self.history_pages, self.history_hook = None, None
        self.timers, self.history_errors = [], []
        self.threads, self.widgets, self.releases = [], [], []
        original = self.f.request
        def request(method, url, **kwargs):
            self.threads.append(get_ident())
            if method == 'GET' and url.endswith('/automation-executions'):
                value = self.history_pages.pop(0) if self.history_pages else page([deepcopy(HISTORY)])
                if self.history_hook:
                    self.history_hook()
                if isinstance(value, Exception):
                    raise value
                return value
            if '/catalogs/' in url:
                return deepcopy(self.actuators if url.endswith('/actuators') else self.nutrients)
            if method == 'GET' and url.endswith('/automations'):
                if self.list_hook:
                    self.list_hook()
                if self.pages:
                    value = self.pages.pop(0)
                    if isinstance(value, Exception):
                        raise value
                    return value
                return page(list(deepcopy(self.f.rules).values()))
            return original(method, url, **kwargs)
        self.f.transport.request.side_effect = request
        self.parent = QWidget()
        self.parent.get_authenticated_user_id = Mock(side_effect=AssertionError('No Core actor'))
        for target in ('AutomationService', 'ActuatorRepository', 'NutrientRepository'):
            guard = patch('views.automation_view.' + target, side_effect=AssertionError('No Core construction'))
            guard.start()
            self.addCleanup(guard.stop)

    def tearDown(self):
        for timer in self.timers:
            timer.stop()
        for release in self.releases:
            release.set()
        for view in self.widgets:
            view.close()
        self.wait(lambda: not self.controller.busy and all(
            not w._reader.running and not w._execution_history_reader.running for w in self.widgets))
        for view in self.widgets:
            view.deleteLater()
        self.controller.deleteLater()
        self.parent.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def wait(self, condition):
        deadline = monotonic() + 5
        while not condition() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(condition(), [
            dict(status=view._read_status, reading=view._reader.running,
                 visible=view.isVisible(), accepting=view._accept_reads,
                 queued=view._read_again, generation=view._read_generation)
            for view in self.widgets
        ])

    def view(self, writer=True):
        view = AutomationView(self.parent, embed=True, api_source=self.source,
                              api_controller=self.controller if writer else None)
        self.widgets.append(view)
        view.show()
        self.wait(lambda: not view._reader.running and view._read_status in ('ready', 'error'))
        return view

    def edit_dialog(self, mutate):
        errors = []
        def execute(dialog):
            try:
                mutate(dialog)
            except Exception as error:
                errors.append(error)
                return dialog.Rejected
            return dialog.Accepted
        return patch.object(AutomationDialog, 'exec_', execute), errors

    def history_calls(self):
        return [call for call in self.f.transport.request.call_args_list
                if call.args[1].endswith('/automation-executions')]

    def history_stage(self, view, condition, action):
        timer = QTimer(self.parent)
        self.timers.append(timer)
        deadline = monotonic() + 4
        def tick():
            try:
                if condition():
                    timer.stop()
                    action()
                elif monotonic() >= deadline:
                    raise AssertionError('API history stage timeout')
            except BaseException as error:
                timer.stop()
                self.history_errors.append(error)
                for release in self.releases:
                    release.set()
                view._close_rule_dialogs()
        timer.timeout.connect(tick)
        timer.start(5)

    def history_status(self, view, state):
        return (isinstance(view._history_dialog, RuleExecutionHistoryDialog)
                and view._history_dialog.read_status == state and not view._execution_history_reader.running)

    def inspect_history(self, view, inspect, rule=None):
        self.history_stage(view, lambda: self.history_status(view, 'ready'), inspect)
        view.show_history(rule)
        self.assertEqual(self.history_errors, [])
        self.assertIsNone(view._active_rule_dialog)

    def test_history_uses_registered_action_and_uuid_not_current_rule_name_or_action(self):
        self.f.rules[KEY_UUID]['name'] = 'Current edited name'
        self.f.rules[KEY_UUID]['action'] = {**RULE['action'], 'target_state': 1}
        view = self.view()
        rule = view.rules[0]
        def inspect():
            dialog = view._history_dialog
            table = dialog.findChild(QTableWidget)
            self.assertEqual(table.horizontalHeaderItem(1).text(), 'Regla (UUID)')
            self.assertEqual(table.item(0, 1).text(), KEY_UUID)
            self.assertIn('Apagar', table.item(0, 2).text())
            self.assertEqual(dialog.windowTitle(), 'Historial')
            heading, = (label.text() for label in dialog.findChildren(QLabel) if label.property('uiRole') == 'pageTitle')
            self.assertEqual(heading, 'Historial')
            self.assertIn('200', dialog.notice.text())
            self.assertEqual(table.editTriggers(), QTableWidget.NoEditTriggers)
            self.assertIn('no significa ejecución confirmada', table.item(0, 3).toolTip())
            dialog.reject()
        self.inspect_history(view, inspect, rule)
        self.assertEqual(self.history_calls()[0].kwargs['query'],
                         {'limit': 100, 'rule_uuid': KEY_UUID, 'projection': 'history'})
        self.assertTrue(all(thread != get_ident() for thread in self.threads))
        self.assertFalse(self.f.calls('POST') + self.f.calls('PATCH') + self.f.calls('DELETE'))

    def test_global_history_does_not_filter_against_present_rule_list(self):
        self.history_pages = [page([{**HISTORY, 'rule_uuid': OTHER_UUID}])]
        view = self.view()
        def inspect():
            table = view._history_dialog.findChild(QTableWidget)
            self.assertEqual(table.item(0, 1).text(), OTHER_UUID)
            view._history_dialog.reject()
        self.inspect_history(view, inspect)
        self.assertNotIn('rule_uuid', self.history_calls()[0].kwargs['query'])

    def test_operator_without_writer_can_read_history(self):
        self.f.identity['role_key'] = 'operator'
        view = self.view(writer=False)
        self.assertTrue(view.history_button.isEnabled())
        self.assertFalse(view.create_button.isEnabled())
        self.inspect_history(view, lambda: view._history_dialog.reject())
        self.assertEqual(len(self.history_calls()), 1)

    def test_history_amount_and_seconds_are_original_units(self):
        self.history_pages = [page([
            {**HISTORY, 'action': {'actuator_key': 'fan', 'action_key': 'run_for', 'duration_seconds': 123}},
            {**HISTORY, 'execution_uuid': KEY_UUID, 'action': {'actuator_key': 'flora_grow_pump',
                'action_key': 'nutrient_dose', 'nutrient_key': 'flora_grow', 'amount_ml': 1.125}},
        ])]
        view = self.view()
        def inspect():
            table = view._history_dialog.findChild(QTableWidget)
            self.assertIn('123 segundos', table.item(0, 2).text())
            self.assertIn('1.125 ml de flora_grow', table.item(1, 2).text())
            view._history_dialog.reject()
        self.inspect_history(view, inspect)

    def test_history_error_and_render_failure_recover_by_existing_timer_without_manual_refresh(self):
        for render_failure in (False, True):
            view = self.view()
            view._auto_refresh_timer.stop()
            if not render_failure:
                self.history_pages = [APIError('unavailable')]
            original = RuleExecutionHistoryDialog.set_rows
            fail_once = [render_failure]
            def render(dialog, rows):
                if fail_once and fail_once.pop():
                    raise RuntimeError('private diagnostic')
                return original(dialog, rows)
            def failed():
                dialog = view._history_dialog
                self.assertIsNone(dialog.rows)
                self.assertIn('automáticamente', dialog.notice.text())
                self.assertNotIn('private', dialog.notice.text())
                view._auto_refresh_timer.setInterval(20)
                view._auto_refresh_timer.start()
                self.history_stage(view, lambda: self.history_status(view, 'ready'), lambda: view._history_dialog.reject())
            self.history_stage(view, lambda: self.history_status(view, 'error'), failed)
            with patch.object(RuleExecutionHistoryDialog, 'set_rows', render), self.assertLogs('hydrobox', level='ERROR'):
                view.show_history()
            self.assertEqual(self.history_errors, [])
            view._auto_refresh_timer.stop()

    def test_unchanged_background_poll_preserves_table_and_does_not_need_refresh_click(self):
        view = self.view()
        view._auto_refresh_timer.stop()
        def inspect():
            dialog = view._history_dialog
            table = dialog.findChild(QTableWidget)
            before = len(self.history_calls())
            view._poll_rules()
            def refreshed():
                self.assertIs(dialog.findChild(QTableWidget), table)
                dialog.reject()
            self.history_stage(view, lambda: self.history_status(view, 'ready')
                               and len(self.history_calls()) > before, refreshed)
        self.inspect_history(view, inspect)

    def test_slow_history_keeps_qt_alive_and_late_logout_discards_delivery(self):
        view = self.view()
        entered, release = Event(), Event()
        self.releases.append(release)
        def hold():
            entered.set()
            release.wait(3)
        self.history_hook = hold
        def invalidate():
            self.assertTrue(view._execution_history_reader.running)
            self.assertIsNone(view._history_dialog.rows)
            self.f.session.invalidate()
            release.set()
        self.history_stage(view, lambda: entered.is_set(), invalidate)
        with patch.object(view, '_error'):
            view.show_history()
        self.assertEqual(self.history_errors, [])
        self.wait(lambda: not view._execution_history_reader.running)
        self.assertIsNone(view._history_dialog)

    def test_closing_history_discards_late_result_without_invalidating_login(self):
        view = self.view()
        entered, release = Event(), Event()
        self.releases.append(release)
        self.history_hook = lambda: (entered.set(), release.wait(3))
        self.history_stage(view, lambda: entered.is_set(), lambda: view._history_dialog.reject())
        view.show_history()
        self.assertEqual(self.history_errors, [])
        self.assertIsNotNone(self.f.session.principal)
        release.set()
        self.wait(lambda: not view._execution_history_reader.running)
        self.assertIsNone(view._history_dialog)

    def test_history_filter_is_captured_before_external_rule_dict_changes(self):
        view = self.view()
        rule = dict(view.rules[0])
        entered, release = Event(), Event()
        self.releases.append(release)
        self.history_hook = lambda: (entered.set(), release.wait(3))
        def change():
            rule['rule_uuid'] = OTHER_UUID
            release.set()
            self.history_stage(view, lambda: self.history_status(view, 'ready'), lambda: view._history_dialog.reject())
        self.history_stage(view, lambda: entered.is_set(), change)
        view.show_history(rule)
        self.assertEqual(self.history_errors, [])
        self.assertTrue(all(call.kwargs['query']['rule_uuid'] == KEY_UUID for call in self.history_calls()))

    def test_reopened_history_waits_for_old_slot_and_never_adopts_its_rows(self):
        view = self.view()
        entered, release = Event(), Event()
        self.releases.append(release)
        self.history_hook = lambda: (entered.set(), release.wait(3))
        self.history_stage(view, lambda: entered.is_set(), lambda: view._history_dialog.reject())
        view.show_history()
        self.assertTrue(view._execution_history_reader.running)
        self.history_hook = None
        self.history_pages = [page([{**HISTORY, 'rule_uuid': OTHER_UUID}])]
        def reopen():
            self.assertIsNone(view._history_dialog.rows)
            release.set()
            def inspect():
                self.assertEqual(view._history_dialog.findChild(QTableWidget).item(0, 1).text(), OTHER_UUID)
                view._history_dialog.reject()
            self.history_stage(view, lambda: self.history_status(view, 'ready'), inspect)
        self.history_stage(view, lambda: view._history_dialog is not None, reopen)
        view.show_history()
        self.assertEqual(self.history_errors, [])

    def test_page_uses_shared_api_off_qt_without_core_and_disables_unported_actions(self):
        view = self.view()
        self.assertEqual(len(view.rules), 1)
        self.assertEqual(view.total_stat.value_label.text(), '1')
        self.assertEqual(view.next_stat.value_label.text(), 'No informada por API')
        self.assertTrue(view.create_button.isEnabled())
        buttons = {b.text(): b for b in view.rules_container.findChildren(QPushButton)}
        self.assertTrue(buttons['Editar'].isEnabled())
        self.assertTrue(buttons['Historial'].isEnabled())
        self.assertTrue(view.history_button.isEnabled())
        for text in ('Duplicar', 'Eliminar'):
            self.assertTrue(buttons[text].isEnabled())
        for text in ('Activar',):
            self.assertFalse(buttons[text].isEnabled())
        self.assertTrue(all(t != get_ident() for t in self.threads))
        self.parent.get_authenticated_user_id.assert_not_called()

    def test_next_execution_displays_local_date_and_time(self):
        self.f.rules[KEY_UUID].update({
            'is_enabled': True,
            'next_run_at': '2026-10-27T14:30:00.000000Z',
        })
        view = self.view()
        self.assertEqual(view.next_stat.value_label.text(), '27/10/2026 08:30')
        self.assertEqual(view._next_label(view.rules[0]), '27/10/2026 08:30')

    def test_reader_without_writer_and_operator_are_read_only(self):
        view = self.view(writer=False)
        self.assertFalse(view.create_button.isEnabled())
        self.f.identity['role_key'] = 'operator'
        other = self.view()
        self.assertFalse(other.create_button.isEnabled())
        self.assertFalse(self.f.calls('POST'))

    def test_mismatched_session_is_rejected_before_core_or_network(self):
        other = AutomationWriteFixture()
        writer = APIAutomationController(other.session)
        with self.assertRaises(ValueError):
            AutomationView(self.parent, api_source=self.source, api_controller=writer)
        writer.deleteLater()

    def test_full_cursor_read_no_partial_success_on_duplicate_or_late_error(self):
        self.pages = [page([deepcopy(RULE)], True, 'next'), page([{**deepcopy(RULE), 'rule_uuid': OTHER_UUID}])]
        snapshot = self.source.snapshot(expected_generation=self.f.session.generation)
        self.assertEqual(len(snapshot.rules), 2)
        for last in (APIError('unavailable'), page([deepcopy(RULE)])):
            self.pages = [page([deepcopy(RULE)], True, 'next'), last]
            with self.assertRaises(APIError):
                self.source.snapshot(expected_generation=self.f.session.generation)

    def test_repeated_cursor_and_empty_continuation_fail_without_loop(self):
        self.pages = [page([deepcopy(RULE)], True, 'a'),
                      page([{**deepcopy(RULE), 'rule_uuid': OTHER_UUID}], True, 'b'),
                      page([], True, 'a')]
        with self.assertRaises(APIError):
            self.source.snapshot(expected_generation=self.f.session.generation)

    def test_late_read_error_is_not_empty_and_existing_poll_recovers(self):
        self.pages = [page([deepcopy(RULE)], True, 'next'), APIError('unavailable')]
        view = self.view()
        self.assertEqual(view.rules, [])
        self.assertEqual(view.total_stat.value_label.text(), '—')
        view._poll_rules()
        self.wait(lambda: view._read_status == 'ready' and not view._reader.running)
        self.assertEqual(len(view.rules), 1)

    def test_create_button_opens_existing_editor_and_posts_paused_without_actor_or_retry(self):
        view = self.view()
        manager, errors = self.edit_dialog(lambda dialog: dialog.name.setText('API nueva'))
        with manager:
            view.create_button.click()
        self.wait(lambda: not self.controller.busy and not view._reader.running and len(view.rules) == 2)
        self.assertEqual(errors, [])
        self.assertEqual(len(self.f.calls('POST')), 1)
        payload = self.f.calls('POST')[0].kwargs['payload']
        self.assertEqual(payload['name'], 'API nueva')
        self.assertNotIn('created_by_user_id', payload)
        self.assertFalse(self.controller.result.registered.is_enabled)

    def test_name_only_patch_preserves_schedule_precision_and_version(self):
        self.f.rules[KEY_UUID]['schedule'] = {'schedule_type': 'once',
            'once_at': '2026-10-22T08:30:12.123456Z', 'misfire_grace_seconds': 300}
        view = self.view()
        manager, errors = self.edit_dialog(lambda dialog: dialog.name.setText('Solo nombre'))
        with manager:
            view.edit_rule(view.rules[0])
        self.wait(lambda: not self.controller.busy and not view._reader.running)
        self.assertEqual(errors, [])
        patch_call = self.f.calls('PATCH')[0]
        self.assertEqual(patch_call.kwargs['payload'], {'name': 'Solo nombre'})
        self.assertEqual(patch_call.kwargs['headers'], {'If-Match': '"7"'})
        self.assertEqual(self.f.rules[KEY_UUID]['schedule']['once_at'], '2026-10-22T08:30:12.123456Z')

    def test_no_change_or_cancel_does_not_write(self):
        view = self.view()
        manager, _ = self.edit_dialog(lambda dialog: None)
        with manager:
            view.edit_rule(view.rules[0])
        self.wait(lambda: not view._reader.running)
        with patch.object(AutomationDialog, 'exec_', return_value=AutomationDialog.Rejected):
            view.create_rule()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(self.f.calls('POST') + self.f.calls('PATCH'), [])

    def test_nutrient_ml_three_decimals_maps_associated_pump_without_duration(self):
        view = self.view()
        def mutate(dialog):
            dialog.name.setText('Dosis API')
            dialog.action.setCurrentIndex(dialog.action.findData('nutrient_dose'))
            dialog.amount.setValue(1.125)
        manager, errors = self.edit_dialog(mutate)
        with manager:
            view.create_rule()
        self.wait(lambda: not self.controller.busy and not view._reader.running)
        self.assertEqual(errors, [])
        action = self.f.calls('POST')[0].kwargs['payload']['action']
        self.assertEqual(action['amount_ml'], 1.125)
        self.assertEqual(action['actuator_key'], 'flora_grow_pump')
        self.assertNotIn('duration_seconds', action)

    def test_stale_version_rejected_without_overwrite_then_automatic_read(self):
        view = self.view()
        self.f.rules[KEY_UUID].update(version=8, name='Otra edición')
        manager, _ = self.edit_dialog(lambda dialog: dialog.name.setText('Vieja'))
        with manager:
            view.edit_rule(view.rules[0])
        self.wait(lambda: not self.controller.busy and not view._reader.running)
        self.assertEqual(self.f.rules[KEY_UUID]['name'], 'Otra edición')
        self.assertEqual(len(self.f.calls('PATCH')), 1)
        self.assertEqual(view.rules[0]['version'], 8)
        self.assertIn('No se sobrescribió', view.notice.text())

    def test_hide_during_write_detaches_ui_but_keeps_reconciliation_and_login(self):
        view = self.view()
        entered, release = Event(), Event()
        self.releases.append(release)
        def block(row):
            entered.set()
            release.wait(4)
            return row
        self.f.write_hook = block
        manager, _ = self.edit_dialog(lambda dialog: dialog.name.setText('Pendiente'))
        with manager:
            view.create_rule()
        self.wait(entered.is_set)
        view.hide()
        self.assertTrue(self.controller.busy)
        release.set()
        self.wait(lambda: not self.controller.busy and not view._reader.running)
        self.assertIsNotNone(self.f.session.principal)
        self.assertEqual(view.rules, [])
        self.assertIsNone(self.controller.result)
        self.assertEqual(len(self.f.calls('POST')), 1)
        self.assertTrue(self.f.calls('GET'))

    def test_old_account_read_cannot_repopulate_view(self):
        entered, release = Event(), Event()
        self.releases.append(release)
        def block():
            entered.set()
            release.wait(4)
        self.list_hook = block
        view = AutomationView(self.parent, embed=True, api_source=self.source, api_controller=self.controller)
        self.widgets.append(view)
        view.show()
        self.wait(entered.is_set)
        self.f.session.invalidate()
        release.set()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(view.rules, [])
        self.assertFalse(view.create_button.isEnabled())

    def test_editor_revalidates_account_after_modal_before_any_write(self):
        view = self.view()
        def mutate(dialog):
            dialog.name.setText('No enviar')
            self.f.session.invalidate()
        manager, _ = self.edit_dialog(mutate)
        with manager, patch.object(view, '_error'):
            view.create_rule()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(self.f.calls('POST'), [])

    def test_disabled_api_methods_never_reach_core(self):
        view = self.view()
        for method in (view.toggle_rule,):
            method(view.rules[0])
            self.wait(lambda: not view._reader.running)
        self.assertEqual(self.f.calls('POST') + self.f.calls('PATCH') + self.f.calls('DELETE'), [])

    def test_duplicate_selected_definition_is_paused_with_new_uuid_without_changing_original(self):
        self.f.rules[KEY_UUID].update(name='A' * 100, is_enabled=True)
        view = self.view()
        view.duplicate_rule(view.rules[0])
        self.wait(lambda: not self.controller.busy and not view._reader.running and len(view.rules) == 2)
        payload = self.f.calls('POST')[0].kwargs['payload']
        self.assertEqual(payload['name'], 'A' * 92 + ' (copia)')
        self.assertNotEqual(payload['rule_uuid'], KEY_UUID)
        self.assertNotIn('is_enabled', payload)
        self.assertEqual(payload['action'], RULE['action'])
        self.assertEqual(payload['schedule'], RULE['schedule'])
        self.assertFalse(self.f.rules[payload['rule_uuid']]['is_enabled'])
        self.assertTrue(self.f.rules[KEY_UUID]['is_enabled'])
        self.assertEqual(self.f.calls('PATCH') + self.f.calls('DELETE'), [])

    def test_duplicate_keeps_stored_pump_ml_and_once_subseconds_without_editor_catalog_remapping(self):
        action = {'actuator_key': 'flora_grow_pump', 'action_key': 'nutrient_dose',
                  'nutrient_key': 'flora_grow', 'amount_ml': 1.125}
        schedule = {'schedule_type': 'once', 'once_at': '2030-01-01T12:00:00.123456Z', 'misfire_grace_seconds': 30}
        self.f.rules[KEY_UUID].update(action=action, schedule=schedule)
        view = self.view()
        view.duplicate_rule(view.rules[0])
        self.wait(lambda: not self.controller.busy and not view._reader.running and len(view.rules) == 2)
        payload = self.f.calls('POST')[0].kwargs['payload']
        self.assertEqual((payload['action'], payload['schedule']), (action, schedule))

    def test_delete_cancel_has_no_write_and_confirm_uses_displayed_version_then_refreshes_automatically(self):
        view = self.view()
        rule = dict(view.rules[0])
        with patch('views.automation_view.exec_message_box', return_value=QMessageBox.No):
            view.delete_rule(rule)
        self.wait(lambda: not view._reader.running)
        self.assertEqual(self.f.calls('DELETE'), [])
        with patch('views.automation_view.exec_message_box', return_value=QMessageBox.Yes):
            view.delete_rule(rule)
        self.wait(lambda: not self.controller.busy and not view._reader.running and view._read_status == 'ready')
        self.assertEqual(view.rules, [])
        self.assertEqual(self.f.calls('DELETE')[0].kwargs['headers'], {'If-Match': '"7"'})
        self.assertIn('historial se conserva', view.notice.text())

    def test_delete_session_change_during_confirmation_cannot_mutate_new_account(self):
        view = self.view()
        def confirm(*_args, **_kwargs):
            self.f.session.invalidate()
            return QMessageBox.Yes
        with patch('views.automation_view.exec_message_box', confirm), patch.object(view, '_error'):
            view.delete_rule(view.rules[0])
        self.wait(lambda: not self.controller.busy and not view._reader.running)
        self.assertEqual(self.f.calls('DELETE'), [])

    def test_delete_conflict_keeps_newer_rule_and_lost_response_does_not_become_confirmed_after_empty_list(self):
        view = self.view()
        self.f.rules[KEY_UUID]['version'] = 8
        with patch('views.automation_view.exec_message_box', return_value=QMessageBox.Yes):
            view.delete_rule(view.rules[0])
        self.wait(lambda: not self.controller.busy and not view._reader.running and view._read_status == 'ready')
        self.assertEqual(view.rules[0]['version'], 8)
        self.assertIn('No se sobrescribió', view.notice.text())
        self.f.write_hook = lambda _row: (_ for _ in ()).throw(APIError('unavailable'))
        with patch('views.automation_view.exec_message_box', return_value=QMessageBox.Yes):
            view.delete_rule(view.rules[0])
        self.wait(lambda: not self.controller.busy and not view._reader.running and view._read_status == 'ready')
        self.assertEqual(view.rules, [])
        self.assertIn('No se pudo confirmar la eliminación', view.notice.text())
        self.assertEqual(len(self.f.calls('DELETE')), 2)

    def test_operator_without_writer_cannot_duplicate_or_delete_even_by_direct_method(self):
        view = self.view(writer=False)
        rule = dict(view.rules[0])
        for method in (view.duplicate_rule, view.delete_rule):
            with patch('views.automation_view.exec_message_box') as confirmation:
                method(rule)
            self.wait(lambda: not view._reader.running)
            confirmation.assert_not_called()
        self.assertEqual(self.f.calls('POST') + self.f.calls('DELETE'), [])

    def test_render_failure_is_not_success_and_poll_recovers(self):
        view = self.view()
        with patch.object(view, '_render_rules', side_effect=RuntimeError('private SQL token')):
            view.refresh_async()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(view._read_status, 'error')
        self.assertNotIn('private', view.notice.text())
        view._poll_rules()
        self.wait(lambda: not view._reader.running and view._read_status == 'ready')

    def test_timeout_is_not_replayed_or_shown_as_success_after_automatic_list_read(self):
        view = self.view()
        self.f.write_hook = lambda row: (_ for _ in ()).throw(APIError('unavailable'))
        manager, _ = self.edit_dialog(lambda dialog: dialog.name.setText('Incierta'))
        with manager:
            view.create_rule()
        self.wait(lambda: not self.controller.busy and not view._reader.running)
        self.assertEqual(len(self.f.calls('POST')), 1)
        self.assertEqual(self.controller.result.write_status, 'unconfirmed')
        self.assertIn('No se pudo confirmar', view.notice.text())
        self.assertEqual(len(view.rules), 2)

    def test_ambiguous_nutrient_pump_mapping_is_rejected_not_guessed(self):
        self.nutrients.append({**deepcopy(NUTRIENT), 'nutrient_key': 'flora_micro'})
        with self.assertRaises(APIError):
            self.source.editor_catalogs(expected_generation=self.f.session.generation)

    def test_account_change_poll_closes_real_editor_without_write(self):
        view = self.view()
        def invalidate():
            self.f.session.invalidate()
            view._poll_rules()
        # First modal is the catalog loader, then the real editor. Wait until
        # the editor is visible instead of assuming a network duration.
        timer = QTimer(view)
        timer.setInterval(5)
        def when_editor_open():
            if isinstance(view._active_rule_dialog, AutomationDialog):
                timer.stop()
                invalidate()
        timer.timeout.connect(when_editor_open)
        timer.start()
        safety = QTimer(view)
        safety.setSingleShot(True)
        safety.timeout.connect(view._close_rule_dialogs)
        safety.start(2000)
        with patch.object(view, '_error'):
            view.create_rule()
        timer.stop()
        safety.stop()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(self.f.calls('POST'), [])
        self.assertIsNone(view._active_rule_dialog)
