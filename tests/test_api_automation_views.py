"""Optional Automation API page/editor; synthetic transport and Qt, no DB."""
from copy import deepcopy
from threading import Event, get_ident
from time import monotonic
import unittest
from unittest.mock import Mock, patch

from PyQt5.QtCore import QCoreApplication, QEvent, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QPushButton, QWidget

from controllers.api_automation_controller import APIAutomationController
from services.api_automation_source import APIAutomationSource
from services.api_client import APIError
from tests.test_api_automation_writes import AutomationWriteFixture
from tests.test_api_automations import RULE
from tests.test_api_catalogs import ACTUATOR, NUTRIENT
from tests.test_api_monitoring import OTHER_UUID, page
from tests.test_camera_api import KEY_UUID
from views.automation_view import AutomationDialog, AutomationView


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
        self.threads, self.widgets, self.releases = [], [], []
        original = self.f.request
        def request(method, url, **kwargs):
            self.threads.append(get_ident())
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
        for release in self.releases:
            release.set()
        for view in self.widgets:
            view.close()
        self.wait(lambda: not self.controller.busy and all(not w._reader.running for w in self.widgets))
        for view in self.widgets:
            view.deleteLater()
        self.controller.deleteLater()
        self.parent.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def wait(self, condition):
        deadline = monotonic() + 5
        while not condition() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(condition())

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

    def test_page_uses_shared_api_off_qt_without_core_and_disables_unported_actions(self):
        view = self.view()
        self.assertEqual(len(view.rules), 1)
        self.assertEqual(view.total_stat.value_label.text(), '1')
        self.assertEqual(view.next_stat.value_label.text(), 'No informada por API')
        self.assertTrue(view.create_button.isEnabled())
        buttons = {b.text(): b for b in view.rules_container.findChildren(QPushButton)}
        self.assertTrue(buttons['Editar'].isEnabled())
        for text in ('Historial', 'Duplicar', 'Activar', 'Eliminar'):
            self.assertFalse(buttons[text].isEnabled())
        self.assertTrue(all(t != get_ident() for t in self.threads))
        self.parent.get_authenticated_user_id.assert_not_called()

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
        for method in (view.toggle_rule, view.delete_rule, view.duplicate_rule, view.show_history):
            method(view.rules[0])
            self.wait(lambda: not view._reader.running)
        self.assertEqual(self.f.calls('POST') + self.f.calls('PATCH') + self.f.calls('DELETE'), [])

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
