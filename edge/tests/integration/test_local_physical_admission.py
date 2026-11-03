"""Owner-only local admission with real session auth and a synthetic serial peer."""

import asyncio
from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import patch
from uuid import uuid4

from hydrobox_edge.application.local_recovery import LocalRecoveryAccess
from hydrobox_edge.application.sync_v1_mapper import SyncV1EventMapper
from hydrobox_edge.application.sync_coordinator import SyncCoordinator
from hydrobox_edge.adapters.simulation import FakeCentralApi
from hydrobox_edge.domain.commands import CommandOperation, PhysicalCommand
from hydrobox_edge.domain.errors import CommandAuthorityBlocked, CommandHandoffBlocked, StoreError, TransientAdapterError
from hydrobox_edge.domain.local_recovery import RecoveryDenied
from tests.integration import test_fenced_physical_admission as physical
from tests.integration.test_local_recovery_access import SyntheticHasher
from tests.integration.test_physical_link import eventually
from tests.unit.test_local_recovery import PASSWORD, credential


class LocalPhysicalAdmissionTests(unittest.IsolatedAsyncioTestCase):
    coordinator_for = physical.FencedPhysicalAdmissionTests.coordinator_for
    frames = physical.FencedPhysicalAdmissionTests.frames
    start_writer_blocker = physical.FencedPhysicalAdmissionTests.start_writer_blocker
    intervene = physical.FencedPhysicalAdmissionTests.intervene
    receive = physical.FencedPhysicalAdmissionTests.receive

    async def asyncSetUp(self):
        await physical.FencedPhysicalAdmissionTests.asyncSetUp(self)
        self.access = LocalRecoveryAccess(store=self.store, clock=self.clock, hasher=SyntheticHasher())
        self.credential = credential()
        self.access.install_credential_for_owner(self.credential)
        self.channel = object()
        self.grant = await self.access.login(PASSWORD, channel=self.channel)
        self.coordinator = self.coordinator_for(local_recovery=self.access)
        self.local = PhysicalCommand(str(uuid4()), CommandOperation.SET_STATE, actuator_key='fan', state=1)

    async def asyncTearDown(self):
        await self.access.aclose()
        await physical.FencedPhysicalAdmissionTests.asyncTearDown(self)

    async def submit(self, command=None, **kwargs):
        return await self.coordinator.submit_local(command or self.local,
            token=kwargs.pop('token', self.grant.token), channel=kwargs.pop('channel', self.channel), **kwargs)

    def record(self):
        return self.store.command_record(self.local.command_uuid)

    async def test_first_write_commits_actor_authority_hold_and_attempt_before_io(self):
        send = self.serial.send

        async def inspect(wire):
            record = self.record()
            self.assertEqual(record['origin'], 'local_recovery')
            self.assertEqual(record['payload']['local_registration']['actor'], {
                'kind': 'local_recovery', 'principal_uuid': self.credential.principal_uuid,
                'generation': self.credential.generation})
            self.assertEqual(self.store.command_attempt_count(self.local.command_uuid), 1)
            self.assertEqual(self.store.authority_head(physical.SITE, physical.DEVICE, 'fan')['command_uuid'], self.local.command_uuid)
            self.assertEqual(self.store.active_external_hold('fan', now=physical.FIXTURE['now'])['command_uuid'], self.local.command_uuid)
            await send(wire)

        with patch.object(self.serial, 'send', side_effect=inspect):
            result = await self.submit()
        self.assertEqual((result.status, result.sent), ('received', True))
        self.assertEqual(len(self.frames()), 1)
        self.assertIsNone(self.store.reported_state('fan'))
        self.assertEqual(self.grant.principal.scopes, ('sensors.read', 'actuators.state.read'))
        for secret in (self.grant.token, PASSWORD, self.credential.verifier.hex()):
            self.assertNotIn(secret, str(self.record()) + str(list(self.store.journal_events()))
                            + str(list(self.store.pending_outbox(100))))

    async def test_missing_head_initializes_once_in_the_same_transaction(self):
        self.local = PhysicalCommand(str(uuid4()), CommandOperation.SET_STATE, actuator_key='led_lamp', state=1)
        await self.submit()
        change = self.store.authority_head(physical.SITE, physical.DEVICE, 'led_lamp')
        self.assertEqual(change['reason'], 'local_command')
        previous = self.store.authority_change(change['previous_change_uuid'])
        self.assertEqual(previous['reason'], 'initialized')
        await self.submit()
        self.assertEqual(self.store.authority_head(physical.SITE, physical.DEVICE, 'led_lamp'), change)
        self.assertEqual(len(self.frames()), 1)

    async def test_invalid_token_channel_or_missing_owner_never_admits(self):
        for kwargs in ({'token': '0' * 64}, {'channel': object()}):
            with self.subTest(kwargs=list(kwargs)), self.assertRaises(RecoveryDenied):
                await self.submit(**kwargs)
        with self.assertRaises(CommandHandoffBlocked):
            await self.coordinator_for().submit_local(self.local, token=self.grant.token, channel=self.channel)
        self.assertIsNone(self.record())
        self.assertEqual(self.frames(), [])

    async def test_all_off_run_for_and_peristaltic_are_not_local_recovery_actions(self):
        invalid = [PhysicalCommand(str(uuid4()), CommandOperation.ALL_OFF),
                   PhysicalCommand(str(uuid4()), CommandOperation.RUN_FOR, actuator_key='fan', duration_ms=100),
                   PhysicalCommand(str(uuid4()), CommandOperation.SET_STATE, actuator_key='flora_micro_pump', state=1)]
        for command in invalid:
            with self.subTest(command=command.operation), self.assertRaises(CommandHandoffBlocked):
                await self.submit(command)
        self.assertEqual(self.frames(), [])

    async def test_logout_during_writer_wait_prevents_first_admission(self):
        blocker = await self.start_writer_blocker()
        queued = asyncio.create_task(self.submit())
        await eventually(lambda: self.link._pending_sends == 2)
        self.access.close_channel(self.channel)
        self.serial.release_commands.set()
        await blocker
        with self.assertRaises(RecoveryDenied):
            await queued
        self.assertIsNone(self.record())
        self.assertEqual(self.store.authority_head(physical.SITE, physical.DEVICE, 'fan'), self.initial)
        self.assertTrue(self.link.ready)

    async def test_rotation_during_writer_wait_prevents_first_admission(self):
        blocker = await self.start_writer_blocker()
        queued = asyncio.create_task(self.submit())
        await eventually(lambda: self.link._pending_sends == 2)
        self.access.install_credential_for_owner(credential())
        self.serial.release_commands.set()
        await blocker
        with self.assertRaises(RecoveryDenied):
            await queued
        self.assertIsNone(self.record())
        self.assertEqual(len(self.frames()), 1)

    async def test_duplicate_and_concurrent_calls_never_renew_hold_or_repeat_command(self):
        results = await asyncio.gather(self.submit(), self.submit())
        self.assertEqual(sum(r.sent for r in results), 1)
        original = deepcopy(self.record())
        head = self.store.authority_head(physical.SITE, physical.DEVICE, 'fan')
        hold = self.store.active_external_hold('fan', now=physical.FIXTURE['now'])
        self.clock.advance_ms(800)
        await self.submit()
        await self.submit()
        self.assertEqual(self.record(), original)
        self.assertEqual(self.store.authority_head(physical.SITE, physical.DEVICE, 'fan'), head)
        self.assertEqual(self.store.active_external_hold('fan', now=physical.FIXTURE['now']), hold)
        self.assertEqual(len(self.frames()), 1)
        self.assertEqual(len(self.frames('QUERY')), 1)

    async def test_different_target_or_rotated_actor_cannot_reuse_uuid(self):
        await self.submit()
        changed = PhysicalCommand(self.local.command_uuid, CommandOperation.SET_STATE, actuator_key='fan', state=0)
        with self.assertRaises(CommandHandoffBlocked):
            await self.submit(changed)
        self.access.install_credential_for_owner(credential())
        grant = await self.access.login(PASSWORD, channel=self.channel)
        with self.assertRaises(CommandHandoffBlocked):
            await self.submit(token=grant.token)
        self.assertEqual(len(self.frames()), 1)

    async def test_contradictory_uncertain_remote_blocks_local_until_terminal_evidence(self):
        await self.receive()
        await self.coordinator.submit_fenced(self.command_id)
        self.local = PhysicalCommand(str(uuid4()), CommandOperation.SET_STATE, actuator_key='fan',
                                     state=1 - self.command['payload']['target_state'])
        with self.assertRaises(CommandAuthorityBlocked):
            await self.submit()
        self.assertIsNone(self.record())
        self.assertEqual(self.store.authority_head(physical.SITE, physical.DEVICE, 'fan'), self.initial)
        # Synthetic durable terminal evidence; no application code fabricates it.
        with self.store.transaction():
            self.store.transition_command(self.command_id, 'completed', {'uptime_ms': 100, 'basis': 'output_applied'})
        await self.submit()
        self.assertEqual(len(self.frames()), 2)

    async def test_remote_attempt_while_local_is_queued_is_rechecked_inside_writer(self):
        blocker = await self.start_writer_blocker()
        await self.receive()
        remote = asyncio.create_task(self.coordinator.submit_fenced(self.command_id))
        await eventually(lambda: self.link._pending_sends == 2)
        self.local = PhysicalCommand(str(uuid4()), CommandOperation.SET_STATE, actuator_key='fan',
                                     state=1 - self.command['payload']['target_state'])
        local = asyncio.create_task(self.submit())
        await eventually(lambda: self.link._pending_sends == 3)
        self.serial.release_commands.set()
        await blocker
        await remote
        with self.assertRaises(CommandAuthorityBlocked):
            await local
        self.assertIsNone(self.record())
        self.assertEqual(len(self.frames()), 2)

    async def test_pending_other_actuator_does_not_block_local(self):
        await self.receive()
        await self.coordinator.submit_fenced(self.command_id)
        self.local = PhysicalCommand(str(uuid4()), CommandOperation.SET_STATE, actuator_key='led_lamp', state=0)
        self.assertTrue((await self.submit()).sent)
        self.assertEqual(len(self.frames()), 2)

    async def test_uncertain_safety_all_off_blocks_local_on_but_allows_off(self):
        await self.coordinator.submit(PhysicalCommand(str(uuid4()), CommandOperation.ALL_OFF), ttl_ms=5000)
        with self.assertRaises(CommandAuthorityBlocked):
            await self.submit()
        self.local = PhysicalCommand(str(uuid4()), CommandOperation.SET_STATE, actuator_key='fan', state=0)
        self.assertTrue((await self.submit()).sent)
        self.assertEqual(len(self.frames()), 2)

    async def test_automatic_rule_cannot_overwrite_uncertain_local_after_return(self):
        await self.submit()
        local = self.store.authority_head(physical.SITE, physical.DEVICE, 'fan')
        physical.FencedPhysicalAdmissionTests.return_automatic(self, local)
        self.clock.advance_ms(300000)
        # Install a current synthetic heartbeat synchronously: jumping a fake
        # clock five minutes is not a live stream of fragmented heartbeats.
        self.session.observe_heartbeat(physical.decode_frame(self.session.codec.encode('HEARTBEAT', 99, {
            'boot_id': self.session.boot_id, 'edge_session': self.session.edge_session,
            'role': 'arduino', 'safety': 'armed', 'uptime_ms': '300100'})))
        command = PhysicalCommand(str(uuid4()), CommandOperation.SET_STATE, actuator_key='fan', state=0)
        actor = physical.FencedPhysicalAdmissionTests.rule_actor(self)
        with self.assertRaises(CommandAuthorityBlocked):
            await self.coordinator.submit(command, ttl_ms=5000, origin='smart_rule', local_actor=actor)
        self.assertEqual(len(self.frames()), 1)

    async def test_completed_local_duplicate_keeps_terminal_and_never_writes_again(self):
        await self.submit()
        with self.store.transaction():
            self.store.transition_command(self.local.command_uuid, 'completed', {'uptime_ms': 100, 'basis': 'output_applied'})
        before = deepcopy(self.record())
        result = await self.submit()
        self.assertEqual((result.status, result.sent), ('completed', False))
        self.assertEqual(self.record(), before)
        self.assertEqual(len(self.frames()), 1)

    async def test_corrupt_local_source_cannot_become_a_recovery_query(self):
        await self.submit()
        read = self.store.command_record
        with patch.object(self.store, 'command_record', side_effect=lambda key: {
            **read(key), 'payload_hash': '0' * 64} if key == self.local.command_uuid else read(key)):
            with self.assertRaises(StoreError):
                await self.submit()
        self.assertEqual(len(self.frames('QUERY')), 0)
        self.assertEqual(len(self.frames()), 1)

    async def test_rollback_of_each_first_admission_boundary_never_offers_bytes(self):
        for method in ('register_command', 'record_authority_change', 'record_external_hold', 'append_journal'):
            with self.subTest(method=method), patch.object(self.store, method, side_effect=StoreError('synthetic rollback')):
                with self.assertRaises(StoreError):
                    await self.submit()
            self.assertIsNone(self.record())
            self.assertEqual(self.store.authority_head(physical.SITE, physical.DEVICE, 'fan'), self.initial)
            self.assertIsNone(self.store.active_external_hold('fan', now=physical.FIXTURE['now']))
            self.assertEqual(len(self.frames()), 0)
            self.assertTrue(self.link.ready)

    async def test_uncertain_write_survives_logout_and_recovery_only_queries(self):
        self.serial.fail_next_send = TransientAdapterError('synthetic uncertain write')
        with self.assertRaises(TransientAdapterError):
            await self.submit()
        original = deepcopy(self.record())
        head = self.store.authority_head(physical.SITE, physical.DEVICE, 'fan')
        self.access.close_channel(self.channel)
        await self.link.close()
        await self.link.connect()
        await asyncio.wait_for(self.link.handshake(), 5)
        results = await self.coordinator.recover_pending()
        self.assertEqual([(r.command_uuid, r.sent) for r in results], [(self.local.command_uuid, False)])
        self.assertEqual(self.record(), original)
        self.assertEqual(self.store.authority_head(physical.SITE, physical.DEVICE, 'fan'), head)
        self.assertEqual(self.frames(), [])

    async def test_same_session_reopen_without_login_only_queries_original_local_intent(self):
        await self.submit()
        original = deepcopy(self.record())
        self.access.close_channel(self.channel)
        self.store.close()
        self.store.open()
        self.coordinator = self.coordinator_for(local_recovery=self.access)
        await self.coordinator.recover_pending()
        await self.coordinator.recover_pending()
        self.assertEqual(self.record(), original)
        self.assertEqual(len(self.frames()), 1)
        self.assertEqual(len(self.frames('QUERY')), 1)

    async def test_prepared_metadata_stays_out_of_physical_recovery(self):
        local_change = self.intervene()
        self.assertEqual(await self.coordinator.recover_pending(), [])
        self.assertIsNone(self.store.command_record(local_change['command_uuid'])['payload'].get('local_authority'))
        self.assertEqual(self.frames(), [])

    async def test_no_guarded_writer_or_remote_uuid_never_becomes_local(self):
        other = self.coordinator_for(local_recovery=self.access, serial=SimpleNamespace(send=self.serial.send))
        with self.assertRaises(CommandHandoffBlocked):
            await other.submit_local(self.local, token=self.grant.token, channel=self.channel)
        await self.receive()
        self.local = PhysicalCommand(self.command_id, CommandOperation.SET_STATE, actuator_key='fan', state=1)
        with self.assertRaises(CommandHandoffBlocked):
            await self.submit()
        self.assertIsNone(self.record())
        self.assertEqual(self.frames(), [])

    async def test_writer_return_without_durable_admission_cannot_claim_success(self):
        for returned in (False, True):
            with self.subTest(returned=returned), patch.object(self.link, 'send_guarded', return_value=returned):
                with self.assertRaises(StoreError):
                    await self.submit()
            self.assertIsNone(self.record())
            self.assertEqual(self.store.authority_head(physical.SITE, physical.DEVICE, 'fan'), self.initial)
            self.assertEqual(self.frames(), [])

    async def test_existing_sync_registers_original_actor_then_causal_authority_without_fake_result(self):
        await self.submit()
        mapper = SyncV1EventMapper(store=self.store, site_key=physical.SITE, device_key=physical.DEVICE)
        self.assertIsNone(mapper.pending_batch())
        api = FakeCentralApi()
        await api.connect()
        sync = SyncCoordinator(store=self.store, central_api=api, mapper=mapper, clock=self.clock)
        try:
            for _ in range(3):
                await sync.flush_once()
            self.assertEqual(api.registration_calls[0]['actor'], self.record()['payload']['local_registration']['actor'])
            self.assertEqual([c['reason'] for c in api.authority_calls], ['initialized', 'local_command'])
            self.assertEqual(self.store.local_command_registration(self.local.command_uuid)['status'], 'sent')
            self.assertEqual(self.store.local_command_authority(self.local.command_uuid)['status'], 'sent')
            self.assertEqual(api.ingest_calls, [])
            self.assertEqual(len(self.frames()), 1)
        finally:
            await api.close()


if __name__ == '__main__':
    unittest.main()
