"""Integration prerequisites with real services and synthetic persistence only."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from dataclasses import FrozenInstanceError
from decimal import Decimal
from threading import get_ident
import gc
import time
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4
import weakref

from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from services import control_ports_factory as resources
from services.control_executor import ControlExecutor, ControlIntent, ControlPorts
from services.control_validation import DOSING_ERROR_CODES, control_failure_code
from services.dispatch_error import DispatchError
from services.edge_command_gateway import DisabledEdgeCommandGateway, SimulatedEdgeCommandGateway
from views.control_bridge import ControlBridge
from views.control_errors import SAFE_DOSING_ERRORS, control_result_failure_message, dosing_failure_message


PRIVATE = "SELECT private_field; password=synthetic-private; private@example.invalid"


class CoreControlPortsFactoryTests(unittest.TestCase):
    def setUp(self):
        self.executors = []

    def tearDown(self):
        for executor in self.executors:
            executor.leave(exit_process=True)
            self.assertTrue(executor.join(3))

    def patch(self, target, name, **kwargs):
        patcher = patch.object(target, name, **kwargs)
        value = patcher.start()
        self.addCleanup(patcher.stop)
        return value

    def test_factory_constructor_is_inert_without_gateway_repositories_or_environment(self):
        gateway = self.patch(resources, "SimulatedEdgeCommandGateway")
        repository = self.patch(resources, "ActuatorRepository")
        factory = resources.CoreControlPortsFactory(True)
        self.assertTrue(callable(factory))
        gateway.assert_not_called()
        repository.assert_not_called()

    def test_explicit_flag_is_strict_and_immutable(self):
        for value in (None, 0, 1, "development", "False", object()):
            with self.subTest(value=type(value).__name__), self.assertRaises(ValueError):
                resources.CoreControlPortsFactory(value)
        with self.assertRaises(TypeError):
            resources.CoreControlPortsFactory()
        factory = resources.CoreControlPortsFactory(False)
        with self.assertRaises(FrozenInstanceError):
            factory.development = True

    def test_explicit_profiles_never_start_gateway_or_open_database_during_build(self):
        from models.repositories import base
        connect = self.patch(base, "connect_v2_db", side_effect=AssertionError("Unexpected DB I/O"))
        for development, gateway_type in ((True, SimulatedEdgeCommandGateway), (False, DisabledEdgeCommandGateway)):
            with self.subTest(development=development):
                ports = resources.CoreControlPortsFactory(development)()
                self.assertIs(type(ports.gateway), gateway_type)
                self.assertFalse(ports.gateway.is_available())
                ports.gateway.close()
        connect.assert_not_called()

    def test_each_build_has_fresh_repositories_services_engine_and_shared_dependencies_only_within_build(self):
        factory = resources.CoreControlPortsFactory(True)
        first, second = factory(), factory()
        self.addCleanup(first.gateway.close)
        self.addCleanup(second.gateway.close)
        for name in ("gateway", "commands", "dosing", "automation", "telemetry"):
            self.assertIsNot(getattr(first, name), getattr(second, name))
        for ports in (first, second):
            engine = ports.automation
            self.assertIs(engine.command_gateway_provider(), ports.gateway)
            self.assertIs(engine.actuator_command_service, ports.commands)
            self.assertIs(engine.dosing_service, ports.dosing)
            self.assertIs(ports.commands.actuator_repository, ports.dosing.actuator_repository)
            self.assertIs(engine.automation_service.actuator_repository, ports.commands.actuator_repository)
            self.assertIs(engine.automation_service.nutrient_repository, ports.dosing.nutrient_repository)
            self.assertIs(engine.automation_service.automation_repository, engine.automation_repository)
            self.assertEqual(ports.dosing.calibration_duration_ms["flora_grow_pump"], 3452)
        self.assertIsNot(first.commands.actuator_repository, second.commands.actuator_repository)
        self.assertIsNot(first.dosing.nutrient_repository, second.dosing.nutrient_repository)
        self.assertIsNot(first.automation.automation_repository, second.automation.automation_repository)
        self.assertIsNot(first.telemetry.measurement_repository, second.telemetry.measurement_repository)

    def test_each_partial_construction_failure_closes_only_its_gateway_without_start(self):
        for name in ("ActuatorRepository", "NutrientRepository", "AutomationRepository", "MeasurementRepository",
                     "ActuatorCommandService", "DosingService", "AutomationService", "AutomationEngine",
                     "EdgeTelemetryIngestionService"):
            with self.subTest(component=name):
                gateway, original = Mock(), RuntimeError(PRIVATE)
                with patch.object(resources, "SimulatedEdgeCommandGateway", return_value=gateway), \
                        patch.object(resources, name, side_effect=original):
                    with self.assertRaises(RuntimeError) as caught:
                        resources.CoreControlPortsFactory(True)()
                self.assertIs(caught.exception, original)
                gateway.start.assert_not_called()
                gateway.close.assert_called_once()

    def test_cleanup_failure_is_bounded_and_does_not_replace_original_error(self):
        gateway = Mock()
        gateway.close.side_effect = ValueError(PRIVATE)
        original = RuntimeError(PRIVATE)
        with patch.object(resources, "DisabledEdgeCommandGateway", return_value=gateway), \
                patch.object(resources, "AutomationEngine", side_effect=original), \
                self.assertLogs("hydrobox.services.control_ports_factory", level="ERROR") as logs:
            with self.assertRaises(RuntimeError) as caught:
                resources.CoreControlPortsFactory(False)()
        self.assertIs(caught.exception, original)
        self.assertNotIn(PRIVATE, repr(logs.output))
        self.assertTrue(all(not record.exc_info for record in logs.records))
        gateway.close.assert_called_once()

    def test_factory_real_services_manual_dose_tick_off_and_resources_are_affine(self):
        trace, commands, created = [], {}, []
        def event(label):
            trace.append((label, get_ident()))
        def create(key, value, **kwargs):
            event("persist")
            command = dict(command_uuid=str(uuid4()), actuator_command_id=len(commands) + 1,
                           actuator_key=key, command_key="set_state" if key == "fan" or value == 0 else "run_for",
                           target_state=value if value in (0, 1) else None,
                           duration_ms=value if value not in (0, 1) else None, status_key="pending",
                           requested_by_user_id=kwargs.get("requested_by_user_id"))
            commands[command["command_uuid"]] = command
            return dict(command)
        def sent(command_uuid):
            event("sent")
            commands[command_uuid]["status_key"] = "sent"
            return dict(commands[command_uuid])
        actuator_type = resources.ActuatorRepository
        nutrient_type = resources.NutrientRepository
        automation_type = resources.AutomationRepository
        for name, real_type in (("ActuatorRepository", actuator_type), ("NutrientRepository", nutrient_type),
                                ("AutomationRepository", automation_type)):
            def construct(real_type=real_type, name=name):
                event("construct:" + name)
                value = real_type()
                created.append(value)
                return value
            self.patch(resources, name, side_effect=construct)
        self.patch(actuator_type, "get_by_key", side_effect=lambda key: (event("lookup"), {"desired_state": 0})[1])
        self.patch(actuator_type, "create_set_state_command", side_effect=create)
        self.patch(actuator_type, "create_run_for_command", side_effect=create)
        self.patch(actuator_type, "mark_sent", side_effect=sent)
        self.patch(nutrient_type, "get_by_actuator_key", side_effect=lambda key: (event("nutrient"), {
            "name": "FloraGro", "nutrient_id": 1, "nutrient_key": "flora_grow",
            "actuator_type": "dosing_pump", "actuator_key": key,
        })[1])
        self.patch(automation_type, "fail_abandoned_running", side_effect=lambda *a, **kw: (event("recovery"), 0)[1])
        self.patch(automation_type, "list_due", side_effect=lambda *a, **kw: (event("tick"), [])[1])
        from models.repositories import base
        self.patch(base, "connect_v2_db", side_effect=AssertionError("Unexpected DB I/O"))
        gateway = SimulatedEdgeCommandGateway()
        for name in ("start", "close", "is_available", "status_snapshot", "submit_command"):
            original = getattr(gateway, name)
            def observe(*args, original=original, name=name, **kwargs):
                event(name)
                return original(*args, **kwargs)
            setattr(gateway, name, observe)
        self.patch(resources, "SimulatedEdgeCommandGateway", return_value=gateway)
        executor = ControlExecutor(resources.CoreControlPortsFactory(True))
        self.executors.append(executor)
        self.assertEqual(executor.start().result(3).code, "")
        manual = executor.submit(ControlIntent("set_state", "fan", 0, None, 1)).result(3)
        dose = executor.submit(ControlIntent("dose", "flora_grow_pump", 0, 7, amount_ml=Decimal("8.3"))).result(3)
        self.assertTrue(manual.accepted)
        self.assertTrue(dose.accepted)
        self.assertEqual(commands[dose.command_uuid]["duration_ms"], 3452)
        self.assertEqual(commands[dose.command_uuid]["requested_by_user_id"], 7)
        self.assertIsNone(commands[manual.command_uuid]["requested_by_user_id"])
        self.assertEqual(executor.tick().result(3).outcome, "completed")
        self.assertTrue(executor.leave(exit_process=True).result(3).accepted)
        self.assertTrue(executor.join(3))
        self.assertEqual(len(created), 3)
        self.assertEqual(len(commands), 8)
        self.assertEqual({thread for _, thread in trace}, {trace[0][1]})
        self.assertNotEqual(trace[0][1], get_ident())
        self.assertEqual(trace[-1][0], "close")
        self.assertTrue(all(command["status_key"] == "sent" for command in commands.values()))

    def test_disabled_factory_recovery_runs_in_owner_but_never_admits_fake_physical_acceptance(self):
        threads = []
        self.patch(resources.AutomationRepository, "fail_abandoned_running",
                   side_effect=lambda *a, **kw: (threads.append(get_ident()), 0)[1])
        executor = ControlExecutor(resources.CoreControlPortsFactory(False))
        self.executors.append(executor)
        executor.start().result(3)
        self.assertFalse(executor.snapshot().gateway.available)
        manual = executor.submit(ControlIntent("set_state", "fan", 0, None, 1)).result(3)
        self.assertEqual(manual.code, "RESULT_UNCONFIRMED")
        self.assertIsNone(manual.accepted)
        self.assertFalse(executor.leave(exit_process=True).result(3).accepted)
        self.assertNotEqual(threads[0], get_ident())


class ControlValidationTests(unittest.TestCase):
    def test_existing_six_messages_have_unique_public_codes_and_roundtrip_exactly(self):
        self.assertEqual(len(DOSING_ERROR_CODES), 6)
        self.assertEqual(len(set(DOSING_ERROR_CODES.values())), 6)
        self.assertEqual(SAFE_DOSING_ERRORS, frozenset(DOSING_ERROR_CODES))
        for message, code in DOSING_ERROR_CODES.items():
            with self.subTest(code=code):
                self.assertEqual(control_failure_code(ValueError(message), "dose"), code)
                self.assertEqual(control_result_failure_message(code), message)
                self.assertEqual(dosing_failure_message(ValueError(message)), message)

    def test_allowlist_is_not_mutable(self):
        with self.assertRaises(TypeError):
            DOSING_ERROR_CODES["private"] = "unsafe"

    def test_other_types_operations_and_substring_match_remain_generic(self):
        for message in DOSING_ERROR_CODES:
            for error, kind in ((RuntimeError(message), "dose"), (DispatchError(message), "dose"),
                                (ValueError(message), "set_state"), (ValueError(message + PRIVATE), "dose")):
                with self.subTest(kind=kind, error=type(error).__name__):
                    self.assertEqual(control_failure_code(error, kind), "RESULT_UNCONFIRMED")

    def test_unknown_private_text_and_invalid_codes_are_never_presented(self):
        for code in (PRIVATE, None, [], {}, object()):
            text = control_result_failure_message(code)
            self.assertNotIn(PRIVATE, text)
            self.assertIn("no se ha reintentado automáticamente", text)
        self.assertNotIn(PRIVATE, dosing_failure_message(ValueError(PRIVATE)))

    def test_broken_error_formatter_is_generic_and_does_not_escape(self):
        class Broken(ValueError):
            def __str__(self):
                raise RuntimeError(PRIVATE)
        self.assertEqual(control_failure_code(Broken(), "dose"), "RESULT_UNCONFIRMED")
        self.assertEqual(dosing_failure_message(Broken()), control_result_failure_message(None))

    def test_owner_formats_allowlisted_failure_without_acceptance_or_retaining_error(self):
        class Validation(ValueError):
            pass
        error = Validation(next(iter(DOSING_ERROR_CODES)))
        reference = weakref.ref(error)
        commands, dosing, gateway, automation = Mock(), Mock(), Mock(), Mock()
        gateway.is_available.return_value = False
        gateway.status_snapshot.return_value = {"mode": "disabled", "connection_state": "offline"}
        dosing.request_manual_dose.side_effect = error
        executor = ControlExecutor(lambda: ControlPorts(gateway, commands, dosing, automation))
        try:
            executor.start().result(3)
            result = executor.submit(ControlIntent("dose", "flora_grow_pump", 0, 7, amount_ml=Decimal("8.3"))).result(3)
            self.assertIn(result.code, DOSING_ERROR_CODES.values())
            self.assertEqual(result.outcome, "unconfirmed")
            self.assertIsNone(result.accepted)
            self.assertIsNone(result.command_uuid)
            dosing.request_manual_dose.side_effect = None
            del error
            # Mock call history retains arguments, not this exception; no
            # exception/frame is present in the public result/receipt.
            gc.collect()
            self.assertIsNone(reference())
        finally:
            executor.leave(exit_process=True)
            self.assertTrue(executor.join(3))


class ControlValidationQtTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def test_public_code_reaches_qt_without_error_text_frames_or_false_acceptance(self):
        gateway, commands, dosing, automation = Mock(), Mock(), Mock(), Mock()
        gateway.is_available.return_value = False
        gateway.status_snapshot.return_value = {}
        message, code = next(iter(DOSING_ERROR_CODES.items()))
        dosing.request_manual_dose.side_effect = ValueError(message)
        executor = ControlExecutor(lambda: ControlPorts(gateway, commands, dosing, automation))
        bridge = ControlBridge(executor, poll_interval_ms=5)
        delivered = []
        bridge.result_ready.connect(delivered.append)
        try:
            # Retain queued delivery deliberately: ready cache does not mean
            # the startup result has already been emitted to Qt consumers.
            bridge.start().result(3)  # synthetic ports; test-only wait
            bridge.poll()
            self.assertEqual(bridge.state.executor.state, "ready")
            self.assertEqual(delivered, [])
            receipt = bridge.submit(ControlIntent("dose", "flora_grow_pump", 0, 7, amount_ml=Decimal("8.3")))
            deadline = time.monotonic() + 3
            while not any(item.result.request_id == receipt.request_id for item in delivered) and time.monotonic() < deadline:
                QTest.qWait(5)
            matching = [item.result for item in delivered if item.result.request_id == receipt.request_id]
            self.assertEqual(len(matching), 1)
            self.assertEqual(sum(item.result.operation == "startup" for item in delivered), 1)
            result = matching[0]
            self.assertEqual(result.code, code)
            self.assertNotIn(message, repr(result))
            self.assertEqual(control_result_failure_message(result.code), message)
            self.assertIsNone(result.accepted)
            self.assertTrue(bridge.busy)
        finally:
            bridge.leave(exit_process=True)
            self.assertTrue(executor.join(3))
            bridge.deleteLater()


if __name__ == "__main__":
    unittest.main()
