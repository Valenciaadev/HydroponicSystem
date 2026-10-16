"""Isolated affine owner with deterministic fake ports, never real hardware/DB."""
from dataclasses import FrozenInstanceError
from decimal import Decimal
from threading import Event, Thread, get_ident
import unittest
from unittest.mock import Mock, patch

from services import control_executor as owner
from services.actuator_command_service import ActuatorCommandService
from services.edge_command_gateway import InProcessSimulatedEdgeGateway


UUID = "22222222-2222-4222-8222-222222222222"
PRIVATE = "SELECT private_field; password=synthetic-private"


class ControlExecutorTests(unittest.TestCase):
    def setUp(self):
        self.executors, self.gates = [], []
        self.trace = []
        self.ports = None

    def tearDown(self):
        for gate in self.gates:
            gate.set()
        for executor in self.executors:
            executor.leave(exit_process=True)
            self.assertTrue(executor.join(3), "Control worker did not stop")

    def gate(self):
        entered, release = Event(), Event()
        self.gates.append(release)
        def wait():
            entered.set()
            if not release.wait(3):
                raise AssertionError("Test operation was not released")
        return entered, release, wait

    def event(self, label):
        self.trace.append((label, get_ident()))

    def factory(self):
        self.event("factory")
        gateway = Mock()
        gateway.start.side_effect = lambda: self.event("start")
        gateway.close.side_effect = lambda: self.event("close")
        gateway.is_available.side_effect = lambda: (self.event("available"), True)[1]
        gateway.status_snapshot.side_effect = lambda: (self.event("snapshot"), {"mode": "simulation", "connection_state": "online"})[1]
        commands, dosing, automation = Mock(), Mock(), Mock()
        def command(*args, **kwargs):
            self.event("command:" + args[0])
            return {"accepted": True, "command_uuid": UUID, "tracking_error": None}
        commands.request_set_state.side_effect = command
        dosing.request_manual_dose.side_effect = command
        automation.recover_abandoned.side_effect = lambda: self.event("recovery")
        automation.tick.side_effect = lambda: self.event("tick")
        self.ports = owner.ControlPorts(gateway, commands, dosing, automation)
        return self.ports

    def make(self, factory=None, *, start=True):
        executor = owner.ControlExecutor(factory or self.factory)
        self.executors.append(executor)
        if start:
            self.assertEqual(executor.start().result(3).outcome, "completed")
        return executor

    def intent(self, executor, **changes):
        values = dict(kind="set_state", actuator_key="fan", epoch=executor.snapshot().epoch, actor_id=7, target_state=1)
        values.update(changes)
        return owner.ControlIntent(**values)

    def test_factory_start_recovery_operation_status_and_close_use_one_noncaller_thread(self):
        executor = self.make()
        receipt = executor.submit(self.intent(executor))
        self.assertTrue(receipt.result(3).accepted)
        executor.refresh_status().result(3)
        executor.leave(exit_process=True).result(3)
        self.assertTrue(executor.join(3))
        self.assertEqual(len({thread for _, thread in self.trace}), 1)
        self.assertNotEqual(self.trace[0][1], get_ident())
        labels = [name for name, _ in self.trace]
        self.assertLess(labels.index("start"), labels.index("recovery"))
        self.assertLess(labels.index("recovery"), labels.index("command:fan"))
        self.assertEqual(labels[-1], "close")
        self.assertFalse(executor._thread.daemon)

    def test_constructor_does_no_io_and_exit_before_start_never_builds_resources(self):
        factory = Mock()
        executor = self.make(factory, start=False)
        self.assertEqual(executor.leave(exit_process=True).result().code, "NOT_STARTED")
        self.assertTrue(executor.join())
        self.assertEqual(executor.start().result().code, "CLOSED")
        factory.assert_not_called()

    def test_start_is_one_shot(self):
        executor = self.make()
        self.assertIs(executor.start(), executor.start())
        self.assertEqual(sum(name == "factory" for name, _ in self.trace), 1)

    def test_result_defaults_to_nonblocking_and_has_immutable_public_payload(self):
        executor = self.make()
        entered, release, wait = self.gate()
        self.ports.commands.request_set_state.side_effect = lambda *a, **kw: (wait(), {"accepted": True, "command_uuid": UUID})[1]
        intent = self.intent(executor)
        receipt = executor.submit(intent)
        self.assertTrue(entered.wait(1))
        with self.assertRaises(TimeoutError):
            receipt.result()
        with self.assertRaises(FrozenInstanceError):
            intent.actor_id = 9
        with self.assertRaises(AttributeError):
            receipt.request_id = "new"
        release.set()
        result = receipt.result(3)
        self.assertNotEqual(result.request_id, result.command_uuid)
        with self.assertRaises(FrozenInstanceError):
            result.accepted = False

    def test_manual_busy_rejects_second_and_retains_original_actor_target(self):
        executor = self.make()
        entered, release, wait = self.gate()
        def command(*args, **kwargs):
            wait()
            return {"accepted": True, "command_uuid": UUID}
        self.ports.commands.request_set_state.side_effect = command
        first = executor.submit(self.intent(executor))
        self.assertTrue(entered.wait(1))
        second = executor.submit(self.intent(executor, actor_id=9))
        self.assertEqual(second.result().code, "BUSY")
        release.set()
        first.result(3)
        self.ports.commands.request_set_state.assert_called_once_with("fan", 1, self.ports.gateway, requested_by_user_id=7)

    def test_manual_dose_keeps_decimal_amount_key_and_actor_without_calibrating_in_owner(self):
        executor = self.make()
        intent = self.intent(executor, kind="dose", actuator_key="flora_grow_pump", target_state=None, amount_ml=Decimal("8.300"))
        self.assertTrue(executor.submit(intent).result(3).accepted)
        self.ports.dosing.request_manual_dose.assert_called_once_with("flora_grow_pump", Decimal("8.300"), self.ports.gateway, requested_by_user_id=7)

    def test_none_dev_actor_is_preserved_for_set_state_but_not_manual_dose(self):
        executor = self.make()
        executor.submit(self.intent(executor, actor_id=None)).result(3)
        self.assertIsNone(self.ports.commands.request_set_state.call_args.kwargs["requested_by_user_id"])
        with self.assertRaises(ValueError):
            self.intent(executor, kind="dose", actor_id=None, actuator_key="flora_grow_pump", target_state=None, amount_ml=Decimal("8.3"))

    def test_intent_rejects_mutable_invalid_or_noncanonical_inputs(self):
        executor = self.make()
        for changes in ({"epoch": True}, {"actor_id": True}, {"actor_id": "7"}, {"actuator_key": "pump1"}, {"target_state": True}, {"amount_ml": []}, {"kind": "sql"}):
            with self.subTest(changes=changes), self.assertRaises((ValueError, TypeError)):
                self.intent(executor, **changes)
        with self.assertRaises(TypeError):
            executor.submit({"kind": "set_state"})

    def test_logout_while_starting_discards_no_domain_started_manual_and_runs_off_first(self):
        entered, release, wait = self.gate()
        def factory():
            ports = self.factory()
            wait()
            return ports
        executor = self.make(factory, start=False)
        started = executor.start()
        self.assertTrue(entered.wait(1))
        self.assertEqual(executor.submit(self.intent(executor)).result().code, "NOT_READY")
        off = executor.leave()
        self.assertFalse(off.done())
        release.set()
        started.result(3)
        self.assertTrue(off.result(3).accepted)
        self.assertEqual([call.args[1] for call in self.ports.commands.request_set_state.call_args_list], [0] * 6)

    def test_pending_manual_is_discarded_atomically_before_worker_starts_it(self):
        executor = self.make()
        with executor._condition:  # retain the actual queue boundary deterministically
            manual = executor.submit(self.intent(executor))
            off = executor.leave()
            self.assertEqual(manual.result().outcome, "discarded")
        off.result(3)
        self.assertEqual([call.args[1] for call in self.ports.commands.request_set_state.call_args_list], [0] * 6)

    def test_started_manual_finishes_before_six_offs_with_system_actor_and_no_restore(self):
        executor = self.make()
        entered, release, wait = self.gate()
        order = []
        def command(key, state, gateway, **kwargs):
            order.append((key, state, kwargs))
            if state:
                wait()
            return {"accepted": True, "command_uuid": UUID}
        self.ports.commands.request_set_state.side_effect = command
        manual = executor.submit(self.intent(executor))
        self.assertTrue(entered.wait(1))
        off = executor.leave()
        self.assertFalse(off.done())
        self.assertEqual(executor.submit(self.intent(executor, actor_id=9)).result().code, "NOT_READY")
        release.set()
        self.assertTrue(manual.result(3).accepted)
        self.assertTrue(off.result(3).accepted)
        self.assertEqual([(key, state) for key, state, _ in order], [("fan", 1)] + [(key, 0) for key in owner.SAFE_OFF_KEYS])
        self.assertTrue(all(kwargs == dict(requested_by_user_id=None, restore_desired_state_on_failure=False) for _, _, kwargs in order[1:]))
        self.assertEqual(executor.submit(self.intent(executor, epoch=0)).result().code, "STALE_SESSION")
        executor.submit(self.intent(executor, actor_id=9)).result(3)

    def test_pending_ticks_and_status_coalesce_and_are_discarded_at_logout(self):
        executor = self.make()
        with executor._condition:
            tick = executor.tick()
            status = executor.refresh_status()
            for _ in range(100):
                self.assertIs(executor.tick(), tick)
                self.assertIs(executor.refresh_status(), status)
            self.assertEqual(executor.snapshot().queued, 2)
            off = executor.leave()
            self.assertEqual(tick.result().outcome, "discarded")
            self.assertEqual(status.result().outcome, "discarded")
        off.result(3)
        self.ports.automation.tick.assert_not_called()
        executor.tick().result(3)
        self.ports.automation.tick.assert_called_once_with()

    def test_active_tick_finishes_before_barrier_and_is_not_replayed(self):
        executor = self.make()
        entered, release, wait = self.gate()
        self.ports.automation.tick.side_effect = wait
        tick = executor.tick()
        self.assertTrue(entered.wait(1))
        self.assertIs(executor.tick(), tick)
        off = executor.leave()
        self.assertEqual(executor.tick().result().code, "NOT_READY")
        release.set()
        tick.result(3)
        off.result(3)
        self.ports.automation.tick.assert_called_once()

    def test_exit_escalates_same_active_off_then_closes_once(self):
        executor = self.make()
        entered, release, wait = self.gate()
        def command(key, *args, **kwargs):
            if key == "led_lamp":
                wait()
            return {"accepted": True, "command_uuid": UUID}
        self.ports.commands.request_set_state.side_effect = command
        off = executor.leave()
        self.assertTrue(entered.wait(1))
        self.assertIs(executor.leave(exit_process=True), off)
        self.assertEqual(executor.snapshot().state, "closing")
        self.assertFalse(executor.join())
        self.assertFalse(off.done())
        release.set()
        off.result(3)
        self.assertTrue(executor.join(3))
        self.assertEqual(self.ports.commands.request_set_state.call_count, 6)
        self.ports.gateway.close.assert_called_once()
        self.assertEqual(executor.tick().result().outcome, "rejected")
        executor.leave(exit_process=True)
        self.ports.gateway.close.assert_called_once()

    def test_partial_off_failure_continues_remaining_keys_without_retry(self):
        executor = self.make()
        def command(key, *args, **kwargs):
            if key == "fan":
                raise RuntimeError(PRIVATE)
            return {"accepted": True, "command_uuid": UUID}
        self.ports.commands.request_set_state.side_effect = command
        with self.assertLogs(owner.LOGGER, level="ERROR") as logs:
            result = executor.leave(exit_process=True).result(3)
        self.assertEqual(result.failed_keys, ("fan",))
        self.assertFalse(result.accepted)
        self.assertEqual(self.ports.commands.request_set_state.call_count, 6)
        self.assertNotIn(PRIVATE, repr(result) + repr(logs.output))
        self.assertTrue(all(not record.exc_info for record in logs.records))

    def test_accepted_tracking_warning_remains_accepted_with_uuid_and_no_retry(self):
        executor = self.make()
        self.ports.commands.request_set_state.side_effect = None
        self.ports.commands.request_set_state.return_value = dict(accepted=True, command_uuid=UUID, tracking_error=PRIVATE, private_row=PRIVATE)
        result = executor.submit(self.intent(executor)).result(3)
        self.assertTrue(result.accepted)
        self.assertTrue(result.tracking_warning)
        self.assertEqual(result.command_uuid, UUID)
        self.assertNotIn(PRIVATE, repr(result))
        self.ports.commands.request_set_state.assert_called_once()

    def test_service_error_is_unconfirmed_not_retried_and_keeps_receipt_public(self):
        executor = self.make()
        self.ports.commands.request_set_state.side_effect = RuntimeError(PRIVATE)
        with self.assertLogs(owner.LOGGER, level="ERROR") as logs:
            result = executor.submit(self.intent(executor)).result(3)
        self.assertEqual(result.outcome, "unconfirmed")
        self.assertIsNone(result.accepted)
        self.assertIsNone(result.command_uuid)
        self.assertNotIn(PRIVATE, repr(result) + repr(logs.output))
        self.ports.commands.request_set_state.assert_called_once()
        self.ports.commands.request_set_state.side_effect = lambda *a, **kw: {"accepted": True, "command_uuid": UUID}

    def test_offline_off_does_not_create_commands_or_claim_accepted(self):
        executor = self.make()
        self.ports.gateway.is_available.side_effect = None
        self.ports.gateway.is_available.return_value = False
        result = executor.leave(exit_process=True).result(3)
        self.assertEqual(result.code, "EDGE_UNAVAILABLE")
        self.assertEqual(result.failed_keys, owner.SAFE_OFF_KEYS)
        self.assertFalse(result.accepted)
        self.ports.commands.request_set_state.assert_not_called()

    def test_start_failure_closes_created_gateway_and_completes_pending_barrier(self):
        entered, release, wait = self.gate()
        def factory():
            ports = self.factory()
            wait()
            ports.gateway.start.side_effect = RuntimeError(PRIVATE)
            return ports
        executor = self.make(factory, start=False)
        started = executor.start()
        self.assertTrue(entered.wait(1))
        off = executor.leave(exit_process=True)
        with self.assertLogs(owner.LOGGER, level="ERROR"):
            release.set()
            self.assertEqual(started.result(3).code, "START_FAILED")
            self.assertEqual(off.result(3).code, "START_FAILED")
            self.assertTrue(executor.join(3))
        self.ports.gateway.close.assert_called_once()
        self.assertEqual(executor.snapshot().state, "failed")

    def test_close_failure_does_not_erase_accepted_offs_or_repeat_them(self):
        executor = self.make()
        self.ports.gateway.close.side_effect = RuntimeError(PRIVATE)
        with self.assertLogs(owner.LOGGER, level="ERROR"):
            result = executor.leave(exit_process=True).result(3)
            self.assertTrue(executor.join(3))
        self.assertTrue(result.accepted)
        self.assertEqual(result.code, "CLOSE_UNCONFIRMED")
        self.assertEqual(result.outcome, "unconfirmed")
        self.assertEqual(self.ports.commands.request_set_state.call_count, 6)

    def test_snapshot_does_not_call_ports_from_caller_or_expose_private_fields(self):
        executor = self.make()
        self.ports.gateway.status_snapshot.side_effect = None
        self.ports.gateway.status_snapshot.return_value = {"connection_state": PRIVATE, "mode": PRIVATE, "observed_at": PRIVATE, "password": PRIVATE}
        executor.refresh_status().result(3)
        before = self.ports.gateway.status_snapshot.call_count
        for _ in range(50):
            self.assertNotIn(PRIVATE, repr(executor.snapshot()))
        self.assertEqual(self.ports.gateway.status_snapshot.call_count, before)

    def test_real_command_service_and_async_gateway_run_in_owner_without_fake_ack(self):
        def factory():
            async def accept(command):
                self.event("async_submit")
                return True
            gateway = InProcessSimulatedEdgeGateway(accept)
            repo = Mock()
            repo.get_by_key.return_value = {"desired_state": 0}
            def create(key, state, **kwargs):
                return dict(command_uuid=UUID, actuator_command_id=41, actuator_key=key,
                            command_key="set_state", target_state=state, duration_ms=None,
                            status_key="pending")
            repo.create_set_state_command.side_effect = create
            repo.mark_sent.return_value = dict(create("fan", 1), status_key="sent")
            self.repo = repo
            self.affine_gateway = gateway
            return owner.ControlPorts(gateway, ActuatorCommandService(repo), Mock(), Mock())
        executor = self.make(factory)
        result = executor.submit(self.intent(executor)).result(3)
        self.assertTrue(result.accepted)
        self.assertEqual(result.command_uuid, UUID)
        self.repo.mark_sent.assert_called_once_with(UUID)
        self.repo.mark_acknowledged.assert_not_called()
        executor.leave(exit_process=True).result(3)
        self.assertTrue(executor.join(3))
        self.assertIsNone(self.affine_gateway._loop)
        self.assertTrue(all(thread != get_ident() for _, thread in self.trace))

    def test_recovery_failure_remains_bounded_best_effort_not_new_permanent_disable(self):
        def factory():
            ports = self.factory()
            ports.automation.recover_abandoned.side_effect = RuntimeError(PRIVATE)
            return ports
        executor = self.make(factory, start=False)
        with self.assertLogs(owner.LOGGER, level="ERROR") as logs:
            result = executor.start().result(3)
        self.assertEqual(result.code, "RECOVERY_UNCONFIRMED")
        self.assertEqual(executor.snapshot().state, "ready")
        executor.tick().result(3)
        self.ports.automation.tick.assert_called_once()
        self.assertNotIn(PRIVATE, repr(result) + repr(logs.output))

    def test_factory_failure_does_not_leave_receipts_or_thread_pending(self):
        executor = self.make(Mock(side_effect=RuntimeError(PRIVATE)), start=False)
        with self.assertLogs(owner.LOGGER, level="ERROR") as logs:
            result = executor.start().result(3)
            self.assertTrue(executor.join(3))
        self.assertEqual(result.code, "START_FAILED")
        self.assertEqual(executor.snapshot().state, "failed")
        self.assertNotIn(PRIVATE, repr(result) + repr(logs.output))

    def test_reentrant_admission_and_self_join_cannot_create_deadlock_or_retry(self):
        executor = self.make()
        def command(*args, **kwargs):
            self.assertEqual(executor.submit(self.intent(executor)).result().code, "BUSY")
            with self.assertRaises(RuntimeError):
                executor.join(0)
            return {"accepted": True, "command_uuid": UUID}
        self.ports.commands.request_set_state.side_effect = command
        self.assertTrue(executor.submit(self.intent(executor)).result(3).accepted)
        self.ports.commands.request_set_state.assert_called_once()
        # The fake also sees OFF calls during cleanup; those are not manual.
        self.ports.commands.request_set_state.side_effect = lambda *a, **kw: {"accepted": True, "command_uuid": UUID}

    def test_snapshot_failure_is_fail_closed_and_can_be_refreshed(self):
        executor = self.make()
        self.ports.gateway.status_snapshot.side_effect = RuntimeError(PRIVATE)
        with self.assertLogs(owner.LOGGER, level="ERROR") as logs:
            executor.refresh_status().result(3)
        self.assertFalse(executor.snapshot().gateway.available)
        self.assertNotIn(PRIVATE, repr(executor.snapshot()) + repr(logs.output))
        self.ports.gateway.status_snapshot.side_effect = None
        self.ports.gateway.status_snapshot.return_value = {"connection_state": "online", "mode": "simulation"}
        executor.refresh_status().result(3)
        self.assertTrue(executor.snapshot().gateway.available)

    def test_malformed_correlation_does_not_relabel_known_acceptance_as_rejection(self):
        executor = self.make()
        self.ports.commands.request_set_state.side_effect = None
        self.ports.commands.request_set_state.return_value = {"accepted": True, "command_uuid": PRIVATE}
        result = executor.submit(self.intent(executor)).result(3)
        self.assertTrue(result.accepted)
        self.assertEqual(result.outcome, "unconfirmed")
        self.assertEqual(result.code, "CORRELATION_UNCONFIRMED")
        self.assertIsNone(result.command_uuid)
        self.assertNotIn(PRIVATE, repr(result))
        self.ports.commands.request_set_state.return_value = {"accepted": True, "command_uuid": UUID}

    def test_exit_during_manual_does_not_close_gateway_or_finish_off_early(self):
        executor = self.make()
        entered, release, wait = self.gate()
        def command(key, state, *args, **kwargs):
            if state:
                wait()
            return {"accepted": True, "command_uuid": UUID}
        self.ports.commands.request_set_state.side_effect = command
        manual = executor.submit(self.intent(executor))
        self.assertTrue(entered.wait(1))
        off = executor.leave(exit_process=True)
        self.assertFalse(executor.join(0.01))
        self.assertFalse(off.done())
        self.ports.gateway.close.assert_not_called()
        release.set()
        manual.result(3)
        off.result(3)
        self.assertTrue(executor.join(3))
        self.ports.gateway.close.assert_called_once()

    def test_os_thread_start_failure_is_terminal_without_io_retry_or_join_exception(self):
        factory = Mock()
        executor = self.make(factory, start=False)
        with patch.object(owner.Thread, "start", side_effect=RuntimeError(PRIVATE)) as start, self.assertLogs(owner.LOGGER, level="ERROR") as logs:
            result = executor.start().result()
            self.assertIs(executor.start().result(), result)
        self.assertEqual(result.code, "START_FAILED")
        self.assertIsNone(result.accepted)
        self.assertTrue(executor.join())
        self.assertEqual(executor.snapshot().state, "failed")
        start.assert_called_once()
        factory.assert_not_called()
        self.assertNotIn(PRIVATE, repr(result) + repr(logs.output))

    def test_join_during_retained_os_thread_start_is_observation_not_exception(self):
        entered, release, wait = self.gate()
        class RetainedStart(Thread):
            def start(self):
                wait()
                super().start()
        executor = self.make(start=False)
        errors = []
        def launch():
            try:
                executor.start()
            except BaseException as error:
                errors.append(error)
        starter = Thread(target=launch)
        with patch.object(owner, "Thread", RetainedStart):
            starter.start()
            try:
                self.assertTrue(entered.wait(1))
                self.assertFalse(executor.join())
            finally:
                release.set()
                starter.join(3)
        self.assertFalse(starter.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(executor.start().result(3).outcome, "completed")


if __name__ == "__main__":
    unittest.main()
