"""Existing Smart Rule list/editor with optional shared API; no Core or HIL."""
from copy import deepcopy
from decimal import Decimal
from threading import Event, get_ident
from time import monotonic
import unittest
from unittest.mock import Mock, patch

from PyQt5.QtCore import QCoreApplication, QEvent, QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QLabel, QMessageBox, QPushButton, QWidget

from controllers.api_smart_rule_controller import APISmartRuleController
from services.api_client import APIError
from services.api_smart_rule_source import APISmartRuleSource
from tests.test_api_catalogs import ACTUATOR, SENSOR
from tests.test_api_monitoring import page
from tests.test_api_smart_rules import RULE, SmartRuleFixture
from tests.test_camera_api import KEY_UUID
from views.smart_rule_view import SmartRuleDialog, SmartRuleView


class APISmartRuleViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.f = SmartRuleFixture()
        self.f.identity['scopes'].append('catalog:read')
        self.f.session.invalidate()
        self.f.session.sign_in('api@example.invalid', 'synthetic-password')
        self.f.transport.request.reset_mock()
        self.source = APISmartRuleSource(self.f.session)
        self.controller = APISmartRuleController(self.f.session)
        self.sensors = [{**SENSOR, 'sensor_key': 'air_temperature', 'name': 'Temperatura del aire', 'unit_symbol': '°C'}]
        self.actuators = [{**ACTUATOR, 'actuator_key': 'fan', 'name': 'Ventilador', 'actuator_type': 'fan'}]
        self.pages, self.list_hook = None, None
        self.threads, self.widgets, self.releases = [], [], []
        original = self.f.request
        def request(method, url, **kwargs):
            self.threads.append(get_ident())
            if '/catalogs/' in url:
                return deepcopy(self.sensors if url.endswith('/sensors') else self.actuators)
            if method == 'GET' and url.endswith('/smart-rules'):
                if self.list_hook:
                    self.list_hook()
                value = self.pages.pop(0) if self.pages else page(list(deepcopy(self.f.rules).values()))
                if isinstance(value, Exception):
                    raise value
                return value
            return original(method, url, **kwargs)
        self.f.transport.request.side_effect = request
        self.parent = QWidget()
        self.parent.get_authenticated_user_id = Mock(side_effect=AssertionError('No Core actor'))
        for target in ('SmartRuleService', 'SensorRepository', 'ActuatorRepository'):
            guard = patch('views.smart_rule_view.' + target, side_effect=AssertionError('No Core construction'))
            guard.start()
            self.addCleanup(guard.stop)

    def wait(self, predicate):
        deadline = monotonic() + 5
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def tearDown(self):
        for release in self.releases:
            release.set()
        for widget in self.widgets:
            widget.close()
        self.wait(lambda: not self.controller.busy and all(
            not view._reader.running and not view._editor_catalog_reader.running for view in self.widgets))
        for widget in self.widgets:
            widget.deleteLater()
        self.controller.deleteLater()
        self.parent.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def view(self, writer=True):
        view = SmartRuleView(self.parent, embed=True, api_source=self.source,
                             api_controller=self.controller if writer else None)
        self.widgets.append(view)
        view.resize(1200, 750)
        view.show()
        self.ready(view)
        return view

    def ready(self, view):
        self.wait(lambda: not self.controller.busy and not view._reader.running
                  and view._read_status in ('ready', 'error'))

    def dialog(self, mutate, result=SmartRuleDialog.Accepted):
        errors = []
        def execute(dialog):
            try:
                mutate(dialog)
            except BaseException as error:
                errors.append(error)
                return dialog.Rejected
            return result
        return patch.object(SmartRuleDialog, 'exec_', execute), errors

    @staticmethod
    def button(view, text):
        return next(button for button in view.findChildren(QPushButton) if button.text() == text)

    def test_optional_path_uses_no_core_and_all_network_is_off_qt(self):
        view = self.view()
        self.assertIsNone(view.service)
        self.assertIsNone(view.sensor_repository)
        self.assertIsNone(view.actuator_repository)
        self.assertEqual(view.rules[0]['rule_uuid'], KEY_UUID)
        self.assertEqual(view.rules[0]['threshold_value'], Decimal('25.1234'))
        self.assertTrue(self.threads)
        self.assertTrue(all(thread != get_ident() for thread in self.threads))
        self.assertTrue(view._auto_refresh_timer.isActive())
        self.assertEqual(view._auto_refresh_timer.interval(), 15000)
        self.parent.get_authenticated_user_id.assert_not_called()

    def test_list_shows_exact_four_places_and_named_targets_without_numeric_ids(self):
        view = self.view()
        texts = [label.text() for label in view.container.findChildren(QLabel)]
        self.assertTrue(any('25.1234' in text and 'Temperatura del aire' in text and 'Ventilador' in text for text in texts))
        self.assertNotIn('smart_rule_id', view.rules[0])

    def test_operator_or_missing_writer_remains_readonly_in_buttons_and_methods(self):
        self.f.identity['role_key'] = 'operator'
        view = self.view()
        for text in ('Nueva regla', 'Editar', 'Eliminar', 'Activar'):
            self.assertFalse(self.button(view, text).isEnabled())
        for operation in (lambda: view.create_rule(), lambda: view.edit_rule(dict(view.rules[0])),
                          lambda: view.delete_rule(dict(view.rules[0])), lambda: view.toggle_rule(dict(view.rules[0]))):
            self.ready(view)
            operation()
            self.ready(view)
        self.assertEqual(self.f.calls('POST') + self.f.calls('PATCH') + self.f.calls('DELETE'), [])
        readonly = self.view(writer=False)
        self.assertFalse(readonly.create_button.isEnabled())

    def test_active_rule_is_visible_but_edit_delete_and_toggle_are_unavailable(self):
        self.f.rules[KEY_UUID]['is_enabled'] = True
        view = self.view()
        selected = dict(view.rules[0])
        self.assertTrue(view.create_button.isEnabled())
        for text in ('Editar', 'Eliminar', 'Pausar'):
            self.assertFalse(self.button(view, text).isEnabled())
        with patch.object(SmartRuleDialog, 'exec_', side_effect=AssertionError('No active editor')):
            view.edit_rule(selected)
        self.ready(view)
        view.delete_rule(selected)
        self.ready(view)
        view.toggle_rule(selected)
        self.ready(view)
        self.assertEqual(self.f.calls('PATCH') + self.f.calls('DELETE'), [])

    def test_new_definition_uses_exact_strings_paused_post_and_automatic_read(self):
        view = self.view()
        def fill(dialog):
            dialog.name.setText('Precisa')
            dialog.threshold.setText('-99999999.9999')
            dialog.hysteresis.setText('0.0001')
        execute, errors = self.dialog(fill)
        with execute:
            view.create_rule()
        self.ready(view)
        self.assertEqual(errors, [])
        post = self.f.calls('POST')
        self.assertEqual(len(post), 1)
        body = post[0].kwargs['payload']
        self.assertEqual((body['threshold'], body['hysteresis']), ('-99999999.9999', '0.0001'))
        self.assertNotIn('created_by_user_id', body)
        self.assertNotIn('is_enabled', body)
        self.assertFalse(self.controller.result.registered.is_enabled)
        self.assertEqual(len(view.rules), 2)
        self.assertIn('Se creó pausada', view.notice.text())

    def test_edit_name_does_not_round_or_rewrite_untouched_decimal_fields(self):
        view = self.view()
        def fill(dialog):
            self.assertEqual(dialog.threshold.text(), '25.1234')
            self.assertEqual(dialog.hysteresis.text(), '0.0000')
            dialog.name.setText('Solo nombre')
        execute, errors = self.dialog(fill)
        with execute:
            view.edit_rule(dict(view.rules[0]))
        self.ready(view)
        self.assertEqual(errors, [])
        call = self.f.calls('PATCH')[0].kwargs
        self.assertEqual(call['payload'], {'name': 'Solo nombre'})
        self.assertEqual(call['headers'], {'If-Match': '"7"'})
        self.assertEqual(view.rules[0]['threshold_value'], Decimal('25.1234'))

    def test_unchanged_editor_or_cancel_sends_no_write(self):
        view = self.view()
        for result in (SmartRuleDialog.Accepted, SmartRuleDialog.Rejected):
            execute, errors = self.dialog(lambda dialog: None, result)
            with execute:
                view.edit_rule(dict(view.rules[0]))
            self.ready(view)
            self.assertEqual(errors, [])
        self.assertEqual(self.f.calls('PATCH'), [])

    def test_decimal_editor_rejects_invalid_precision_exponent_locale_and_bounds(self):
        view = self.view()
        dialog = SmartRuleDialog(view, [{'name': 'Air', 'sensor_key': 'air_temperature'}],
                                 [{'name': 'Fan', 'actuator_key': 'fan', 'actuator_type': 'fan'}], api_mode=True)
        dialog.name.setText('Validar')
        for value in ('1.23456', '-99999999.99991', '1e2', 'NaN', '1,25', '100000000', ''):
            dialog.threshold.setText(value)
            dialog._validate_and_accept()
            self.assertEqual(dialog.result(), dialog.Rejected)
            self.assertFalse(dialog.validation_message.isHidden())
        dialog.threshold.setText('99999999.9999')
        dialog._validate_and_accept()
        self.assertEqual(dialog.result(), dialog.Accepted)
        self.assertEqual(dialog.definition(None)['threshold'], '99999999.9999')

    def test_missing_active_catalog_choice_is_not_silently_substituted(self):
        view = self.view()
        self.sensors[0]['is_active'] = False
        with patch.object(SmartRuleDialog, 'exec_', side_effect=AssertionError('No substitute editor')):
            view.edit_rule(dict(view.rules[0]))
        self.ready(view)
        self.assertEqual(self.f.calls('PATCH'), [])
        self.assertEqual(view.rules[0]['sensor_key'], 'air_temperature')

    def test_delete_has_confirmation_version_and_refresh_without_core(self):
        view = self.view()
        with patch('views.smart_rule_view.exec_message_box', return_value=QMessageBox.Yes):
            view.delete_rule(dict(view.rules[0]))
        self.ready(view)
        self.assertEqual(len(self.f.calls('DELETE')), 1)
        self.assertEqual(self.f.calls('DELETE')[0].kwargs['headers'], {'If-Match': '"7"'})
        self.assertEqual(view.rules, [])
        self.assertEqual(self.controller.result.write_status, 'confirmed')

    def test_version_conflict_or_lost_write_does_not_retry_and_refreshes_current(self):
        view = self.view()
        self.f.rules[KEY_UUID]['version'] = 8
        execute, errors = self.dialog(lambda dialog: dialog.name.setText('Cambiar'))
        with execute:
            view.edit_rule(dict(view.rules[0]))
        self.ready(view)
        self.assertEqual(errors, [])
        self.assertEqual(self.controller.result.error_code, 'version_conflict')
        self.assertEqual(view.rules[0]['version'], 8)
        self.assertIn('No se sobrescribió', view.notice.text())
        self.f.write_hook = lambda row: (_ for _ in ()).throw(APIError('unavailable'))
        execute, errors = self.dialog(lambda dialog: dialog.name.setText('Ambigua'))
        with execute:
            view.edit_rule(dict(view.rules[0]))
        self.ready(view)
        self.assertEqual(errors, [])
        self.assertEqual(self.controller.result.write_status, 'unconfirmed')
        self.assertEqual(len(self.f.calls('PATCH')), 2)
        self.assertEqual(view.rules[0]['name'], 'Ambigua')
        self.assertIn('No se pudo confirmar', view.notice.text())

    def test_failed_or_partial_list_recovers_by_existing_timer_without_refresh_click(self):
        self.pages = [page([RULE], True, 'next'), APIError('unavailable')]
        view = self.view()
        self.assertEqual(view._read_status, 'error')
        self.assertEqual(view.rules, [])
        self.assertIn('no se ha confirmado una lista vacía', view.notice.text())
        view._auto_refresh_timer.setInterval(20)
        self.wait(lambda: view._read_status == 'ready' and not view._reader.running)
        self.assertEqual(view.rules[0]['rule_uuid'], KEY_UUID)

    def test_equal_data_render_failure_recovers_without_refresh_click(self):
        view = self.view()
        original = view._rule_card
        with patch.object(view, '_rule_card', side_effect=ValueError('private SQL')):
            view._poll_rules()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(view._read_status, 'error')
        self.assertNotIn('private', view.notice.text())
        view._auto_refresh_timer.setInterval(20)
        self.wait(lambda: view._read_status == 'ready' and not view._reader.running)
        self.assertIsNotNone(original)

    def test_session_change_from_open_editor_prevents_stale_write(self):
        view = self.view()
        def logout(dialog):
            dialog.name.setText('Stale')
            self.f.session.invalidate()
        execute, errors = self.dialog(logout)
        with execute:
            view.edit_rule(dict(view.rules[0]))
        self.assertEqual(errors, [])
        self.assertEqual(self.f.calls('PATCH'), [])

    def test_read_from_old_account_cannot_repopulate_view_or_poll_when_hidden(self):
        view = self.view()
        entered, release = Event(), Event()
        self.releases.append(release)
        def blocked():
            entered.set()
            release.wait(3)
        self.list_hook = blocked
        view._poll_rules()
        self.wait(entered.is_set)
        heartbeat = Event()
        QTimer.singleShot(20, heartbeat.set)
        self.wait(heartbeat.is_set)  # Network blocks only the worker, never Qt.
        self.f.session.invalidate()
        view._poll_rules()
        release.set()
        self.wait(lambda: not view._reader.running)
        self.assertEqual(view.rules, [])
        view.hide()
        self.assertFalse(view._auto_refresh_timer.isActive())
        count = len(self.f.calls('GET'))
        view._poll_rules()
        self.assertEqual(len(self.f.calls('GET')), count)

    def test_detaching_view_does_not_abort_controller_or_share_core_writer(self):
        view = self.view()
        entered, release = Event(), Event()
        self.releases.append(release)
        def blocked(row):
            entered.set()
            release.wait(3)
            return row
        self.f.write_hook = blocked
        execute, errors = self.dialog(lambda dialog: dialog.name.setText('Retenida'))
        with execute:
            view.create_rule()
        self.wait(entered.is_set)
        view.hide()
        self.assertTrue(self.controller.busy)
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(errors, [])
        self.assertEqual(len(self.f.calls('POST')), 1)
        self.assertIsNotNone(self.f.session.principal)
        self.assertIsNone(self.controller.result)

    def test_wrong_session_or_non_smart_controller_is_rejected(self):
        other = SmartRuleFixture()
        controller = APISmartRuleController(other.session)
        self.addCleanup(controller.deleteLater)
        with self.assertRaises(ValueError):
            SmartRuleView(self.parent, api_source=self.source, api_controller=controller)
