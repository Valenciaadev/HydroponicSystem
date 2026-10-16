"""Manual-dose intent cannot migrate to a different session or a closed modal."""
from threading import Event
import unittest
from unittest.mock import Mock, patch

from PyQt5 import sip
from PyQt5.QtCore import QCoreApplication, QEvent, QTimer

from tests import test_control_error_boundary as fixture
from views import actuator_management_dialog as dosing


class DoseModalLifecycleTests(unittest.TestCase):
    setUpClass = classmethod(fixture.ControlViewErrorBoundaryTests.setUpClass.__func__)
    dose = fixture.ControlViewErrorBoundaryTests.dose
    view = fixture.ControlViewErrorBoundaryTests.view
    wait_until = fixture.ControlViewErrorBoundaryTests.wait_until

    def setUp(self):
        fixture.ControlViewErrorBoundaryTests.setUp(self)
        self.parent.current_id = 7
        self.parent.get_authenticated_user_id = lambda: self.parent.current_id
        self.widgets, self.releases = [], []
        self.callback_errors = []

    def keep(self, widget):
        self.widgets.append(widget)
        return fixture.ControlViewErrorBoundaryTests.keep(self, widget)

    def tearDown(self):
        for release in self.releases:
            release.set()
        for widget in self.widgets:
            reader = getattr(widget, "_reader", None)
            if reader is not None:
                self.wait_until(lambda: not reader.running)
        self.assertEqual(self.callback_errors, [])

    def schedule(self, action):
        def guarded():
            try:
                action()
            except BaseException as error:
                self.callback_errors.append(error)
                dialog = self.app.activeModalWidget()
                if dialog is not None:
                    dialog.reject()
        QTimer.singleShot(0, guarded)

    def deferred(self):
        entered, release = Event(), Event()
        self.releases.append(release)
        def query(*args):
            entered.set()
            if not release.wait(3):
                raise AssertionError("Test read not released")
            return dict(fixture.NUTRIENT)
        dialog = self.keep(dosing.ActuatorManagementDialog(self.parent, "flora_grow_pump", defer_load=True))
        dialog.dosing_service = Mock(get_nutrient_for_actuator=Mock(side_effect=query))
        dialog.show()
        self.assertTrue(entered.wait(1))
        return dialog, release

    def success(self, dialog):
        dialog.dosing_service.request_manual_dose.return_value = {"tracking_error": None, "nutrient_name": "FloraGro"}

    def test_changed_session_cannot_submit_old_dialog_as_new_actor(self):
        dialog = self.dose()
        self.success(dialog)
        self.parent.current_id = 9
        with patch.object(dosing, "show_message"):
            dialog.supply_doses()
        dialog.dosing_service.request_manual_dose.assert_not_called()

    def test_hide_show_same_user_does_not_reactivate_old_intent(self):
        dialog = self.dose()
        self.success(dialog)
        dialog.show()
        dialog.hide()
        dialog.show()
        with patch.object(dosing, "show_message"):
            dialog.supply_doses()
        dialog.dosing_service.request_manual_dose.assert_not_called()

    def test_reentrant_supply_during_request_creates_only_one_request(self):
        dialog = self.dose()
        def request(*args, **kwargs):
            if dialog.dosing_service.request_manual_dose.call_count == 1:
                dialog.supply_doses()
            return {"tracking_error": None, "nutrient_name": "FloraGro"}
        dialog.dosing_service.request_manual_dose.side_effect = request
        with patch.object(dosing, "show_message"):
            dialog.supply_doses()
        dialog.dosing_service.request_manual_dose.assert_called_once()

    def test_valid_request_keeps_actor_gateway_amount_and_busy_through_notification(self):
        dialog = self.dose()
        def request(*args, **kwargs):
            self.assertFalse(dialog.supply_button.isEnabled())
            dialog._refresh_edge_controls()
            self.assertFalse(dialog.supply_button.isEnabled())
            return {"tracking_error": None, "nutrient_name": "FloraGro"}
        dialog.dosing_service.request_manual_dose.side_effect = request
        with patch.object(dosing, "show_message", side_effect=lambda *a, **k: dialog.supply_doses()) as message:
            dialog.supply_doses()
        dialog.dosing_service.request_manual_dose.assert_called_once_with(
            "flora_grow_pump", 8.3, self.parent.edge_gateway, requested_by_user_id=7)
        self.assertIn("todavía no se considera", message.call_args.args[1])
        self.assertTrue(dialog.supply_button.isEnabled())
        self.assertFalse(dialog._submitting)

    def test_missing_invalid_or_failed_identity_never_submits_or_exposes_provider_error(self):
        for value in (None, 0, True, "7", RuntimeError(fixture.DIAGNOSTIC)):
            with self.subTest(identity_type=type(value).__name__):
                self.parent.get_authenticated_user_id = Mock(
                    side_effect=value if isinstance(value, Exception) else None,
                    return_value=value if not isinstance(value, Exception) else None)
                dialog = self.dose()
                with patch.object(dosing, "show_message") as message:
                    dialog.supply_doses()
                dialog.dosing_service.request_manual_dose.assert_not_called()
                self.assertFalse(dialog.supply_button.isEnabled())
                fixture.assert_private_absent(self, message.call_args_list, dialog.dose_hint_label.text())

    def test_actor_change_during_preflight_never_reaches_service(self):
        dialog = self.dose()
        def nutrient():
            self.parent.current_id = 9
            return dict(fixture.NUTRIENT)
        with patch.object(dialog, "_current_nutrient", side_effect=nutrient), \
             patch.object(dosing, "show_message"):
            dialog.supply_doses()
        dialog.dosing_service.request_manual_dose.assert_not_called()
        self.assertTrue(dialog._interaction_expired)

    def test_observed_session_change_is_latched_even_if_original_user_returns(self):
        dialog = self.dose()
        self.parent.current_id = 9
        dialog._refresh_edge_controls()
        self.parent.current_id = 7
        dialog._refresh_edge_controls()
        with patch.object(dosing, "show_message"):
            dialog.supply_doses()
        dialog.dosing_service.request_manual_dose.assert_not_called()
        self.assertFalse(dialog.supply_button.isEnabled())
        self.assertTrue(dialog._interaction_expired)

    def test_session_change_after_accepted_or_failed_request_discards_notice_without_retry(self):
        for result in ({"tracking_error": None, "nutrient_name": "FloraGro"},
                       {"tracking_error": fixture.DIAGNOSTIC, "nutrient_name": "FloraGro"},
                       RuntimeError(fixture.DIAGNOSTIC)):
            self.parent.current_id = 7
            dialog = self.dose()
            def request(*args, **kwargs):
                self.parent.current_id = 9
                if isinstance(result, Exception):
                    raise result
                return result
            dialog.dosing_service.request_manual_dose.side_effect = request
            with patch.object(dosing, "show_message") as message:
                dialog.supply_doses()
            message.assert_not_called()
            dialog.dosing_service.request_manual_dose.assert_called_once()
            dialog.dosing_service.mark_failed.assert_not_called()
            self.assertFalse(dialog._submitting)

    def test_done_or_close_before_show_cannot_reopen_old_intent_or_restart_context_read(self):
        for finish in ("reject", "accept", "close"):
            dialog = self.dose()
            getattr(dialog, finish)()
            dialog.show()
            with patch.object(dosing, "show_message"):
                dialog.supply_doses()
            dialog.dosing_service.request_manual_dose.assert_not_called()
            dialog.dosing_service.get_nutrient_for_actuator.assert_not_called()
            self.assertTrue(dialog._interaction_expired)

    def test_role_and_gateway_gates_still_prevent_service_calls(self):
        for gate in ("role", "edge", "gateway"):
            dialog = self.dose()
            old_gateway = self.parent.edge_gateway
            if gate == "role":
                dialog.can_control = False
            elif gate == "edge":
                self.parent.edge_available = lambda: False
            else:
                self.parent.edge_gateway = None
            with patch.object(dosing, "show_message"):
                dialog.supply_doses()
            dialog.dosing_service.request_manual_dose.assert_not_called()
            self.parent.edge_gateway = old_gateway
            self.parent.edge_available = lambda: True

    def test_error_notification_reentry_is_blocked_without_implicit_retry(self):
        dialog = self.dose()
        dialog.dosing_service.request_manual_dose.side_effect = RuntimeError(fixture.DIAGNOSTIC)
        with patch.object(dosing, "show_message", side_effect=lambda *a, **k: dialog.supply_doses()) as message:
            dialog.supply_doses()
        dialog.dosing_service.request_manual_dose.assert_called_once()
        self.assertIn("no se ha reintentado", message.call_args.args[1])
        self.assertFalse(dialog._submitting)

    def test_late_nutrient_read_from_previous_actor_cannot_enable_supply(self):
        dialog, release = self.deferred()
        self.parent.current_id = 9
        release.set()
        self.wait_until(lambda: not dialog._reader.running)
        self.assertTrue(dialog._interaction_expired)
        self.assertFalse(dialog._context_loaded)
        self.assertFalse(dialog.supply_button.isEnabled())
        with patch.object(dosing, "show_message"):
            dialog.supply_doses()
        dialog.dosing_service.request_manual_dose.assert_not_called()

    def test_hide_during_read_discards_delivery_but_keeps_slot_until_read_finishes(self):
        dialog, release = self.deferred()
        dialog.hide()
        self.assertTrue(dialog._reader.running)
        old_label = dialog.nutrient_name_label.text()
        dialog.show()
        dialog.dosing_service.get_nutrient_for_actuator.assert_called_once()
        release.set()
        self.wait_until(lambda: not dialog._reader.running)
        self.assertEqual(dialog.nutrient_name_label.text(), old_label)
        self.assertIsNone(dialog._nutrient_context)
        self.assertFalse(dialog.supply_button.isEnabled())

    def test_hiding_real_actuator_page_rejects_owned_dose_modal_and_retained_submit(self):
        view, _ = self.view()
        view.allow_dose_management = True
        self.parent.show()
        view.show()
        observed = []
        def hide_page():
            dialog = view._active_dialog
            observed.append(dialog)
            self.assertIs(self.app.activeModalWidget(), dialog)
            view.hide()
            self.assertTrue(dialog._interaction_expired)
            dialog.supply_doses()
        self.schedule(hide_page)
        with patch.object(dosing.DosingService, "get_nutrient_for_actuator", return_value=dict(fixture.NUTRIENT)), \
             patch.object(dosing.DosingService, "request_manual_dose") as request, \
             patch.object(dosing, "show_message"):
            view.open_dose_management("flora_grow_pump")
            self.wait_until(lambda: not observed[0]._reader.running)
        request.assert_not_called()
        self.assertIsNone(view._active_dialog)

    def test_modal_reentry_preserves_original_root_and_never_creates_second_dialog(self):
        view, _ = self.view()
        def execute(dialog):
            self.assertIs(view._active_dialog, dialog)
            view.open_dose_management("flora_micro_pump")
            self.assertIs(view._active_dialog, dialog)
        with patch.object(dosing.ActuatorManagementDialog, "exec_", execute), \
             patch.object(fixture.actuators, "ActuatorManagementDialog", wraps=dosing.ActuatorManagementDialog) as factory:
            view.open_dose_management("flora_grow_pump")
        factory.assert_called_once()
        self.assertIsNone(view._active_dialog)

    def test_new_dialog_for_new_actor_is_allowed_but_old_one_stays_expired(self):
        old = self.dose()
        self.parent.current_id = 9
        old._refresh_edge_controls()
        new = self.dose()
        self.success(new)
        with patch.object(dosing, "show_message"):
            old.supply_doses()
            new.supply_doses()
        old.dosing_service.request_manual_dose.assert_not_called()
        new.dosing_service.request_manual_dose.assert_called_once_with(
            "flora_grow_pump", 8.3, self.parent.edge_gateway, requested_by_user_id=9)

    def test_destroyed_dialog_during_accepted_request_drops_notification_not_request(self):
        with patch.object(dosing.DosingService, "get_nutrient_for_actuator", return_value=dict(fixture.NUTRIENT)):
            dialog = dosing.ActuatorManagementDialog(self.parent, "flora_grow_pump")
        dialog.dose_input.input_field.setText("8.3")
        dialog.dosing_service = Mock()
        def request(*args, **kwargs):
            dialog.deleteLater()
            QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)
            self.assertTrue(sip.isdeleted(dialog))
            return {"tracking_error": None, "nutrient_name": "FloraGro"}
        dialog.dosing_service.request_manual_dose.side_effect = request
        with patch.object(dosing, "show_message") as message:
            dialog.supply_doses()
        message.assert_not_called()
        dialog.dosing_service.request_manual_dose.assert_called_once()


if __name__ == "__main__":
    unittest.main()
