"""Persistent five-minute authority, clock changes and fresh rule reevaluation."""

from copy import deepcopy
from datetime import timedelta
from pathlib import Path
import unittest
from unittest.mock import patch
from uuid import uuid4

from hydrobox_edge.adapters.simulation import FakeClock, FakeCentralApi, SystemClock
from hydrobox_edge.application.smart_rule_runner import SmartRuleRunner
from hydrobox_edge.application.desktop_command_ingress import DesktopCommandIngress
from hydrobox_edge.application.mqtt_ingress import MqttIntentIngress
from hydrobox_edge.application.sync_coordinator import SyncCoordinator
from hydrobox_edge.application.sync_v1_mapper import SyncV1EventMapper
from hydrobox_edge.domain.commands import CommandOperation, PhysicalCommand
from hydrobox_edge.domain.errors import StoreError
from hydrobox_edge.runtime import CommandRecoveryWorker
from tests.integration import test_local_physical_admission as local_fixture
from tests.integration import test_fenced_physical_admission as physical
from tests.integration.test_smart_rule_runner import rule


class LocalAuthorityTimerTests(unittest.IsolatedAsyncioTestCase):
    coordinator_for = local_fixture.LocalPhysicalAdmissionTests.coordinator_for
    frames = local_fixture.LocalPhysicalAdmissionTests.frames
    submit = local_fixture.LocalPhysicalAdmissionTests.submit
    record = local_fixture.LocalPhysicalAdmissionTests.record
    receive = physical.FencedPhysicalAdmissionTests.receive

    async def asyncSetUp(self):
        await local_fixture.LocalPhysicalAdmissionTests.asyncSetUp(self)

    async def asyncTearDown(self):
        await local_fixture.LocalPhysicalAdmissionTests.asyncTearDown(self)

    def advance(self, ms):
        self.clock.advance_ms(ms)
        self.session.observe_heartbeat(physical.decode_frame(self.session.codec.encode('HEARTBEAT', 99, {
            'boot_id': self.session.boot_id, 'edge_session': self.session.edge_session,
            'role': 'arduino', 'safety': 'armed', 'uptime_ms': str((100+self.clock.monotonic_ms()) & 0xffffffff)})))

    def head(self, actuator='fan'):
        return self.store.authority_head(physical.SITE, physical.DEVICE, actuator)

    def anchors(self, change):
        return list(self.store.journal_events(aggregate_id=change['change_uuid'], event_type='local.authority.timer'))

    def terminal(self, command_uuid):
        # Explicit synthetic result for tests of subsequent policy, not a timer ACK.
        with self.store.transaction():
            self.store.transition_command(command_uuid, 'completed', {'uptime_ms': 100, 'basis': 'output_applied'})

    def telemetry(self, *, batch=1, value=35):
        self.store.register_telemetry_sample({
            'boot_id': self.session.boot_id, 'edge_session': self.session.edge_session,
            'batch_seq': batch, 'batch_size': 6, 'index': 0, 'sensor_key': 'air_temperature',
            'unit': 'degC', 'status': 'ok', 'uptime_ms': self.session.current_uptime_ms(), 'value': value,
        }, self.clock.now_utc().isoformat(timespec='milliseconds').replace('+00:00', 'Z'))

    def install_rule(self, definition):
        self.store.replace_smart_rules([definition], updated_at=self.clock.now_utc().isoformat(timespec='milliseconds').replace('+00:00', 'Z'))

    async def test_exact_boundary_returns_once_without_command_ack_or_false_terminal(self):
        await self.submit()
        original = deepcopy(self.record())
        head = self.head()
        self.advance(299999)
        self.assertEqual(self.coordinator.expire_local_authorities(), ())
        self.advance(1)
        self.assertEqual(self.coordinator.expire_local_authorities(), ('fan',))
        returned = self.head()
        self.assertEqual((returned['mode'], returned['reason'], returned['previous_change_uuid']),
                         ('automatic', 'local_period_elapsed', head['change_uuid']))
        self.assertIsNone(self.store.active_external_hold('fan', now=physical.FIXTURE['now']))
        self.assertEqual(self.coordinator.expire_local_authorities(), ())
        self.assertEqual(self.head(), returned)
        self.assertEqual(self.record(), original)
        self.assertEqual(len(self.frames()), 1)
        self.assertIsNone(self.store.reported_state('fan'))

    async def test_wall_clock_forward_does_not_release_early(self):
        await self.submit()
        self.clock._now += timedelta(days=5)
        self.advance(299999)
        self.assertEqual(self.coordinator.expire_local_authorities(), ())
        self.advance(1)
        self.assertEqual(self.coordinator.expire_local_authorities(), ('fan',))

    async def test_wall_clock_backward_does_not_extend_priority_or_leave_old_hold(self):
        await self.submit()
        self.clock._now -= timedelta(days=5)
        self.advance(300000)
        self.assertEqual(self.coordinator.expire_local_authorities(), ('fan',))
        self.assertIsNone(self.store.active_external_hold('fan', now=self.clock.now_utc().isoformat(timespec='milliseconds').replace('+00:00', 'Z')))

    async def test_duplicate_read_and_logout_do_not_renew_anchor(self):
        await self.submit()
        original = self.head()
        anchor = self.anchors(original)
        self.advance(150000)
        self.access.authorize_read(self.grant.token, channel=self.channel)
        await self.submit()
        self.access.close_channel(self.channel)
        self.assertEqual(self.anchors(original), anchor)
        self.advance(150000)
        self.assertEqual(self.coordinator.expire_local_authorities(), ('fan',))
        self.assertEqual(len(self.frames()), 1)

    async def test_edge_restart_same_boot_keeps_original_monotonic_deadline(self):
        await self.submit()
        self.advance(120000)
        self.store.close()
        self.store.open()
        self.coordinator = self.coordinator_for(local_recovery=self.access)
        self.clock._now += timedelta(days=3)
        self.assertEqual(self.coordinator.expire_local_authorities(), ())
        self.advance(180000)
        self.assertEqual(self.coordinator.expire_local_authorities(), ('fan',))

    async def test_new_boot_restores_only_original_utc_remainder_and_persists_it(self):
        await self.submit()
        original = self.head()
        self.clock = FakeClock(physical.NOW + timedelta(seconds=120), epoch='second-boot')
        self.session.clock = self.clock
        self.coordinator = self.coordinator_for(local_recovery=self.access)
        self.assertEqual(self.coordinator.expire_local_authorities(), ())
        restored = self.anchors(original)[-1]['payload']
        self.assertEqual(restored['remaining_ms'], 180000)
        self.clock._now += timedelta(days=3)
        self.store.close()
        self.store.open()
        self.coordinator = self.coordinator_for(local_recovery=self.access)
        self.advance(179999)
        self.assertEqual(self.coordinator.expire_local_authorities(), ())
        self.advance(1)
        self.assertEqual(self.coordinator.expire_local_authorities(), ('fan',))
        self.assertEqual(len(self.anchors(original)), 2)

    async def test_boot_after_original_deadline_returns_immediately_without_replaying(self):
        await self.submit()
        self.clock = FakeClock(physical.NOW + timedelta(seconds=301), epoch='new-boot')
        self.session.clock = self.clock
        self.coordinator = self.coordinator_for(local_recovery=self.access)
        self.assertEqual(self.coordinator.expire_local_authorities(), ('fan',))
        self.assertEqual(len(self.frames()), 1)

    async def test_proven_pre_timer_admission_uses_its_original_date_not_new_five_minutes(self):
        with patch.object(self.coordinator, '_record_timer_anchor'):
            await self.submit()
        original = deepcopy(self.record())
        self.advance(120000)
        self.assertEqual(self.coordinator.expire_local_authorities(), ())
        self.assertEqual(self.anchors(self.head())[0]['payload']['remaining_ms'], 180000)
        self.advance(180000)
        self.assertEqual(self.coordinator.expire_local_authorities(), ('fan',))
        self.assertEqual(self.record(), original)

    async def test_missing_physical_admission_metadata_does_not_start_a_timer(self):
        physical.FencedPhysicalAdmissionTests.intervene(self)
        self.advance(400000)
        before = self.head()
        self.assertEqual(self.coordinator.expire_local_authorities(), ())
        self.assertEqual(self.head(), before)
        self.assertEqual(self.anchors(before), [])

    async def test_invalid_boot_utc_is_diagnostic_and_does_not_stop_another_actuator(self):
        led = PhysicalCommand(str(uuid4()), CommandOperation.SET_STATE, actuator_key='led_lamp', state=1)
        await self.submit(led)
        self.clock._now += timedelta(days=1)
        await self.submit()
        self.clock = FakeClock(physical.NOW + timedelta(hours=1), epoch='new-boot')
        self.session.clock = self.clock
        self.coordinator = self.coordinator_for(local_recovery=self.access)
        self.assertEqual(self.coordinator.expire_local_authorities(), ('led_lamp',))
        self.assertEqual(self.head()['mode'], 'local')
        self.assertEqual(self.coordinator.expire_local_authorities(), ())
        errors = list(self.store.journal_events(event_type='local.authority.clock_unavailable'))
        self.assertEqual(len(errors), 1)

    async def test_monotonic_regression_never_fabricates_expiry(self):
        self.advance(1000)
        await self.submit()
        before = self.head()
        self.clock._monotonic_ms = 999
        self.assertEqual(self.coordinator.expire_local_authorities(), ())
        self.assertEqual(self.head(), before)
        self.assertEqual(len(list(self.store.journal_events(event_type='local.authority.clock_unavailable'))), 1)

    async def test_return_rollback_keeps_original_head_hold_and_outbox(self):
        await self.submit()
        before = self.head()
        pending = list(self.store.pending_outbox(100))
        self.advance(300000)
        for method in ('record_authority_change', 'release_external_hold', 'append_journal'):
            with self.subTest(method=method), patch.object(self.store, method, side_effect=StoreError('synthetic rollback')):
                with self.assertRaises(StoreError):
                    self.coordinator.expire_local_authorities()
            self.assertEqual(self.head(), before)
            self.assertEqual(list(self.store.pending_outbox(100)), pending)
            self.assertIsNotNone(self.store.active_external_hold('fan', now=physical.FIXTURE['now']))
        self.assertEqual(self.coordinator.expire_local_authorities(), ('fan',))

    async def test_new_intervention_replaces_only_its_timer_and_old_expiry_cannot_release_it(self):
        await self.submit()
        first = self.head()
        self.advance(100000)
        newer = PhysicalCommand(str(uuid4()), CommandOperation.SET_STATE, actuator_key='fan', state=1)
        await self.submit(newer)
        second = self.head()
        self.assertNotEqual(first['change_uuid'], second['change_uuid'])
        self.advance(200000)
        self.assertEqual(self.coordinator.expire_local_authorities(), ())
        self.advance(100000)
        self.assertEqual(self.coordinator.expire_local_authorities(), ('fan',))
        self.assertEqual(self.head()['previous_change_uuid'], second['change_uuid'])

    async def test_new_local_intervention_after_utc_rollback_replaces_old_hold_causally(self):
        await self.submit()
        self.advance(100000)
        self.clock._now -= timedelta(hours=1)
        newer = PhysicalCommand(str(uuid4()), CommandOperation.SET_STATE, actuator_key='fan', state=1)
        await self.submit(newer)
        hold = self.store.active_external_hold('fan', now='2000-01-01T00:00:00.000Z')
        self.assertEqual(hold['command_uuid'], newer.command_uuid)
        self.advance(300000)
        self.assertEqual(self.coordinator.expire_local_authorities(), ('fan',))
        self.assertIsNone(self.store.active_external_hold('fan', now='2000-01-01T00:00:00.000Z'))

    async def test_other_and_global_holds_are_not_deleted_by_return(self):
        await self.submit()
        self.store.record_external_hold('*', str(uuid4()), hold_until='2099-01-01T00:00:00.000Z', updated_at=physical.FIXTURE['now'])
        self.advance(300000)
        self.assertEqual(self.coordinator.expire_local_authorities(), ('fan',))
        self.assertEqual(self.store.active_external_hold('fan', now=physical.FIXTURE['now'])['actuator_key'], '*')

    async def test_corrupt_anchor_hash_is_not_a_reason_to_release(self):
        await self.submit()
        read = self.store.journal_events

        def corrupt(**kwargs):
            items = list(read(**kwargs))
            if kwargs.get('event_type') == 'local.authority.timer':
                return iter([{**item, 'payload': {**item['payload'], 'change_hash': '0'*64}} for item in items])
            return iter(items)

        self.advance(300000)
        with patch.object(self.store, 'journal_events', side_effect=corrupt), self.assertRaises(StoreError):
            self.coordinator.expire_local_authorities()
        self.assertEqual(self.head()['mode'], 'local')

    async def test_return_sync_uses_existing_causal_publication_and_never_makes_physical_result(self):
        await self.submit()
        self.advance(300000)
        self.coordinator.expire_local_authorities()
        api = FakeCentralApi()
        await api.connect()
        mapper = SyncV1EventMapper(store=self.store, site_key=physical.SITE, device_key=physical.DEVICE)
        sync = SyncCoordinator(store=self.store, central_api=api, mapper=mapper, clock=self.clock)
        try:
            for _ in range(4):
                await sync.flush_once()
            self.assertEqual([c['reason'] for c in api.authority_calls], ['initialized', 'local_command', 'local_period_elapsed'])
            self.assertEqual(api.ingest_calls, [])
            self.assertEqual(self.record()['status'], 'received')
            self.assertEqual(len(self.frames()), 1)
        finally:
            await api.close()

    async def test_rule_returns_with_new_generation_even_with_same_usable_evidence_and_target(self):
        definition = rule(freshness_seconds=1000)
        self.install_rule(definition)
        self.telemetry()
        runner = SmartRuleRunner(store=self.store, coordinator=self.coordinator, clock=self.clock)
        self.assertEqual((await runner.tick()).dispatched, 1)
        first = self.store.smart_rule_intent('fan')['command_uuid']
        self.terminal(first)
        self.local = PhysicalCommand(str(uuid4()), CommandOperation.SET_STATE, actuator_key='fan', state=0)
        await self.submit()
        self.terminal(self.local.command_uuid)
        self.advance(300000)
        self.coordinator.expire_local_authorities()
        self.assertEqual((await runner.tick()).dispatched, 1)
        latest = self.store.smart_rule_intent('fan')['command_uuid']
        self.assertNotEqual(first, latest)
        self.assertEqual(self.store.command_record(latest)['payload']['authority_snapshot']['change_uuid'], self.head()['change_uuid'])
        self.assertEqual(len(self.frames()), 3)

    async def test_stale_telemetry_after_return_cannot_replay_an_old_rule(self):
        self.install_rule(rule())
        self.telemetry()
        await self.submit()
        self.advance(300000)
        self.coordinator.expire_local_authorities()
        result = await SmartRuleRunner(store=self.store, coordinator=self.coordinator, clock=self.clock).tick()
        self.assertEqual((result.dispatched, result.suppressed), (0, 1))
        self.assertEqual(len(self.frames()), 1)

    async def test_changed_rule_is_used_after_return_and_disabled_rule_does_not_run(self):
        self.install_rule(rule())
        await self.submit()
        self.terminal(self.local.command_uuid)
        self.advance(300000)
        self.coordinator.expire_local_authorities()
        self.install_rule(rule(version=2, is_enabled=False))
        self.telemetry()
        runner = SmartRuleRunner(store=self.store, coordinator=self.coordinator, clock=self.clock)
        self.assertEqual((await runner.tick()).dispatched, 0)
        self.install_rule(rule(version=3, active_state=0, inactive_state=1))
        self.assertEqual((await runner.tick()).dispatched, 1)
        latest = self.store.command_record(self.store.smart_rule_intent('fan')['command_uuid'])
        self.assertEqual((latest['payload']['request']['state'], latest['payload']['local_registration']['actor']['rule_version']), (0, 3))

    async def test_uncertain_local_result_still_blocks_contradictory_rule_after_period(self):
        self.install_rule(rule(active_state=0, inactive_state=1))
        await self.submit()
        self.advance(300000)
        self.coordinator.expire_local_authorities()
        self.telemetry()
        runner = SmartRuleRunner(store=self.store, coordinator=self.coordinator, clock=self.clock)
        self.assertEqual((await runner.tick()).dispatched, 0)
        self.assertIsNone(self.store.smart_rule_intent('fan'))
        # The blocked rule's physical deadline can expire without creating a
        # memo claiming it was applied. Fresh evidence later allows reevaluation.
        self.advance(6000)
        self.assertEqual((await runner.tick()).dispatched, 0)
        self.assertIsNone(self.store.smart_rule_intent('fan'))
        self.terminal(self.local.command_uuid)
        self.telemetry(batch=2)
        self.assertEqual((await runner.tick()).dispatched, 1)
        self.assertEqual(len(self.frames()), 2)

    async def test_old_remote_request_stays_rejected_after_actual_timer_return(self):
        body = await self.receive()
        await self.submit()
        self.advance(300000)
        self.clock._now = physical.NOW  # still-valid remote TTL, elapsed monotonic hold
        self.coordinator.expire_local_authorities()
        ingress = MqttIntentIngress(store=self.store, site_key=physical.SITE, device_key=physical.DEVICE,
                                    command_ingress=DesktopCommandIngress(self.coordinator))
        result = await ingress.handle(physical.TOPIC, body, now=self.clock.now_utc(), transport='https')
        self.assertEqual(result.status, 'rejected')
        self.assertIsNone(self.store.command_record(self.command_id))
        self.assertEqual(len(self.frames()), 1)

    async def test_tick_without_local_head_never_opens_write_transaction(self):
        with patch.object(self.store, 'transaction', side_effect=StoreError('unexpected no-op write')):
            self.assertEqual(self.coordinator.expire_local_authorities(), ())

    async def test_timer_holds_for_one_actuator_do_not_delay_another(self):
        await self.submit()
        self.advance(100000)
        led = PhysicalCommand(str(uuid4()), CommandOperation.SET_STATE, actuator_key='led_lamp', state=1)
        await self.submit(led)
        self.advance(200000)
        self.assertEqual(self.coordinator.expire_local_authorities(), ('fan',))
        self.assertEqual(self.head('led_lamp')['mode'], 'local')
        self.advance(100000)
        self.assertEqual(self.coordinator.expire_local_authorities(), ('led_lamp',))

    async def test_existing_worker_returns_authority_even_without_ready_physical_link(self):
        import asyncio
        await self.submit()
        self.advance(300000)
        stop = asyncio.Event()
        worker = CommandRecoveryWorker(coordinator=self.coordinator, link=type('Offline', (), {'ready': False})(), clock=self.clock)

        async def finish(*args):
            stop.set()

        with patch.object(self.clock, 'sleep', side_effect=finish):
            await worker.run(stop)
        self.assertEqual(self.head()['mode'], 'automatic')
        self.assertEqual(len(self.frames()), 1)


class MonotonicEpochTests(unittest.TestCase):
    def test_system_epoch_uses_valid_kernel_boot_uuid_and_falls_back_without_it(self):
        boot = '12345678-1234-4234-8234-123456789abc'
        with patch.object(Path, 'read_text', return_value=boot):
            self.assertEqual(SystemClock().monotonic_epoch(), 'boot:'+boot)
        with patch.object(Path, 'read_text', side_effect=OSError('synthetic absent proc')):
            first, second = SystemClock(), SystemClock()
            self.assertTrue(first.monotonic_epoch().startswith('process:'))
            self.assertNotEqual(first.monotonic_epoch(), second.monotonic_epoch())
