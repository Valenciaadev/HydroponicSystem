"""Manual toggles retain their view/session without changing system SAFE_OFF."""
import unittest
from unittest.mock import Mock, patch

from PyQt5 import sip

from tests import test_control_error_boundary as fixture
from views import actuator_view as actuators
import main


class ActuatorToggleLifecycleTests(unittest.TestCase):
    setUpClass = classmethod(fixture.ControlViewErrorBoundaryTests.setUpClass.__func__)
    view = fixture.ControlViewErrorBoundaryTests.view

    def setUp(self):
        fixture.ControlViewErrorBoundaryTests.setUp(self)
        self.parent.current_id = 7
        self.parent.get_authenticated_user_id = lambda: self.parent.current_id

    def keep(self, widget):
        self.addCleanup(lambda: None if sip.isdeleted(widget) else widget.deleteLater())
        self.addCleanup(lambda: None if sip.isdeleted(widget) else widget.close())
        for name in ("_edge_refresh_timer", "_operational_refresh_timer"):
            getattr(widget, name).stop()
        return widget

    def prepared(self, **kwargs):
        view, repo = self.view(**kwargs)
        view.actuator_command_service.request_set_state = Mock(return_value={"tracking_error": None})
        return view, repo, view._edge_controls[0]

    def test_old_view_cannot_send_as_a_new_user(self):
        view, _, button = self.prepared()
        self.parent.current_id = 9
        button.click()
        view.actuator_command_service.request_set_state.assert_not_called()

    def test_reentrant_click_during_service_does_not_send_a_second_command(self):
        view, _, button = self.prepared()
        def request(*args, **kwargs):
            if view.actuator_command_service.request_set_state.call_count == 1:
                button.click()
            return {"tracking_error": None}
        view.actuator_command_service.request_set_state.side_effect = request
        button.click()
        view.actuator_command_service.request_set_state.assert_called_once()

    def test_observed_session_change_does_not_reactivate_when_old_user_returns(self):
        view, _, button = self.prepared()
        self.parent.current_id = 9
        view._refresh_edge_controls()
        self.parent.current_id = 7
        view._refresh_edge_controls()
        button.click()
        view.actuator_command_service.request_set_state.assert_not_called()

    def test_valid_toggle_keeps_original_actor_and_can_be_explicitly_reversed(self):
        view, _, button = self.prepared()
        for state in (1, 0):
            button.click()
            self.assertEqual(button.isChecked(), bool(state))
            self.assertEqual(view.actuator_command_service.request_set_state.call_args.args, ("fan", state, self.parent.edge_gateway))
            self.assertEqual(view.actuator_command_service.request_set_state.call_args.kwargs, {"requested_by_user_id": 7})
        self.assertEqual(view.actuator_command_service.request_set_state.call_count, 2)

    def test_existing_anonymous_development_toggle_keeps_none_actor_not_fabricated(self):
        self.parent.current_id = None
        view, _, button = self.prepared()
        button.click()
        self.assertIsNone(view.actuator_command_service.request_set_state.call_args.kwargs["requested_by_user_id"])
        self.parent.current_id = 7
        button.click()
        view.actuator_command_service.request_set_state.assert_called_once()

    def test_bad_identity_or_provider_fails_closed_without_private_notification(self):
        for actor in (True, "7", 0, -1):
            with self.subTest(actor=actor):
                self.parent.current_id = actor
                view, _, button = self.prepared()
                button.clicked.emit(False)
                view.actuator_command_service.request_set_state.assert_not_called()
        self.parent.get_authenticated_user_id = Mock(side_effect=RuntimeError(fixture.DIAGNOSTIC))
        view, _, button = self.prepared()
        with patch.object(actuators, "exec_message_box") as message:
            button.clicked.emit(False)
        view.actuator_command_service.request_set_state.assert_not_called()
        message.assert_not_called()

    def test_role_and_edge_are_rechecked_even_for_direct_signal_emission(self):
        for role, edge in ((False, True), (True, False)):
            with self.subTest(role=role, edge=edge):
                self.parent.edge_available = lambda: edge
                view, _, button = self.prepared(can_control=role)
                button.clicked.emit(False)
                view.actuator_command_service.request_set_state.assert_not_called()
                self.assertFalse(button.isChecked())

    def test_session_change_during_edge_preflight_never_reaches_service(self):
        view, _, button = self.prepared()
        def edge():
            self.parent.current_id = 9
            return True
        self.parent.edge_available = edge
        button.click()
        view.actuator_command_service.request_set_state.assert_not_called()

    def test_hidden_page_rejects_retained_callback_but_same_session_can_navigate_back(self):
        view, _, button = self.prepared()
        self.parent.show()
        view.show()
        view.hide()
        button.clicked.emit(False)
        view.actuator_command_service.request_set_state.assert_not_called()
        view.show()
        button.click()
        view.actuator_command_service.request_set_state.assert_called_once()

    def test_closed_view_cannot_reactivate_or_submit_when_shown_again(self):
        view, _, button = self.prepared()
        view.close()
        view.show()
        button.clicked.emit(False)
        view.actuator_command_service.request_set_state.assert_not_called()

    def test_retired_catalog_button_cannot_submit_after_cards_are_rebuilt(self):
        view, _, button = self.prepared()
        view.populate_actuators()
        button.clicked.emit(False)
        view.actuator_command_service.request_set_state.assert_not_called()
        view._edge_controls[0].click()
        view.actuator_command_service.request_set_state.assert_called_once()

    def test_busy_covers_other_actuators_timer_and_direct_dose_route(self):
        view, _, button = self.prepared()
        view.add_actuator_card(4, "water_pump", "Agua", "water_pump", 0)
        other = view._edge_controls[-1]
        def request(*args, **kwargs):
            view._refresh_edge_controls()
            self.assertFalse(button.isEnabled())
            self.assertFalse(other.isEnabled())
            other.clicked.emit(False)
            view.open_dose_management("flora_grow_pump")
            return {"tracking_error": None}
        view.actuator_command_service.request_set_state.side_effect = request
        with patch.object(actuators.ActuatorManagementDialog, "exec_") as modal:
            button.click()
        modal.assert_not_called()
        view.actuator_command_service.request_set_state.assert_called_once()
        self.assertTrue(button.isEnabled())
        self.assertTrue(other.isEnabled())

    def test_warning_reentry_is_blocked_and_accepted_state_is_already_painted(self):
        view, _, button = self.prepared()
        view.actuator_command_service.request_set_state.return_value = {"tracking_error": "tracking failed"}
        def notice(*args, **kwargs):
            self.assertTrue(button.isChecked())
            view._refresh_edge_controls()
            self.assertFalse(button.isEnabled())
            button.clicked.emit(False)
        with patch.object(actuators, "exec_message_box", side_effect=notice), self.assertLogs(fixture.control_errors.LOGGER, level="ERROR"):
            button.click()
        view.actuator_command_service.request_set_state.assert_called_once()
        self.assertTrue(button.isChecked())

    def test_late_success_tracking_failure_or_error_cannot_notify_or_query_new_session(self):
        for outcome in (None, "tracking failed", RuntimeError(fixture.DIAGNOSTIC)):
            with self.subTest(outcome=type(outcome).__name__):
                self.parent.current_id = 7
                view, repo, button = self.prepared()
                repo.reset_mock()
                def request(*args, **kwargs):
                    self.parent.current_id = 9
                    if isinstance(outcome, Exception):
                        raise outcome
                    return {"tracking_error": outcome}
                view.actuator_command_service.request_set_state.side_effect = request
                with patch.object(actuators, "exec_message_box") as message, patch.object(actuators, "report_control_failure"):
                    button.click()
                message.assert_not_called()
                repo.list_actuators.assert_not_called()
                view.actuator_command_service.request_set_state.assert_called_once()
                self.assertFalse(button.isEnabled())

    def test_destroyed_view_during_accepted_request_drops_ui_without_retry(self):
        view, repo, button = self.prepared()
        repo.reset_mock()
        def request(*args, **kwargs):
            sip.delete(view)
            return {"tracking_error": None}
        view.actuator_command_service.request_set_state.side_effect = request
        with patch.object(actuators, "exec_message_box") as message:
            button.click()
        view.actuator_command_service.request_set_state.assert_called_once()
        repo.list_actuators.assert_not_called()
        message.assert_not_called()

    def test_hide_show_during_request_invalidates_only_delivery_not_accepted_command(self):
        view, repo, button = self.prepared()
        self.parent.show()
        view.show()
        repo.reset_mock()
        def request(*args, **kwargs):
            view.hide()
            view.show()
            return {"tracking_error": "tracking failed"}
        view.actuator_command_service.request_set_state.side_effect = request
        with patch.object(actuators, "exec_message_box") as message:
            button.click()
        message.assert_not_called()
        repo.list_actuators.assert_not_called()
        view.actuator_command_service.request_set_state.assert_called_once()

    def test_logout_safe_off_stays_six_system_offs_without_late_manual_restore(self):
        view, repo, button = self.prepared()
        repo.reset_mock()
        gateway = Mock(is_available=Mock(return_value=True))
        with patch.object(main, "ACTUATOR_COMMAND_SERVICE") as system:
            def request(*args, **kwargs):
                self.parent.current_id = None
                self.assertTrue(main.request_safe_off(gateway, reason="test_logout"))
                return {"tracking_error": "tracking failed"}
            view.actuator_command_service.request_set_state.side_effect = request
            with patch.object(actuators, "exec_message_box") as message:
                button.click()
        view.actuator_command_service.request_set_state.assert_called_once_with("fan", 1, self.parent.edge_gateway, requested_by_user_id=7)
        self.assertEqual([call.args[:2] for call in system.request_set_state.call_args_list], [(key, 0) for key in main.SAFE_OFF_ACTUATOR_KEYS])
        for call in system.request_set_state.call_args_list:
            self.assertIsNone(call.kwargs["requested_by_user_id"])
            self.assertIs(call.kwargs["restore_desired_state_on_failure"], False)
        message.assert_not_called()
        repo.list_actuators.assert_not_called()
        self.assertFalse(button.isEnabled())

    def test_change_during_warning_or_error_modal_drops_post_modal_refresh(self):
        for failure in (False, True):
            with self.subTest(failure=failure):
                self.parent.current_id = 7
                view, repo, button = self.prepared()
                repo.reset_mock()
                request = view.actuator_command_service.request_set_state
                request.return_value = {"tracking_error": "tracking failed"}
                if failure:
                    request.side_effect = RuntimeError(fixture.DIAGNOSTIC)
                def notice(*args, **kwargs):
                    self.assertFalse(button.isEnabled())
                    button.clicked.emit(False)
                    self.parent.current_id = None
                with patch.object(actuators, "exec_message_box", side_effect=notice) as message, patch.object(actuators, "report_control_failure"):
                    button.click()
                request.assert_called_once()
                message.assert_called_once()
                repo.list_actuators.assert_not_called()
                self.assertFalse(button.isEnabled())

    def test_new_view_for_new_actor_works_while_old_view_stays_expired(self):
        old, _, button = self.prepared()
        self.parent.current_id = 9
        button.clicked.emit(False)
        new, _, fresh = self.prepared()
        fresh.click()
        old.actuator_command_service.request_set_state.assert_not_called()
        self.assertEqual(new.actuator_command_service.request_set_state.call_args.kwargs, {"requested_by_user_id": 9})


if __name__ == "__main__":
    unittest.main()
