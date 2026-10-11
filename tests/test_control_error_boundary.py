"""ERR-02: control diagnostics stay bounded without fabricated physical facts."""
import io
import unittest
from contextlib import redirect_stdout
from time import monotonic
from unittest.mock import Mock, patch

from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QWidget

from services.actuator_command_service import ActuatorCommandService
from services.dosing_service import DosingService
from services.dispatch_error import DispatchError
from views import actuator_view as actuators
from views import actuator_info_dialog as metadata
from views import actuator_management_dialog as dosing
from views import control_errors


DIAGNOSTIC = "SELECT private_field; private@example.invalid; password=synthetic-private"
UUID = "22222222-2222-4222-8222-222222222222"
ACTUATOR = {
    "actuator_id": 6, "actuator_key": "fan", "name": "Ventilador", "actuator_type": "fan",
    "safe_state": 0, "desired_state": 0, "reported_state": 0, "availability_key": "unknown",
}
NUTRIENT = {
    "nutrient_id": 1, "nutrient_key": "flora_grow", "name": "FloraGro",
    "actuator_key": "flora_grow_pump", "actuator_type": "dosing_pump",
}
COMMAND = {
    "actuator_command_id": 41, "command_uuid": UUID, "command_key": "set_state",
    "status_key": "pending", "actuator_key": "fan", "target_state": 1,
}


def assert_private_absent(test, *values):
    public = repr(values)
    for private in ("SELECT", "private@example.invalid", "synthetic-private"):
        test.assertNotIn(private, public)


class ControlServiceErrorBoundaryTests(unittest.TestCase):
    def services(self):
        for service_type in (ActuatorCommandService, DosingService):
            repo = Mock()
            repo.get_by_key.return_value = dict(ACTUATOR)
            repo.create_set_state_command.return_value = dict(COMMAND)
            repo.create_run_for_command.return_value = dict(COMMAND, command_key="run_for", target_state=None)
            repo.mark_sent.return_value = dict(COMMAND, status_key="sent")
            repo.mark_failed.return_value = dict(COMMAND, status_key="failed")
            gateway = Mock()
            gateway.is_available.return_value = True
            gateway.submit_command.return_value = True
            if service_type is ActuatorCommandService:
                service = service_type(repo)
                request = lambda: service.request_set_state("fan", 1, gateway, requested_by_user_id=7)
            else:
                nutrient_repo = Mock(get_by_actuator_key=Mock(return_value=dict(NUTRIENT)))
                service = service_type(nutrient_repository=nutrient_repo, actuator_repository=repo)
                request = lambda: service.request_manual_dose("flora_grow_pump", 8.3, gateway, requested_by_user_id=7)
            yield service, request, repo, gateway

    def test_accepted_tracking_failure_stays_accepted_pending_without_retry(self):
        for service, request, repo, gateway in self.services():
            with self.subTest(service=type(service).__name__):
                repo.mark_sent.side_effect = RuntimeError(DIAGNOSTIC)
                with self.assertLogs("hydrobox.services", level="ERROR") as logs:
                    result = request()
                self.assertTrue(result["accepted"])
                self.assertEqual(result["command_uuid"], UUID)
                self.assertEqual(result["command"]["status_key"], "pending")
                self.assertIsInstance(result["tracking_error"], str)
                self.assertTrue(result["tracking_error"])
                gateway.submit_command.assert_called_once()
                repo.mark_sent.assert_called_once_with(UUID)
                repo.mark_failed.assert_not_called()
                assert_private_absent(self, result, logs.output)
                self.assertTrue(all(not record.exc_info for record in logs.records))

    def test_adapter_exception_and_failed_persistence_keep_uuid_and_bounded_diagnostics(self):
        for service, request, repo, gateway in self.services():
            with self.subTest(service=type(service).__name__):
                gateway.submit_command.side_effect = RuntimeError(DIAGNOSTIC)
                repo.mark_failed.side_effect = ValueError(DIAGNOSTIC)
                with self.assertLogs("hydrobox.services", level="WARNING") as logs:
                    with self.assertRaises(DispatchError) as error:
                        request()
                self.assertEqual(error.exception.command["command_uuid"], UUID)
                gateway.submit_command.assert_called_once()
                repo.mark_failed.assert_called_once()
                repo.mark_sent.assert_not_called()
                assert_private_absent(self, str(error.exception), repo.mark_failed.call_args, logs.output)
                self.assertTrue(all(not record.exc_info for record in logs.records))

    def test_rejection_remains_dispatch_error_and_not_sent(self):
        for service, request, repo, gateway in self.services():
            with self.subTest(service=type(service).__name__):
                gateway.submit_command.return_value = False
                with self.assertRaises(DispatchError) as error:
                    request()
                self.assertEqual(error.exception.command["command_uuid"], UUID)
                gateway.submit_command.assert_called_once()
                repo.mark_failed.assert_called_once()
                repo.mark_sent.assert_not_called()


class ControlViewErrorBoundaryTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.parent = QWidget()
        self.parent.edge_available = lambda: True
        self.parent.edge_gateway = Mock()
        self.parent.get_authenticated_user_id = lambda: 7
        self.addCleanup(self.parent.deleteLater)

    def keep(self, widget):
        self.addCleanup(widget.deleteLater)
        self.addCleanup(widget.close)
        for name in ("_edge_refresh_timer", "_operational_refresh_timer"):
            timer = getattr(widget, name, None)
            if timer is not None:
                timer.stop()
        return widget

    def view(self, can_control=True):
        repo = Mock()
        repo.list_actuators.return_value = [dict(ACTUATOR)]
        repo.list_latest_commands_by_actuator.return_value = {"fan": dict(COMMAND)}
        view = self.keep(actuators.ActuatorView(self.parent, can_control=can_control, actuator_repository=repo))
        return view, repo

    def dose(self):
        with patch.object(dosing.DosingService, "get_nutrient_for_actuator", return_value=dict(NUTRIENT)):
            dialog = self.keep(dosing.ActuatorManagementDialog(self.parent, "flora_grow_pump"))
        dialog.dose_input.input_field.setText("8.3")
        dialog.dosing_service = Mock()
        return dialog

    def wait_until(self, predicate):
        end = monotonic() + 3
        while not predicate() and monotonic() < end:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def test_catalog_failure_clears_cards_controls_and_can_recover_without_duplicates(self):
        view, repo = self.view()
        repo.list_actuators.side_effect = RuntimeError(DIAGNOSTIC)
        with self.assertLogs(control_errors.LOGGER, level="ERROR") as logs:
            view.populate_actuators()
        self.assertEqual(view._actuator_widgets, {})
        self.assertEqual(view._edge_controls, [])
        self.assertEqual(view.actuators_list_layout.count(), 1)
        self.assertIn("No se pudo", view.actuators_list_layout.itemAt(0).widget().title_label.text())
        assert_private_absent(self, logs.output)
        repo.list_actuators.side_effect = None
        for rows in ([], [dict(ACTUATOR)], [dict(ACTUATOR)]):
            repo.list_actuators.return_value = rows
            view.populate_actuators()
            self.assertEqual(view.actuators_list_layout.count(), 1)
        self.assertEqual(len(view._edge_controls), 1)

    def test_partial_catalog_render_failure_removes_every_partial_card(self):
        view, repo = self.view()
        repo.list_actuators.return_value = [dict(ACTUATOR), {}]
        with self.assertLogs(control_errors.LOGGER, level="ERROR"):
            view.populate_actuators()
        self.assertEqual(view._actuator_widgets, {})
        self.assertEqual(view._edge_controls, [])
        self.assertEqual(view.actuators_list_layout.count(), 1)

    def test_sync_status_failure_invalidates_old_labels_then_recovers(self):
        view, repo = self.view()
        repo.list_latest_commands_by_actuator.side_effect = RuntimeError(DIAGNOSTIC)
        with self.assertLogs(control_errors.LOGGER, level="ERROR") as logs:
            view.refresh_operational_status()
        for label in view._actuator_widgets["fan"].values():
            self.assertEqual(label._last_status.key, "unknown")
            self.assertEqual(label.text().split(": ")[-1], "Estado no disponible")
            assert_private_absent(self, label.text(), label.toolTip(), logs.output)
        repo.list_latest_commands_by_actuator.side_effect = None
        view.refresh_operational_status()
        self.assertEqual(view._actuator_widgets["fan"]["state"]._last_status.key, "reported")
        self.assertEqual(view._actuator_widgets["fan"]["command"]._last_status.key, "requested")

    def test_queued_status_failure_uses_real_background_delivery(self):
        view, repo = self.view()
        repo.list_actuators.side_effect = RuntimeError(DIAGNOSTIC)
        with self.assertLogs(control_errors.LOGGER, level="ERROR") as logs:
            view.refresh_operational_status_async()
            self.wait_until(lambda: view.edge_status_banner.state_label.text() == "Estado no disponible")
        assert_private_absent(self, logs.output)
        self.assertFalse(view._status_reader.running)

    def test_command_catalog_failure_is_not_presented_as_no_recent_orders(self):
        view, repo = self.view()
        repo.list_latest_commands_by_actuator.side_effect = RuntimeError(DIAGNOSTIC)
        with self.assertLogs(control_errors.LOGGER, level="ERROR"):
            view.populate_actuators()
        self.assertEqual(view._actuator_widgets["fan"]["command"]._last_status.label, "Estado no disponible")

    def test_read_only_role_retains_disabled_controls_after_recovery(self):
        view, _ = self.view(can_control=False)
        view.populate_actuators()
        view._refresh_edge_controls()
        self.assertTrue(all(not control.isEnabled() for control in view._edge_controls))

    def test_toggle_failure_does_not_retry_or_expose_error(self):
        view, _ = self.view()
        view.actuator_command_service.request_set_state = Mock(side_effect=RuntimeError(DIAGNOSTIC))
        output = io.StringIO()
        with patch.object(actuators, "exec_message_box") as message, \
             self.assertLogs(control_errors.LOGGER, level="ERROR") as logs, redirect_stdout(output):
            view._edge_controls[0].click()
        view.actuator_command_service.request_set_state.assert_called_once()
        message.assert_called_once()
        self.assertEqual(message.call_args.args[1], "Resultado no confirmado")
        assert_private_absent(self, message.call_args, logs.output, output.getvalue())

    def test_toggle_tracking_warning_keeps_desired_intent_not_reported_ack(self):
        view, _ = self.view()
        view.actuator_command_service.request_set_state = Mock(return_value={"tracking_error": DIAGNOSTIC})
        with patch.object(actuators, "exec_message_box") as message, \
             self.assertLogs(control_errors.LOGGER, level="ERROR") as logs:
            view._edge_controls[0].click()
        self.assertTrue(view._edge_controls[0].isChecked())
        self.assertEqual(message.call_args.args[1], "Orden aceptada con advertencia")
        self.assertIn("no está confirmada", message.call_args.args[2])
        assert_private_absent(self, message.call_args, logs.output)

    def test_dialog_construction_failure_is_bounded(self):
        view, _ = self.view()
        with patch.object(actuators, "exec_message_box") as message, \
             self.assertLogs(control_errors.LOGGER, level="ERROR") as logs:
            view._open_dialog(Mock(side_effect=RuntimeError(DIAGNOSTIC)), "fan", "Características")
        self.assertIsNone(view._active_dialog)
        assert_private_absent(self, message.call_args, logs.output)

    def test_metadata_error_and_absence_clear_all_fields_then_recover(self):
        with patch.object(metadata.ActuatorRepository, "get_by_key", return_value=dict(ACTUATOR)) as query:
            dialog = self.keep(metadata.ActuatorInfoDialog(self.parent, "fan"))
            query.side_effect = RuntimeError(DIAGNOSTIC)
            with self.assertLogs(control_errors.LOGGER, level="ERROR") as logs:
                dialog.load_actuator_data()
            for name in ("name", "key", "type", "safe_state", "desired_state", "reported_state", "availability"):
                self.assertEqual(getattr(dialog, name + "_input").input_field.text(), "")
            assert_private_absent(self, logs.output)
            query.side_effect = None
            query.return_value = None
            dialog.load_actuator_data()
            self.assertEqual(dialog.name_input.input_field.placeholderText(), "Actuador no disponible")
            query.return_value = dict(ACTUATOR)
            dialog.load_actuator_data()
            self.assertEqual(dialog.reported_state_input.input_field.text(), "Apagado")

    def test_metadata_partial_invalid_state_does_not_leave_partial_fields(self):
        with patch.object(metadata.ActuatorRepository, "get_by_key", return_value=dict(ACTUATOR, safe_state=DIAGNOSTIC)):
            with self.assertLogs(control_errors.LOGGER, level="ERROR") as logs:
                dialog = self.keep(metadata.ActuatorInfoDialog(self.parent, "fan"))
        self.assertEqual(dialog.name_input.input_field.text(), "")
        self.assertEqual(dialog.key_input.input_field.text(), "")
        assert_private_absent(self, logs.output)

    def test_deferred_metadata_failure_clears_all_fields(self):
        with patch.object(metadata.ActuatorRepository, "get_by_key", side_effect=RuntimeError(DIAGNOSTIC)):
            with self.assertLogs(control_errors.LOGGER, level="ERROR") as logs:
                dialog = self.keep(metadata.ActuatorInfoDialog(self.parent, "fan", defer_load=True))
                self.wait_until(lambda: dialog.name_input.input_field.placeholderText() == "No fue posible cargar los datos")
        self.assertEqual(dialog.reported_state_input.input_field.text(), "")
        assert_private_absent(self, logs.output)

    def test_nutrient_context_failure_disables_supply_without_caching_empty(self):
        dialog = self.dose()
        dialog._context_loaded = False
        dialog.dosing_service.get_nutrient_for_actuator.side_effect = RuntimeError(DIAGNOSTIC)
        with self.assertLogs(control_errors.LOGGER, level="ERROR") as logs:
            dialog._refresh_nutrient_context()
        self.assertFalse(dialog._context_loaded)
        self.assertIsNone(dialog._nutrient_context)
        self.assertFalse(dialog.supply_button.isEnabled())
        assert_private_absent(self, logs.output, dialog.nutrient_name_label.text(), dialog.dose_hint_label.text())
        dialog._context_ready(None)
        self.assertIn("Nutriente no disponible", dialog.nutrient_name_label.text())
        dialog._context_ready(dict(NUTRIENT))
        self.assertTrue(dialog.supply_button.isEnabled())

    def test_dose_failure_keeps_dialog_open_without_success_or_retry(self):
        dialog = self.dose()
        for error in (RuntimeError(DIAGNOSTIC), ValueError(DIAGNOSTIC)):
            dialog.dosing_service.request_manual_dose.reset_mock()
            dialog.dosing_service.request_manual_dose.side_effect = error
            with patch.object(dosing, "show_message") as message, \
                 patch.object(dialog, "close") as close, patch.object(dialog, "reject") as reject, \
                 self.assertLogs(control_errors.LOGGER, level="ERROR") as logs:
                dialog.supply_doses()
            close.assert_not_called()
            reject.assert_not_called()
            dialog.dosing_service.request_manual_dose.assert_called_once()
            self.assertEqual(message.call_args.kwargs["message_type"], "error")
            self.assertIn("confirmar", message.call_args.args[1])
            assert_private_absent(self, logs.output, message.call_args)

    def test_dose_tracking_warning_is_accepted_not_applied_and_hides_detail(self):
        dialog = self.dose()
        dialog.dosing_service.request_manual_dose.return_value = {"tracking_error": DIAGNOSTIC, "nutrient_name": "FloraGro"}
        with patch.object(dosing, "show_message") as message, \
             self.assertLogs(control_errors.LOGGER, level="ERROR") as logs:
            dialog.supply_doses()
        self.assertEqual(message.call_args.kwargs["message_type"], "warning")
        self.assertIn("aceptada", message.call_args.args[0])
        self.assertIn("no está confirmada", message.call_args.args[1])
        assert_private_absent(self, logs.output, message.call_args)

    def test_fixed_dosing_validations_and_valid_success_keep_existing_contract(self):
        for text in control_errors.SAFE_DOSING_ERRORS:
            self.assertEqual(control_errors.dosing_failure_message(ValueError(text)), text)
        self.assertIn("confirmar", control_errors.dosing_failure_message(ValueError(DIAGNOSTIC)))
        dialog = self.dose()
        dialog.dosing_service.request_manual_dose.return_value = {"tracking_error": None, "nutrient_name": "FloraGro"}
        with patch.object(dosing, "show_message") as message:
            dialog.supply_doses()
        dialog.dosing_service.request_manual_dose.assert_called_once_with("flora_grow_pump", 8.3, self.parent.edge_gateway, requested_by_user_id=7)
        self.assertEqual(message.call_args.kwargs["message_type"], "success")
        self.assertIn("todavía no se considera", message.call_args.args[1])

    def test_deferred_nutrient_lookup_failure_is_distinct_from_absence(self):
        with patch.object(dosing.DosingService, "get_nutrient_for_actuator", side_effect=RuntimeError(DIAGNOSTIC)):
            dialog = self.keep(dosing.ActuatorManagementDialog(self.parent, "flora_grow_pump", defer_load=True))
            with self.assertLogs(control_errors.LOGGER, level="ERROR") as logs:
                dialog.show()
                self.wait_until(lambda: dialog._context_failed)
        self.assertFalse(dialog.supply_button.isEnabled())
        self.assertFalse(dialog._reader.running)
        assert_private_absent(self, logs.output, dialog.nutrient_name_label.text(), dialog.dose_hint_label.text())

    def test_partial_nutrient_metadata_clears_old_context_and_disables_supply(self):
        dialog = self.dose()
        with self.assertLogs(control_errors.LOGGER, level="ERROR") as logs:
            dialog._context_ready({"name": DIAGNOSTIC})
        self.assertFalse(dialog._context_loaded)
        self.assertIsNone(dialog._nutrient_context)
        self.assertFalse(dialog.supply_button.isEnabled())
        assert_private_absent(self, logs.output, dialog.nutrient_name_label.text(), dialog.dose_hint_label.text())

    def test_real_modal_route_uses_application_identity_but_respects_both_role_gates(self):
        for can_control in (True, False):
            with self.subTest(can_control=can_control):
                view, _ = self.view(can_control=can_control)
                view.allow_dose_management = can_control

                def exercise(dialog):
                    dialog._context_ready(dict(NUTRIENT))
                    dialog.dose_input.input_field.setText("8.3")
                    self.assertIs(dialog.parentWidget(), view)
                    self.assertIs(dialog.control_owner, self.parent)
                    self.assertEqual(dialog.supply_button.isEnabled(), can_control)
                    dialog.supply_doses()

                with patch.object(dosing.ActuatorManagementDialog, "exec_", exercise), \
                     patch.object(dosing.DosingService, "request_manual_dose", return_value={"tracking_error": None, "nutrient_name": "FloraGro"}) as request, \
                     patch.object(dosing, "show_message"):
                    view.open_dose_management("flora_grow_pump")
                if can_control:
                    request.assert_called_once_with("flora_grow_pump", 8.3, self.parent.edge_gateway, requested_by_user_id=7)
                else:
                    request.assert_not_called()
                self.assertIsNone(view._active_dialog)


if __name__ == "__main__":
    unittest.main()
