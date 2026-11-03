"""MQTT/HTTPS original evidence reaches the guarded simulated writer; no HIL."""

import asyncio
from copy import deepcopy
from datetime import datetime, timedelta
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from uuid import uuid4
from types import SimpleNamespace

from hydrobox_edge.adapters.serial.physical_link import PhysicalLink
from hydrobox_edge.adapters.serial.protocol_v1 import ProtocolV1Codec, decode_frame
from hydrobox_edge.adapters.simulation import FakeClock, FakeSerialTransport, FakeCentralApi
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.command_coordinator import CommandCoordinator
from hydrobox_edge.application.catch_up_coordinator import CatchUpCoordinator
from hydrobox_edge.application.desktop_command_ingress import DesktopCommandIngress
from hydrobox_edge.application.mqtt_ingress import MqttIntentIngress
from hydrobox_edge.application.physical_session import PhysicalSession
from hydrobox_edge.application.sync_v1_mapper import SyncV1EventMapper
from hydrobox_edge.domain.commands import CommandOperation, PhysicalCommand
from hydrobox_edge.domain.control_authority import fenced_command_topic
from hydrobox_edge.domain.errors import CommandAuthorityBlocked, CommandHandoffBlocked, ProtocolViolation, StoreError, TransientAdapterError
from hydrobox_edge.domain.local_command_registration import intent_hash
from hydrobox_edge.domain.sync_v1 import canonical_json
import hashlib
from tests.integration.test_physical_link import ScriptedSerial, eventually


ROOT = Path(__file__).parents[3]
FIXTURE = json.loads((ROOT/'protocol/control-authority/v1/golden_authority.json').read_text())
NOW = datetime.fromisoformat(FIXTURE['now'].replace('Z', '+00:00'))
SITE, DEVICE = 'site_main', 'edge_main'
TOPIC = fenced_command_topic(SITE, DEVICE)


class FencedPhysicalAdmissionTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.directory = tempfile.TemporaryDirectory()
        self.store = SQLiteEventStore(Path(self.directory.name)/'edge.sqlite3')
        self.store.open()
        self.clock = FakeClock(NOW)
        self.serial = ScriptedSerial()
        self.session = PhysicalSession(str(uuid4()), clock=self.clock, codec=ProtocolV1Codec(),
                                       session_id_factory=lambda: str(uuid4()))
        self.link = PhysicalLink(transport=self.serial, session=self.session, store=self.store, poll_seconds=.005)
        await self.link.connect()
        await asyncio.wait_for(self.link.handshake(), 5)
        self.coordinator = self.coordinator_for()
        self.initial = deepcopy(FIXTURE['valid'][0]['change'])
        self.command = deepcopy(FIXTURE['command'])
        self.command['authority_change_uuid'] = self.initial['change_uuid']
        self.command_id = self.command['message_id']
        with self.store.transaction():
            self.store.record_authority_change(self.initial)

    async def asyncTearDown(self):
        self.serial.release_commands.set()
        await self.link.close()
        self.store.close()
        self.directory.cleanup()

    def coordinator_for(self, **kwargs):
        return CommandCoordinator(serial=kwargs.pop('serial', self.link), store=self.store,
                                  session=self.session, site_key=kwargs.pop('site_key', SITE),
                                  device_key=DEVICE, **kwargs)

    async def receive(self):
        body = json.dumps(self.command, separators=(',', ':')).encode()
        result = await MqttIntentIngress(store=self.store, site_key=SITE, device_key=DEVICE).handle(
            TOPIC, body, now=self.clock.now_utc())
        self.assertFalse(result.handed_off)
        return body

    def intervene(self):
        local = deepcopy(FIXTURE['valid'][1]['change'])
        registration = json.loads((ROOT/'protocol/local-command/v1/golden_registrations.json').read_text())['valid'][0]['registration']
        registration['command_uuid'] = local['command_uuid']
        with self.store.transaction():
            self.store.register_command(local['command_uuid'], {
                'local_registration': registration, 'local_intent_hash': intent_hash(registration),
                'local_site_key': SITE,
            }, origin='local_recovery', actuator_key='fan')
            self.store.record_authority_change(local)
        return local

    def return_automatic(self, local):
        returned = {**FIXTURE['valid'][3]['change'], 'previous_change_uuid': local['change_uuid']}
        with self.store.transaction():
            self.store.record_authority_change(returned)
        return returned

    def frames(self, kind='COMMAND'):
        return [f for f in map(decode_frame, self.serial.sent) if f.message_type == kind]

    def dispatch_attempts(self):
        return self.store.command_attempt_count(self.command_id)

    def rejections(self):
        return [x for x in self.store.pending_outbox(100) if x['topic'] == 'command_rejected']

    async def queue_behind_write(self):
        self.serial.hold_commands = True
        blocker = asyncio.create_task(self.coordinator.submit(
            PhysicalCommand(str(uuid4()), CommandOperation.ALL_OFF), ttl_ms=5000))
        await asyncio.wait_for(self.serial.command_started.wait(), 1)
        queued = asyncio.create_task(self.coordinator.submit_fenced(self.command_id))
        await eventually(lambda: self.link._pending_sends == 2)
        return blocker, queued

    async def release(self, tasks):
        self.serial.release_commands.set()
        return await asyncio.wait_for(asyncio.gather(*tasks), 2)

    async def test_first_admission_commits_original_source_and_attempt_before_transport(self):
        body = await self.receive()
        send = self.serial.send

        async def inspect(wire):
            if decode_frame(wire).message_type == 'COMMAND':
                record = self.store.command_record(self.command_id)
                self.assertEqual(record['payload']['fenced_source']['authority_change_uuid'], self.initial['change_uuid'])
                self.assertEqual(self.dispatch_attempts(), 1)
                self.assertEqual(self.store.mqtt_message_record(self.command_id)['payload'], body)
            await send(wire)

        with patch.object(self.serial, 'send', side_effect=inspect):
            result = await self.coordinator.submit_fenced(self.command_id)
        self.assertEqual((result.status, result.sent), ('received', True))
        self.assertEqual(len(self.frames()), 1)
        self.assertIsNone(self.store.reported_state('fan'))
        self.assertEqual(self.rejections(), [])

    async def test_queue_wait_does_not_create_physical_admission_and_changed_head_denies(self):
        await self.receive()
        tasks = await self.queue_behind_write()
        try:
            self.assertIsNone(self.store.command_record(self.command_id))
            self.assertEqual(self.dispatch_attempts(), 0)
            local = self.intervene()
            self.return_automatic(local)
        finally:
            results = await self.release(tasks)
        self.assertEqual((results[1].status, results[1].sent), ('rejected', False))
        self.assertEqual(len(self.frames()), 1)  # only the synthetic blocker
        self.assertIsNone(self.store.command_record(self.command_id))
        rejection, = self.rejections()
        self.assertEqual(rejection['payload']['authority_change_uuid'], self.initial['change_uuid'])
        mapped = SyncV1EventMapper(store=self.store, site_key=SITE, device_key=DEVICE).pending_batch()
        self.assertTrue(any(event['event_type']=='command.rejected' for event in mapped.batch['events']))
        self.assertTrue(self.link.ready)

    async def test_original_utc_expiry_is_checked_after_serial_wait(self):
        self.command['expires_at'] = (NOW+timedelta(milliseconds=100)).isoformat(timespec='milliseconds').replace('+00:00','Z')
        await self.receive()
        tasks = await self.queue_behind_write()
        try:
            self.clock.advance_ms(150)
        finally:
            results = await self.release(tasks)
        self.assertEqual((results[1].status, results[1].sent), ('expired', False))
        self.assertEqual(len(self.frames()), 1)
        self.assertEqual(self.dispatch_attempts(), 0)
        self.assertIsNone(self.store.command_record(self.command_id))
        self.assertEqual(self.rejections()[0]['payload']['reason'], 'message_expired')

    async def test_rollback_at_each_admission_boundary_leaves_no_physical_attempt(self):
        await self.receive()
        for method in ('register_command','record_external_hold','transition_mqtt_message','append_journal'):
            with self.subTest(method=method), patch.object(self.store, method, side_effect=StoreError('synthetic rollback')):
                with self.assertRaises(StoreError):
                    await self.coordinator.submit_fenced(self.command_id)
            self.assertIsNone(self.store.command_record(self.command_id))
            self.assertEqual(self.dispatch_attempts(), 0)
            self.assertEqual(self.frames(), [])
            self.assertTrue(self.link.ready)
            self.assertIsNone(self.store.active_external_hold('fan', now=FIXTURE['now']))

    async def test_cancel_while_queued_neither_admits_nor_dispatches(self):
        await self.receive()
        blocker, queued = await self.queue_behind_write()
        queued.cancel()
        with self.assertRaises(asyncio.CancelledError):
            await queued
        await self.release([blocker])
        self.assertIsNone(self.store.command_record(self.command_id))
        self.assertEqual(self.dispatch_attempts(), 0)
        self.assertEqual(len(self.frames()), 1)
        self.assertTrue(self.link.ready)

    async def test_duplicate_concurrent_calls_admit_once_and_keep_one_hold(self):
        await self.receive()
        a,b = await asyncio.gather(self.coordinator.submit_fenced(self.command_id),
                                   self.coordinator.submit_fenced(self.command_id))
        self.assertEqual(sum(x.sent for x in (a,b)), 1)
        self.assertEqual(len(self.frames()), 1)
        self.assertEqual(self.dispatch_attempts(), 1)
        before = self.store.active_external_hold('fan', now=FIXTURE['now'])
        await self.coordinator.submit_fenced(self.command_id)
        self.assertEqual(self.store.active_external_hold('fan', now=FIXTURE['now']), before)

    async def test_reopen_same_physical_session_reuses_original_envelope_and_budget(self):
        body = await self.receive()
        await self.coordinator.submit_fenced(self.command_id)
        first = self.frames()[0]
        self.store.close()
        self.store.open()
        self.coordinator = self.coordinator_for()
        self.clock.advance_ms(800)
        results = await self.coordinator.recover_pending()
        self.assertTrue(results[0].sent)
        self.assertEqual(self.frames()[1].fields, first.fields)
        self.assertNotEqual(self.frames()[1].seq, first.seq)
        self.assertEqual(self.store.mqtt_message_record(self.command_id)['payload'], body)
        self.assertEqual(self.dispatch_attempts(), 2)

    async def test_new_authority_after_uncertain_dispatch_queries_and_never_rejects_or_replays(self):
        await self.receive()
        await self.coordinator.submit_fenced(self.command_id)  # no ACK emitted
        self.intervene()
        results = await self.coordinator.recover_pending()
        self.assertFalse(results[0].sent)
        self.assertEqual(len(self.frames()), 1)
        self.assertEqual(len(self.frames('QUERY')), 1)
        await self.coordinator.recover_pending()
        self.assertEqual(len(self.frames('QUERY')), 1)
        self.assertEqual(self.dispatch_attempts(), 1)
        self.assertEqual(self.rejections(), [])
        self.assertEqual(self.store.command_record(self.command_id)['status'], 'received')
        self.assertEqual(self.store.mqtt_message_record(self.command_id)['status'], 'handed_off')

    async def test_retry_wait_rechecks_authority_without_incrementing_dispatch_budget(self):
        await self.receive()
        await self.coordinator.submit_fenced(self.command_id)
        self.clock.advance_ms(800)
        tasks = await self.queue_behind_write()
        try:
            self.intervene()
        finally:
            results = await self.release(tasks)
        self.assertFalse(results[1].sent)
        self.assertEqual(self.dispatch_attempts(), 1)
        self.assertEqual(len(self.frames()), 2)  # first v2 + blocker
        self.assertEqual(self.rejections(), [])

    async def test_write_failure_is_ambiguous_and_keeps_attempt_evidence(self):
        await self.receive()
        self.serial.fail_next_send = TransientAdapterError('synthetic uncertain write')
        with self.assertRaises(TransientAdapterError):
            await self.coordinator.submit_fenced(self.command_id)
        self.assertEqual(self.dispatch_attempts(), 1)
        self.assertEqual(self.store.command_record(self.command_id)['status'], 'received')
        self.assertEqual(self.rejections(), [])
        self.assertFalse(self.link.ready)

    async def test_physical_reconnect_never_replays_original_command(self):
        await self.receive()
        await self.coordinator.submit_fenced(self.command_id)
        before = self.session.edge_session
        await self.link.close()
        await self.link.connect()
        await asyncio.wait_for(self.link.handshake(), 5)
        self.assertNotEqual(before, self.session.edge_session)
        results = await self.coordinator.recover_pending()
        self.assertFalse(results[0].sent)
        self.assertEqual(len(self.frames()), 1)
        self.assertEqual(self.dispatch_attempts(), 1)

    async def test_completed_is_not_reissued_after_authority_changes(self):
        await self.receive()
        await self.coordinator.submit_fenced(self.command_id)
        with self.store.transaction():
            self.store.transition_command(self.command_id,'completed',{'uptime_ms':120,'basis':'output_applied'})
        self.intervene()
        result = await self.coordinator.submit_fenced(self.command_id)
        self.assertEqual((result.status,result.sent), ('completed',False))
        self.assertEqual(len(self.frames()),1)
        self.assertEqual(self.rejections(),[])

    async def test_payload_only_path_cannot_downgrade_a_pending_or_admitted_fenced_uuid(self):
        await self.receive()
        physical = PhysicalCommand(self.command_id,CommandOperation.SET_STATE,actuator_key='fan',state=1)
        with self.assertRaises(CommandHandoffBlocked):
            await self.coordinator.submit(physical,ttl_ms=5000)
        await self.coordinator.submit_fenced(self.command_id)
        with self.assertRaises(CommandHandoffBlocked):
            await self.coordinator.submit(physical,ttl_ms=5000)
        self.assertEqual(len(self.frames()),1)

    async def test_absent_original_wrong_site_and_unguarded_sender_fail_before_admission(self):
        with self.assertRaises(StoreError):
            await self.coordinator.submit_fenced(self.command_id)
        await self.receive()
        with self.assertRaises(StoreError):
            await self.coordinator_for(site_key='another_site').submit_fenced(self.command_id)
        with self.assertRaises(CommandHandoffBlocked):
            await self.coordinator_for(serial=SimpleNamespace(send=self.serial.send)).submit_fenced(self.command_id)
        self.assertEqual(self.frames(),[])
        self.assertIsNone(self.store.command_record(self.command_id))

    async def test_corrupt_original_or_physical_source_cannot_be_rebased(self):
        await self.receive()
        read = self.store.mqtt_message_record
        with patch.object(self.store,'mqtt_message_record',side_effect=lambda key:{**read(key),'payload':b'{}'}):
            with self.assertRaises(StoreError):
                await self.coordinator.submit_fenced(self.command_id)
        await self.coordinator.submit_fenced(self.command_id)
        read_command = self.store.command_record
        original = read_command(self.command_id)
        changed = deepcopy(original)
        changed['payload']['fenced_source']['authority_change_uuid'] = str(uuid4())
        with patch.object(self.store,'command_record',return_value=changed):
            with self.assertRaises(StoreError):
                await self.coordinator.submit_fenced(self.command_id)
        self.assertEqual(len(self.frames()),1)
        self.assertEqual(self.store.command_record(self.command_id),original)

    async def test_self_consistent_physical_payload_hash_cannot_change_original_action(self):
        await self.receive()
        await self.coordinator.submit_fenced(self.command_id)
        original = self.store.command_record(self.command_id)
        changed = deepcopy(original)
        changed['payload']['wire_fields']['state'] = str(1-self.command['payload']['target_state'])
        changed['payload_hash'] = hashlib.sha256(canonical_json(changed['payload']).encode('ascii')).hexdigest()
        self.clock.advance_ms(800)
        with patch.object(self.store,'command_record',return_value=changed):
            with self.assertRaises(StoreError):
                await self.coordinator.submit_fenced(self.command_id)
        self.assertEqual(len(self.frames()),1)
        self.assertEqual(self.dispatch_attempts(),1)

    async def test_unreadable_head_at_writer_does_not_send_or_break_the_link(self):
        await self.receive()
        tasks = await self.queue_behind_write()
        with patch.object(self.store,'authority_head',side_effect=StoreError('unavailable head')):
            self.serial.release_commands.set()
            await tasks[0]
            with self.assertRaises(StoreError):
                await tasks[1]
        self.assertEqual(len(self.frames()),1)
        self.assertIsNone(self.store.command_record(self.command_id))
        self.assertTrue(self.link.ready)

    async def test_guard_false_or_exception_or_invalid_result_never_writes(self):
        await self.receive()
        fields = self.session.command_envelope(2000)
        fields.update(command_uuid=self.command_id,operation='set_state',actuator_key='fan',state='1')
        wire = self.session.codec.encode('COMMAND',self.session.next_seq(),fields)
        self.assertFalse(await self.link.send_guarded(wire,before_write=lambda:False))
        def fail():raise StoreError('policy storage error')
        with self.assertRaises(StoreError):
            await self.link.send_guarded(wire,before_write=fail)
        with self.assertRaises(ProtocolViolation):
            await self.link.send_guarded(wire,before_write=lambda:None)
        self.assertEqual(self.frames(),[])
        self.assertTrue(self.link.ready)

    async def test_task_scheduling_between_writer_lock_and_transport_still_checks_original_fence(self):
        await self.receive()
        send_locked = self.link._send_locked

        async def schedule_change(wire, **kwargs):
            asyncio.get_running_loop().call_soon(self.intervene)
            return await send_locked(wire, **kwargs)

        with patch.object(self.link,'_send_locked',side_effect=schedule_change):
            result = await self.coordinator.submit_fenced(self.command_id)
        self.assertEqual((result.status,result.sent),('rejected',False))
        self.assertEqual(self.frames(),[])
        self.assertIsNone(self.store.command_record(self.command_id))

    async def test_rejection_publication_failure_rolls_back_decision_after_wait(self):
        await self.receive()
        tasks = await self.queue_behind_write()
        self.intervene()
        with patch.object(self.store,'enqueue_outbox',side_effect=StoreError('synthetic outbox failure')):
            self.serial.release_commands.set()
            await tasks[0]
            with self.assertRaises(StoreError):
                await tasks[1]
        self.assertEqual(self.store.mqtt_message_record(self.command_id)['status'],'received')
        self.assertEqual(list(self.store.journal_events(aggregate_id=self.command_id,
                                                      event_type='mqtt.message.rejected')),[])
        self.assertIsNone(self.store.command_record(self.command_id))
        self.assertEqual(self.rejections(),[])
        self.assertTrue(self.link.ready)

    async def test_utc_expiration_after_attempt_only_queries_without_fabricating_expiry(self):
        self.command['expires_at'] = (NOW+timedelta(milliseconds=100)).isoformat(timespec='milliseconds').replace('+00:00','Z')
        await self.receive()
        await self.coordinator.submit_fenced(self.command_id)
        self.clock.advance_ms(150)
        results = await self.coordinator.recover_pending()
        self.assertFalse(results[0].sent)
        self.assertEqual(len(self.frames()),1)
        self.assertEqual(len(self.frames('QUERY')),1)
        self.assertEqual(self.rejections(),[])
        self.assertEqual(self.store.command_record(self.command_id)['status'],'received')

    async def test_slow_admission_commit_cannot_extend_original_utc_validity(self):
        self.command['expires_at'] = (NOW+timedelta(milliseconds=100)).isoformat(timespec='milliseconds').replace('+00:00','Z')
        await self.receive()
        hold = self.store.record_external_hold

        def slow_hold(*args,**kwargs):
            hold(*args,**kwargs)
            self.clock.advance_ms(150)

        with patch.object(self.store,'record_external_hold',side_effect=slow_hold):
            result = await self.coordinator.submit_fenced(self.command_id)
        self.assertFalse(result.sent)
        self.assertEqual(self.frames(),[])
        self.assertEqual(self.dispatch_attempts(),1)
        self.assertEqual(self.store.mqtt_message_record(self.command_id)['status'],'handed_off')
        self.assertEqual(self.rejections(),[])
        await self.coordinator.recover_pending()
        self.assertEqual(len(self.frames('QUERY')),1)

    async def test_guard_that_consumes_physical_ttl_never_writes_expired_frame(self):
        await self.receive()
        fields = self.session.command_envelope(500)
        fields.update(command_uuid=self.command_id,operation='set_state',actuator_key='fan',state='1')
        wire = self.session.codec.encode('COMMAND',self.session.next_seq(),fields)

        def slow_guard():
            self.clock.advance_ms(600)
            return True

        with self.assertRaisesRegex(TransientAdapterError,'deadline elapsed'):
            await self.link.send_guarded(wire,before_write=slow_guard)
        self.assertEqual(self.frames(),[])
        self.assertTrue(self.link.ready)

    async def test_ingress_duplicate_after_physical_attempt_never_becomes_pre_dispatch_rejection(self):
        body = await self.receive()
        await self.coordinator.submit_fenced(self.command_id)
        self.intervene()
        result = await MqttIntentIngress(store=self.store,site_key=SITE,device_key=DEVICE).handle(
            TOPIC,body,now=self.clock.now_utc(),transport='https')
        self.assertEqual(result.status,'handed_off')
        self.assertEqual(self.rejections(),[])
        self.assertEqual(len(self.frames()),1)

    def legacy_command(self, actuator='fan'):
        return PhysicalCommand(str(uuid4()), CommandOperation.SET_STATE, actuator_key=actuator, state=1)

    def physical_ingress(self):
        return MqttIntentIngress(store=self.store, site_key=SITE, device_key=DEVICE,
                                 command_ingress=DesktopCommandIngress(self.coordinator))

    async def assert_admitted_transport_order(self, mqtt_first):
        api = FakeCentralApi()
        await api.connect()
        api.inject_command(self.command, 'synthetic-cursor')
        ingress = self.physical_ingress()
        catch_up = CatchUpCoordinator(store=self.store, central_api=api, ingress=ingress,
                                      site_key=SITE, device_key=DEVICE)
        # Preserve insertion order exactly as the existing HTTPS feed and
        # publisher do. Re-encoding with sorted keys is a byte conflict, even
        # when it describes the same JSON object; do not weaken deduplication.
        body = json.dumps(self.command, separators=(',', ':'), ensure_ascii=False).encode('utf-8')
        try:
            if mqtt_first:
                first = await ingress.handle(TOPIC, body, now=NOW)
                self.assertEqual((first.status, first.handed_off), ('handed_off', True))
            pulled = await catch_up.pull_once(now=NOW)
            self.assertEqual((pulled.inserted, pulled.duplicates), (0, 1) if mqtt_first else (1, 0))
            duplicate = await ingress.handle(TOPIC, body, now=NOW)
            self.assertEqual((duplicate.disposition, duplicate.status), ('duplicate', 'handed_off'))
            self.assertEqual(self.store.metadata('sync.commands.cursor.v1'), 'synthetic-cursor')
            self.assertEqual(len(self.frames()), 1)
            self.assertEqual(self.dispatch_attempts(), 1)
            self.assertEqual(self.store.mqtt_message_record(self.command_id)['payload'], body)
            self.assertIsNone(self.store.reported_state('fan'))
        finally:
            await api.close()

    async def test_real_ingress_mqtt_then_https_admits_once(self):
        await self.assert_admitted_transport_order(True)

    async def test_real_ingress_https_then_mqtt_admits_once(self):
        await self.assert_admitted_transport_order(False)

    async def test_concurrent_transport_deliveries_keep_one_original_attempt(self):
        ingress = self.physical_ingress()
        body = canonical_json(self.command).encode('ascii')
        results = await asyncio.gather(
            ingress.handle(TOPIC, body, now=NOW),
            ingress.handle(TOPIC, body, now=NOW, transport='https'))
        self.assertEqual([r.status for r in results], ['handed_off', 'handed_off'])
        self.assertEqual(len(self.frames()), 1)
        self.assertEqual(self.dispatch_attempts(), 1)
        self.assertEqual(len([x for x in self.store.pending_outbox(100) if x['topic']=='command_received']), 1)

    async def test_offline_ingress_reopens_original_inbox_and_recovers_without_new_receipt(self):
        ingress = self.physical_ingress()
        body = canonical_json(self.command).encode('ascii')
        with patch.object(self.session, 'require_active', side_effect=TransientAdapterError('synthetic offline')):
            result = await ingress.handle(TOPIC, body, now=NOW)
        self.assertEqual((result.status, result.handed_off), ('received', False))
        self.assertIsNone(self.store.command_record(self.command_id))
        self.store.close()
        self.store.open()
        self.coordinator = self.coordinator_for()
        recovered = await self.physical_ingress().recover_pending(now=NOW)
        self.assertEqual([(r.status, r.handed_off) for r in recovered], [('handed_off', True)])
        self.assertEqual(self.store.mqtt_message_record(self.command_id)['payload'], body)
        self.assertEqual(len(self.frames()), 1)
        self.assertEqual(self.dispatch_attempts(), 1)

    async def test_ingress_rejects_authority_changed_while_waiting_without_fake_ack(self):
        blocker = await self.start_writer_blocker()
        ingress = self.physical_ingress()
        queued = asyncio.create_task(ingress.handle(TOPIC, canonical_json(self.command).encode('ascii'), now=NOW))
        await eventually(lambda: self.link._pending_sends == 2)
        self.return_automatic(self.intervene())
        self.serial.release_commands.set()
        await asyncio.wait_for(blocker, 2)
        result = await asyncio.wait_for(queued, 2)
        self.assertEqual((result.status, result.handed_off), ('rejected', False))
        self.assertEqual(len(self.frames()), 1)
        self.assertIsNone(self.store.command_record(self.command_id))
        self.assertEqual(self.rejections()[0]['payload']['authority_change_uuid'], self.initial['change_uuid'])
        self.assertIsNone(self.store.reported_state('fan'))

    async def test_ingress_uncertain_write_never_reclassifies_attempt_or_replays_after_reconnect(self):
        ingress = self.physical_ingress()
        body = canonical_json(self.command).encode('ascii')
        self.serial.fail_next_send = TransientAdapterError('synthetic uncertain write')
        result = await ingress.handle(TOPIC, body, now=NOW)
        self.assertEqual((result.status, result.handed_off), ('handed_off', True))
        original = self.store.command_record(self.command_id)
        self.assertEqual(self.dispatch_attempts(), 1)
        self.intervene()
        again = await ingress.handle(TOPIC, body, now=NOW, transport='https')
        self.assertEqual(again.status, 'handed_off')
        await self.link.close()
        await self.link.connect()
        await asyncio.wait_for(self.link.handshake(), 5)
        await self.coordinator.recover_pending()
        self.assertEqual(self.store.command_record(self.command_id), original)
        self.assertEqual(self.frames(), [])
        self.assertEqual(self.dispatch_attempts(), 1)
        self.assertEqual(self.rejections(), [])

    async def test_ingress_same_session_reopen_and_missing_ack_keep_bounded_original_budget(self):
        ingress = self.physical_ingress()
        await ingress.handle(TOPIC, canonical_json(self.command).encode('ascii'), now=NOW)
        original = self.store.command_record(self.command_id)['payload']
        self.store.close()
        self.store.open()
        self.coordinator = self.coordinator_for()
        for _ in range(3):
            self.clock.advance_ms(800)
            await self.coordinator.recover_pending()
        self.assertEqual(len(self.frames()), 3)
        self.assertEqual(self.dispatch_attempts(), 3)
        self.assertEqual(len(self.frames('QUERY')), 1)
        self.assertEqual(self.store.command_record(self.command_id)['payload'], original)
        self.assertEqual(self.rejections(), [])

    def rule_actor(self):
        return {'kind': 'smart_rule', 'rule_uuid': str(uuid4()),
                'rule_version': 1, 'evidence_key': 'synthetic-temperature-reading'}

    async def start_writer_blocker(self):
        # Occupy only the transport. Coordinator ALL_OFF also creates the
        # pre-existing global external hold, which would suppress a rule before
        # it could queue and exercise the authority race under test.
        self.serial.hold_commands = True
        fields = self.session.command_envelope(5000)
        fields.update(command_uuid=str(uuid4()), operation='all_off')
        wire = self.session.codec.encode('COMMAND', self.session.next_seq(), fields)
        task = asyncio.create_task(self.link.send(wire))
        await asyncio.wait_for(self.serial.command_started.wait(), 1)
        return task

    async def test_another_legacy_uuid_cannot_bypass_initialized_or_returned_authority(self):
        command = self.legacy_command()
        for _ in range(2):
            with self.assertRaises(CommandAuthorityBlocked):
                await self.coordinator.submit(command, ttl_ms=5000)
            self.assertIsNone(self.store.command_record(command.command_uuid))
            if _ == 0:
                self.return_automatic(self.intervene())
        self.assertEqual(self.frames(), [])
        self.assertEqual(self.rejections(), [])

    async def test_legacy_waiting_for_writer_rechecks_new_authority_without_attempt_or_hold(self):
        command = self.legacy_command()
        blocker = await self.start_writer_blocker()
        with patch.object(self.store, 'authority_head', return_value=None):
            queued = asyncio.create_task(self.coordinator.submit(command, ttl_ms=5000))
            await eventually(lambda: self.link._pending_sends == 2)
        self.serial.release_commands.set()
        await asyncio.wait_for(blocker, 2)
        with self.assertRaises(CommandAuthorityBlocked):
            await asyncio.wait_for(queued, 2)
        self.assertEqual(len(self.frames()), 1)  # safety blocker only
        self.assertEqual(self.store.command_attempt_count(command.command_uuid), 0)
        self.assertIsNone(self.store.active_external_hold('fan', now=FIXTURE['now']))
        self.assertTrue(self.link.ready)
        self.assertEqual(self.rejections(), [])

    async def test_legacy_attempt_before_authority_initialization_recovers_by_query_only(self):
        command = self.legacy_command()
        with patch.object(self.store, 'authority_head', return_value=None):
            await self.coordinator.submit(command, ttl_ms=5000)
        original = self.store.command_record(command.command_uuid)
        await self.coordinator.recover_pending()
        await self.coordinator.recover_pending()
        self.assertEqual(len(self.frames()), 1)
        self.assertEqual(len(self.frames('QUERY')), 1)
        self.assertEqual(self.store.command_attempt_count(command.command_uuid), 1)
        self.assertEqual(self.store.command_record(command.command_uuid), original)
        self.assertEqual(self.rejections(), [])

    async def test_rules_run_offline_in_automatic_mode_but_old_generation_is_never_replayed(self):
        command, actor = self.legacy_command(), self.rule_actor()
        await self.coordinator.submit(command, ttl_ms=5000, origin='smart_rule', local_actor=actor)
        original = self.store.command_record(command.command_uuid)
        self.assertEqual(original['payload']['authority_snapshot']['change_uuid'], self.initial['change_uuid'])
        self.return_automatic(self.intervene())
        await self.coordinator.recover_pending()
        self.assertEqual(len(self.frames()), 1)
        self.assertEqual(len(self.frames('QUERY')), 1)
        self.assertEqual(self.store.command_record(command.command_uuid), original)
        fresh = self.legacy_command()
        await self.coordinator.submit(fresh, ttl_ms=5000, origin='smart_rule', local_actor=self.rule_actor())
        self.assertEqual(len(self.frames()), 2)

    async def test_local_hold_suppresses_only_its_actuator_and_safety_stays_available(self):
        self.intervene()
        with self.assertRaises(CommandAuthorityBlocked):
            await self.coordinator.submit(self.legacy_command(), ttl_ms=5000,
                                          origin='smart_rule', local_actor=self.rule_actor())
        await self.coordinator.submit(self.legacy_command('led_lamp'), ttl_ms=5000,
                                      origin='smart_rule', local_actor=self.rule_actor())
        await self.coordinator.submit(PhysicalCommand(str(uuid4()), CommandOperation.ALL_OFF), ttl_ms=5000)
        self.assertEqual([f.fields['operation'] for f in self.frames()], ['set_state', 'all_off'])

    async def test_rule_queued_under_automatic_head_cannot_act_after_local_intervention(self):
        command, actor = self.legacy_command(), self.rule_actor()
        blocker = await self.start_writer_blocker()
        queued = asyncio.create_task(self.coordinator.submit(command, ttl_ms=5000,
                                    origin='smart_rule', local_actor=actor))
        await eventually(lambda: self.link._pending_sends == 2)
        self.intervene()
        self.serial.release_commands.set()
        await asyncio.wait_for(blocker, 2)
        with self.assertRaises(CommandAuthorityBlocked):
            await asyncio.wait_for(queued, 2)
        await self.coordinator.recover_pending()
        self.assertEqual(len(self.frames()), 1)
        self.assertEqual(self.store.command_attempt_count(command.command_uuid), 0)

    async def test_blocked_rule_does_not_starve_recovery_of_another_actuator(self):
        command = self.legacy_command()
        with patch.object(self.link, 'send_guarded', return_value=False):
            await self.coordinator.submit(command, ttl_ms=5000, origin='smart_rule', local_actor=self.rule_actor())
        other = self.legacy_command('led_lamp')
        with patch.object(self.link, 'send_guarded', return_value=False):
            await self.coordinator.submit(other, ttl_ms=5000, origin='smart_rule', local_actor=self.rule_actor())
        self.intervene()
        results = await self.coordinator.recover_pending()
        self.assertEqual(len(results), 2)
        self.assertEqual([f.fields['actuator_key'] for f in self.frames()], ['led_lamp'])

    async def test_legacy_without_guarded_writer_is_rejected_before_registration(self):
        with patch.object(self.store, 'authority_head', return_value=None):
            command = self.legacy_command()
            with self.assertRaises(CommandHandoffBlocked):
                await self.coordinator_for(serial=SimpleNamespace(send=self.serial.send)).submit(command, ttl_ms=5000)
        self.assertIsNone(self.store.command_record(command.command_uuid))
        self.assertEqual(self.frames(), [])

    async def test_retry_budget_stops_at_three_and_accepted_ack_is_only_queried(self):
        await self.receive()
        await self.coordinator.submit_fenced(self.command_id)
        for _ in range(3):
            self.clock.advance_ms(800)
            await self.coordinator.recover_pending()
        self.assertEqual(self.dispatch_attempts(),3)
        self.assertEqual(len(self.frames()),3)
        self.assertEqual(len(self.frames('QUERY')),1)
        await self.serial.emit('ACK',{
            'boot_id':self.serial.boot_id,'edge_session':self.session.edge_session,
            'command_uuid':self.command_id,'stage':'accepted','uptime_ms':'2500'})
        await eventually(lambda:self.store.command_record(self.command_id)['status']=='accepted')
        self.clock.advance_ms(200)
        self.assertFalse((await self.coordinator.submit_fenced(self.command_id)).sent)
        self.assertEqual(len(self.frames()),3)


if __name__=='__main__':unittest.main()
