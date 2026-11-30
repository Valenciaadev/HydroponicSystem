"""Optional API manual controls, synthetic HTTPS + offscreen Qt, no DB/equipment."""
from copy import deepcopy
from dataclasses import replace
from datetime import datetime, timezone
from threading import Event, get_ident
from time import monotonic
import unittest
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, QTimer, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QWidget

from controllers.api_control_controller import APIControlController
from services.api_client import APIError
from services.api_monitoring_source import APIMonitoringSource
from tests.test_api_catalogs import ACTUATOR, NUTRIENT
from tests.test_api_control import ControlFixture
from views.actuator_view import ActuatorView
from views.actuator_management_dialog import ActuatorManagementDialog


class APIControlViewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.f = ControlFixture()
        self.f.identity['scopes'].append('catalog:read')
        # Re-login so both presentation and worker see the catalog scope.
        self.f.session.invalidate()
        self.f.session.sign_in('api@example.invalid', 'synthetic-password')
        self.f.transport.request.reset_mock()
        self.rows = {'actuators': [
            {**deepcopy(ACTUATOR), 'actuator_key': 'fan', 'actuator_type': 'fan',
             'state': {**deepcopy(ACTUATOR['state']), 'desired_state': 0}},
            {**deepcopy(ACTUATOR), 'actuator_key': 'flora_grow_pump', 'actuator_type': 'dosing_pump'}],
            'nutrients': [deepcopy(NUTRIENT)]}
        self.source = APIMonitoringSource(self.f.session)
        self.controller = APIControlController(self.f.session)
        self.threads, self.widgets, self.releases = [], [], []
        self.catalog_hook = None
        original = self.f.request

        def request(method, url, **kwargs):
            self.threads.append(get_ident())
            if '/catalogs/' in url:
                if self.catalog_hook:
                    self.catalog_hook(url)
                return deepcopy(self.rows[url.rsplit('/', 1)[-1]])
            result = original(method, url, **kwargs)
            if method == 'POST' and '/commands' in url:
                self.rows['actuators'][0]['state']['desired_state'] = kwargs['payload']['target_state']
            return result
        self.f.transport.request.side_effect = request
        self.parent = QWidget()
        self.forbidden = []
        for attribute in ('get_authenticated_user_id', 'edge_available', 'edge_status'):
            setattr(self.parent, attribute, Mock(side_effect=AssertionError('Core must not be consulted')))
        self.patches = [patch(target, side_effect=AssertionError('Core must not be constructed')) for target in (
            'views.actuator_view.ActuatorRepository', 'views.actuator_view.ActuatorCommandService',
            'views.actuator_management_dialog.DosingService')]
        for item in self.patches:
            self.forbidden.append(item.start())
            self.addCleanup(item.stop)

    def tearDown(self):
        for release in self.releases:
            release.set()
        self.wait(lambda: not self.controller.busy)
        for widget in self.widgets:
            if not sip.isdeleted(widget):
                widget.close()
        self.wait(lambda: all(sip.isdeleted(widget) or not any(
            getattr(widget, name, None) is not None and getattr(widget, name).running
            for name in ('_reader', '_status_reader', '_catalog_reader')) for widget in self.widgets))
        for widget in self.widgets:
            if not sip.isdeleted(widget):
                widget.deleteLater()
        self.controller.deleteLater()
        self.parent.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
        for constructor in self.forbidden:
            constructor.assert_not_called()
        for attribute in ('get_authenticated_user_id', 'edge_available', 'edge_status'):
            getattr(self.parent, attribute).assert_not_called()

    def wait(self, predicate, seconds=4):
        deadline = monotonic() + seconds
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def view(self, **kwargs):
        options = {'api_source': self.source, 'api_controller': self.controller,
                   'allow_dose_management': True, **kwargs}
        view = ActuatorView(self.parent, **options)
        self.widgets.append(view)
        self.parent.show()
        view.show()
        self.wait(lambda: view._api_read_ready)
        return view

    def dialog(self, **kwargs):
        options = {'api_source': self.source, 'api_controller': self.controller, **kwargs}
        dialog = ActuatorManagementDialog(self.parent, 'flora_grow_pump', **options)
        self.widgets.append(dialog)
        dialog.show()
        self.wait(lambda: dialog._context_loaded or not dialog._reader.running)
        return dialog

    def block(self, stage='post'):
        entered, release = Event(), Event()
        self.releases.append(release)
        def hook(row):
            entered.set()
            if not release.wait(3):
                raise AssertionError('Test worker was not released')
            return row
        setattr(self.f, stage + '_hook', hook)
        return entered, release

    def test_toggle_posts_once_reconciles_and_refreshes_without_a_manual_update(self):
        view = self.view()
        button = view._toggle_buttons['fan']
        self.assertTrue(button.isEnabled())
        QTest.mouseClick(button, Qt.LeftButton)
        self.wait(lambda: not self.controller.busy and view._api_read_ready)
        self.assertEqual(len(self.f.calls('POST')), 1)
        payload = self.f.calls('POST')[0].kwargs['payload']
        self.assertEqual((payload['actuator_key'], payload['target_state']), ('fan', 1))
        expiry = datetime.strptime(payload['expires_at'], '%Y-%m-%dT%H:%M:%SZ').replace(tzinfo=timezone.utc).timestamp()
        self.assertEqual(expiry - self.f.now, 300)
        self.assertTrue(view._toggle_buttons['fan'].property('confirmedDesired'))
        self.assertIn('no confirma', view._api_notice.text())
        self.assertTrue(all(thread != get_ident() for thread in self.threads))

    def test_double_signal_and_dose_compete_for_one_process_slot(self):
        view, dialog = self.view(), self.dialog()
        entered, release = self.block()
        button = view._toggle_buttons['fan']
        button.click()
        self.wait(entered.is_set)
        self.assertFalse(button.isEnabled())
        button.clicked.emit()
        dialog.dose_input.input_field.setText('1.25')
        dialog.supply_doses()
        self.assertFalse(dialog.supply_button.isEnabled())
        self.assertFalse(button.property('confirmedDesired'))  # Not optimistic execution.
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_dose_uses_server_mapping_and_ml_not_core_actor_or_duration(self):
        self.rows['nutrients'][0].update(nutrient_key='flora_micro', name='<b>Servidor</b>')
        dialog = self.dialog()
        self.assertEqual(dialog.nutrient_name_label.textFormat(), Qt.PlainText)
        self.assertEqual(dialog.nutrient_name_label.text(), '<b>Servidor</b>')
        dialog.dose_input.input_field.setText('1.250')
        dialog.supply_button.click()
        self.wait(lambda: not self.controller.busy)
        post = self.f.calls('POST')
        self.assertEqual(len(post), 1)
        self.assertEqual(post[0].kwargs['payload']['nutrient_key'], 'flora_micro')
        self.assertEqual(post[0].kwargs['payload']['amount_ml'], 1.25)
        self.assertEqual(set(post[0].kwargs['payload']), {'nutrient_key', 'amount_ml', 'request_uuid', 'expires_at'})
        self.assertIn('pendiente de calibración', dialog.dose_hint_label.text())
        self.assertIsNone(self.controller.result.current.application_uuid)
        QTest.qWait(5)
        hint = dialog.dose_hint_label
        self.assertGreaterEqual(hint.height(), hint.heightForWidth(hint.width()))
        self.assertLess(dialog.supply_button.mapTo(dialog, dialog.supply_button.rect().bottomRight()).y(), dialog.height())

    def test_dose_rejects_invalid_or_overprecise_numbers_without_rounding(self):
        dialog = self.dialog()
        for text in ('', '0', '-1', 'NaN', 'Infinity', '1.0000000000000001', '.0001', '10000000', '1,25'):
            dialog.dose_input.input_field.setText(text)
            dialog.supply_doses()
            self.assertFalse(self.controller.busy)
            self.assertIn('3 decimales', dialog.dose_hint_label.text())
        self.assertEqual(self.f.calls('POST'), [])

    def test_no_controller_remains_read_only_even_for_direct_signals(self):
        view, dialog = self.view(api_controller=None), self.dialog(api_controller=None)
        self.assertFalse(view._toggle_buttons['fan'].isEnabled())
        view._toggle_buttons['fan'].clicked.emit()
        dialog.dose_input.input_field.setText('1')
        dialog.supply_doses()
        self.assertFalse(dialog.supply_button.isEnabled())
        self.assertEqual(self.f.calls('POST'), [])

    def test_explicit_read_only_option_blocks_both_forms(self):
        view, dialog = self.view(can_control=False), self.dialog(can_control=False)
        view._toggle_buttons['fan'].clicked.emit()
        dialog.dose_input.input_field.setText('1')
        dialog.supply_doses()
        self.assertFalse(view._toggle_buttons['fan'].isEnabled())
        self.assertFalse(dialog.supply_button.isEnabled())
        self.assertEqual(self.f.calls('POST'), [])

    def test_operator_or_removed_write_scope_cannot_submit_direct_signals(self):
        view, dialog = self.view(), self.dialog()
        original = self.f.session.principal
        for principal in (replace(original, role_key='operator'),
                          replace(original, scopes=('catalog:read', 'profile:read'))):
            self.f.session._principal = principal
            view._refresh_edge_controls()
            dialog._refresh_edge_controls()
            view._toggle_buttons['fan'].clicked.emit()
            dialog.dose_input.input_field.setText('1')
            dialog.supply_doses()
            self.assertFalse(view._toggle_buttons['fan'].isEnabled())
            self.assertFalse(dialog.supply_button.isEnabled())
        self.assertEqual(self.f.calls('POST'), [])

    def test_worker_revalidates_authority_even_if_presentation_was_stale(self):
        view = self.view()
        self.f.identity['role_key'] = 'operator'
        view._toggle_buttons['fan'].click()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.f.calls('POST'), [])

    def test_session_change_clears_cards_dose_and_blocks_old_signals(self):
        view, dialog = self.view(), self.dialog()
        button = view._toggle_buttons['fan']
        dialog.dose_input.input_field.setText('1')
        self.f.session.invalidate()
        view._refresh_edge_controls()
        dialog._refresh_edge_controls()
        dialog.supply_doses()
        button.clicked.emit()
        self.assertEqual(view._toggle_buttons, {})
        self.assertEqual(dialog.dose_input.input_field.text(), '')
        self.assertEqual(self.f.calls('POST'), [])

    def test_hidden_or_deleted_form_does_not_cancel_post_or_reconciliation(self):
        for kind in ('view', 'dose'):
            form = self.view() if kind == 'view' else self.dialog()
            entered, release = self.block()
            if kind == 'view':
                form._toggle_buttons['fan'].click()
            else:
                form.dose_input.input_field.setText('1.25')
                form.supply_button.click()
            self.wait(entered.is_set)
            form.hide()
            form.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.assertTrue(self.controller.busy)
            self.assertIsNotNone(self.f.session.principal)
            release.set()
            self.wait(lambda: not self.controller.busy)
            self.assertTrue(self.controller.result.reconciled)
            self.f.post_hook = None
        self.assertEqual(len(self.f.calls('POST')), 2)

    def test_hidden_view_reopens_with_server_state_not_old_local_result(self):
        view = self.view()
        entered, release = self.block()
        view._toggle_buttons['fan'].click()
        self.wait(entered.is_set)
        view.hide()
        release.set()
        self.wait(lambda: not self.controller.busy)
        view.show()
        self.wait(lambda: view._api_read_ready)
        self.assertTrue(view._toggle_buttons['fan'].property('confirmedDesired'))
        self.assertEqual(view._api_notice.text(), '')

    def test_uncertain_post_is_not_retried_by_existing_timers(self):
        view = self.view()
        self.f.post_hook = lambda row: (_ for _ in ()).throw(TimeoutError('secret'))
        view._toggle_buttons['fan'].click()
        self.wait(lambda: not self.controller.busy and view._api_read_ready)
        for _ in range(3):
            view.refresh_operational_status_async()
            self.wait(lambda: not view._status_reader.running)
        self.assertEqual(len(self.f.calls('POST')), 1)
        self.assertIn('No se reintentó', view._api_notice.text())
        self.assertNotIn('secret', view._api_notice.text())

    def test_dose_uncertainty_survives_metadata_refresh_without_resubmitting(self):
        dialog = self.dialog()
        self.f.post_hook = lambda row: (_ for _ in ()).throw(TimeoutError('secret'))
        dialog.dose_input.input_field.setText('1.25')
        dialog.supply_button.click()
        self.wait(lambda: not self.controller.busy and not dialog._reader.running)
        dialog.load_actuator_data_async()
        self.wait(lambda: not dialog._reader.running)
        self.assertEqual(len(self.f.calls('POST')), 1)
        self.assertIn('No se reintentó', dialog.dose_hint_label.text())
        self.assertNotIn('secret', dialog.dose_hint_label.text())

    def test_logout_during_write_drops_old_results_and_does_not_adopt_new_actor(self):
        view, dialog = self.view(), self.dialog()
        entered, release = self.block()
        dialog.dose_input.input_field.setText('1.25')
        dialog.supply_button.click()
        self.wait(entered.is_set)
        self.f.session.invalidate()
        view._refresh_edge_controls()
        dialog._refresh_edge_controls()
        message = dialog.dose_hint_label.text()
        release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNone(self.controller.result)
        self.assertEqual(view._toggle_buttons, {})
        self.assertEqual(view._api_notice.text(), '')
        self.assertEqual(dialog.dose_hint_label.text(), message)
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_unexpected_worker_failure_is_not_left_displaying_registering_forever(self):
        view = self.view()
        with patch.object(self.controller.service, 'set_state', side_effect=RuntimeError('secret')):
            view._toggle_buttons['fan'].click()
            self.wait(lambda: not self.controller.busy)
        self.assertIn('No se reintentó', view._api_notice.text())
        self.assertNotIn('secret', view._api_notice.text())
        self.assertEqual(self.f.calls('POST'), [])

    def test_a_form_does_not_present_an_intent_owned_by_another_form(self):
        first, second = self.dialog(), self.dialog()
        first.dose_input.input_field.setText('1.25')
        first.supply_button.click()
        self.wait(lambda: not self.controller.busy)
        self.assertIn('pendiente de calibración', first.dose_hint_label.text())
        self.assertNotIn('pendiente de calibración', second.dose_hint_label.text())
        self.assertIsNone(second._api_intent)

    def test_navigation_during_admission_signal_does_not_reattach_old_form(self):
        for kind in ('view', 'dose'):
            form = self.view() if kind == 'view' else self.dialog()
            entered, release = self.block()
            self.controller.changed.connect(form.hide)
            if kind == 'view':
                form._toggle_buttons['fan'].click()
            else:
                form.dose_input.input_field.setText('1.25')
                form.supply_button.click()
            self.assertIsNone(form._api_intent)
            self.wait(entered.is_set)
            release.set()
            self.wait(lambda: not self.controller.busy)
            self.controller.changed.disconnect(form.hide)
            self.f.post_hook = None
        self.assertEqual(len(self.f.calls('POST')), 2)

    def test_logout_during_admission_signal_does_not_reattach_or_crash(self):
        view = self.view()
        self.controller.changed.connect(self.f.session.invalidate)
        view._toggle_buttons['fan'].click()
        self.wait(lambda: not self.controller.busy)
        self.assertIsNone(view._api_intent)
        self.assertEqual(view._toggle_buttons, {})

    def test_busy_cancels_delivery_of_pre_write_read_not_the_operation(self):
        view = self.view()
        entered, release = Event(), Event()
        self.releases.append(release)
        def hold(url):
            entered.set()
            release.wait(3)
        self.catalog_hook = hold
        view.refresh_operational_status_async()
        self.wait(entered.is_set)
        view._toggle_buttons['fan'].click()
        self.assertTrue(self.controller.busy)
        self.assertTrue(view._status_reader.running)
        self.assertFalse(view._api_read_ready)
        self.catalog_hook = None
        release.set()
        self.wait(lambda: not self.controller.busy)
        view.refresh_operational_status_async()
        self.wait(lambda: view._api_read_ready)
        self.assertEqual(len(self.f.calls('POST')), 1)

    def test_metadata_error_recovers_on_existing_timer_without_reopening(self):
        self.catalog_hook = lambda url: (_ for _ in ()).throw(APIError('unavailable'))
        dialog = self.dialog()
        self.assertFalse(dialog.supply_button.isEnabled())
        self.catalog_hook = None
        dialog._retry_api_context()
        self.wait(lambda: dialog._context_loaded)
        self.assertTrue(dialog.supply_button.isEnabled())
        self.assertEqual(self.f.calls('POST'), [])

    def test_missing_inactive_or_ambiguous_mapping_never_guesses_nutrient(self):
        for rows in ([], [{**NUTRIENT, 'is_active': False}],
                     [deepcopy(NUTRIENT), {**NUTRIENT, 'nutrient_key': 'flora_micro'}]):
            self.rows['nutrients'] = rows
            dialog = self.dialog()
            self.assertIsNone(dialog._nutrient_context)
            dialog.dose_input.input_field.setText('1')
            dialog.supply_doses()
            self.assertFalse(dialog.supply_button.isEnabled())
            dialog.close()
        self.assertEqual(self.f.calls('POST'), [])

    def test_inactive_pump_does_not_offer_a_dose_even_with_active_nutrient(self):
        self.rows['actuators'][1]['is_active'] = False
        dialog = self.dialog()
        self.assertIsNone(dialog._nutrient_context)
        self.assertFalse(dialog.supply_button.isEnabled())

    def test_changed_dialog_key_rejects_old_mapping_and_input(self):
        dialog = self.dialog()
        dialog.dose_input.input_field.setText('1')
        dialog.actuator_key = 'flora_micro_pump'
        dialog._refresh_edge_controls()
        dialog.supply_doses()
        self.assertIsNone(dialog._nutrient_context)
        self.assertEqual(dialog.dose_input.input_field.text(), '')
        self.assertEqual(self.f.calls('POST'), [])

    def test_mismatched_sessions_are_rejected_in_both_forms(self):
        other = APIMonitoringSource(ControlFixture().session)
        for cls in (ActuatorView, ActuatorManagementDialog):
            with self.assertRaises(ValueError):
                cls(self.parent, api_source=other, api_controller=self.controller)
            with self.assertRaises(ValueError):
                cls(self.parent, api_controller=self.controller)

    def test_parent_opens_dose_modal_with_same_source_and_process_owner(self):
        view = self.view()
        observed = []
        def inspect():
            dialog = view._active_dialog
            observed.append((dialog._api_source is self.source, dialog._api_controller is self.controller))
            dialog.reject()
        QTimer.singleShot(0, inspect)
        view.open_dose_management('flora_grow_pump')
        self.assertEqual(observed, [(True, True)])
        self.assertEqual(self.f.calls('POST'), [])

    def test_controller_shutdown_guard_blocks_both_forms_without_core_fallback(self):
        view, dialog = self.view(), self.dialog()
        self.controller.close_admission()
        view._toggle_buttons['fan'].clicked.emit()
        dialog.dose_input.input_field.setText('1')
        dialog.supply_doses()
        self.assertFalse(view._toggle_buttons['fan'].isEnabled())
        self.assertFalse(dialog.supply_button.isEnabled())
        self.assertEqual(self.f.calls('POST'), [])
