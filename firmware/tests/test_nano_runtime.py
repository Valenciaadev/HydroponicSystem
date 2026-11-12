"""Independent Python v1 oracle against the fixed-storage C++ Nano runtime."""
from pathlib import Path
import os
import random
import subprocess
import sys
import unittest
from uuid import UUID

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT/'edge/src'))
from protocol.reference.hydrobox_protocol_v1 import serialize_frame, decode_and_validate

SESSION = '11111111-1111-4111-8111-111111111111'
BOOT = '0123456789abcdef'

@unittest.skipUnless(os.environ.get('HYDROBOX_NANO_PEER'), 'compiled host peer required')
class NanoRuntimeTests(unittest.TestCase):
    def setUp(self):
        self.peer = subprocess.Popen([os.environ['HYDROBOX_NANO_PEER']], stdin=subprocess.PIPE,
                                     stdout=subprocess.PIPE, stderr=subprocess.PIPE)
        self.seq = 0
        self.writes = 0

    def tearDown(self):
        self.peer.stdin.close()
        self.peer.wait(timeout=5)
        self.assertEqual(self.peer.returncode, 0, self.peer.stderr.read().decode())
        self.peer.stdout.close()
        self.peer.stderr.close()

    def exchange(self, wire):
        self.peer.stdin.write(wire)
        self.peer.stdin.flush()
        frames = []
        for line in self.peer.stdout:
            if line.startswith(b'#DONE '):
                self.writes = int(line.split()[1])
                return frames
            frames.append(decode_and_validate(line))
        self.fail('peer closed before response boundary')

    def clock(self, value):
        return self.exchange(f'@{value}\n'.encode())

    def send(self, kind, **fields):
        self.seq += 1
        return self.exchange(serialize_frame(kind, self.seq, fields))

    def activate(self):
        frames = self.send('HELLO', edge_session=SESSION, heartbeat_ms='1000', max_frame='512', versions='1')
        self.assertEqual([f.message_type for f in frames], ['READY']+['CAPABILITY']*12+['CAPS_END'])
        self.assertEqual(frames[0].fields['dedupe_capacity'], '4')
        self.assertEqual(frames[0].fields['dedupe_window_ms'], '60000')
        frames = self.send('SESSION', action='activate', boot_id=BOOT, edge_session=SESSION)
        self.assertEqual([f.message_type for f in frames], ['HEARTBEAT']+['STATE']*6)

    def command(self, index=1, operation='set_state', key='fan', expires=10000, **extra):
        fields = dict(boot_id=BOOT, edge_session=SESSION,
                      command_uuid=str(UUID(int=index, version=4)),
                      expires_uptime_ms=str(expires), operation=operation)
        if operation != 'all_off': fields['actuator_key'] = key
        fields.update(extra)
        return self.send('COMMAND', **fields)

    def test_handshake_and_capabilities_are_accepted_by_edge_session(self):
        from hydrobox_edge.application.physical_session import PhysicalSession, SessionPhase
        from hydrobox_edge.adapters.serial.protocol_v1 import ProtocolV1Codec
        from hydrobox_edge.adapters.simulation.clock import FakeClock
        codec = ProtocolV1Codec()
        session = PhysicalSession(SESSION, FakeClock(), codec, lambda: SESSION)
        wire = session.start()
        activation = None
        for frame in self.exchange(wire):
            activation = session.receive_handshake(codec.decode(serialize_frame(frame.message_type, frame.seq, frame.fields))) or activation
        self.assertIsNotNone(activation)
        self.assertEqual(session.phase, SessionPhase.AWAIT_ACTIVATION)
        frames = self.exchange(activation)
        self.assertEqual(frames[0].fields['safety'], 'armed')

    def test_no_command_before_session_and_no_ready_after_failed_safe_boot(self):
        count = self.exchange(b'@0\n')
        rejected = self.command(state='1')
        self.assertEqual(rejected[0].fields['code'],'NOT_READY')
        self.assertNotIn('edge_session',rejected[0].fields)
        self.assertEqual(self.writes,6)
        self.peer.stdin.close(); self.peer.wait(timeout=5)
        self.peer.stdout.close(); self.peer.stderr.close()
        self.peer=subprocess.Popen([os.environ['HYDROBOX_NANO_PEER'],'unconfigured'],
            stdin=subprocess.PIPE,stdout=subprocess.PIPE,stderr=subprocess.PIPE)
        frames=self.send('HELLO',edge_session=SESSION,heartbeat_ms='1000',max_frame='512',versions='1')
        self.assertEqual([f.message_type for f in frames],['ERROR'])
        self.assertEqual(frames[0].fields['code'],'HARDWARE_FAULT')
        self.assertEqual(frames[0].fields['scope'],'link')

    def test_failed_output_never_reports_completed_or_successful_state(self):
        self.activate()
        self.exchange(b'!fault\n')
        frames=self.command(state='1')
        self.assertEqual([f.message_type for f in frames],['ACK','ERROR'])
        self.assertEqual(frames[0].fields['stage'],'accepted')
        self.assertEqual(frames[1].fields['code'],'HARDWARE_FAULT')
        self.assertEqual(self.command(index=2,state='1')[0].fields['code'],'NOT_READY')

    def test_cache_backpressure_preserves_original_command_and_extension_signature(self):
        self.activate()
        for index in range(1,5): self.command(index=index,state='0',x_test='original')
        count=self.writes
        self.assertEqual(self.command(index=5,state='0')[0].fields['code'],'BUSY')
        self.assertEqual(self.writes,count)
        self.assertEqual(self.command(index=1,state='0',x_test='changed')[0].fields['code'],'IDEMPOTENCY_CONFLICT')
        self.assertEqual(self.writes,count)
        self.command(index=1,state='0',x_test='original')
        self.assertEqual(self.writes,count)

    def test_reconnect_does_not_rewrite_cached_original_session_or_repeat_output(self):
        self.activate()
        self.command(state='1')
        new='22222222-2222-4222-8222-222222222222'
        self.send('HELLO',edge_session=new,heartbeat_ms='1000',max_frame='512',versions='1')
        self.send('SESSION',action='activate',boot_id=BOOT,edge_session=new)
        count=self.writes
        frames=self.send('QUERY',boot_id=BOOT,edge_session=new,target='command',command_uuid=str(UUID(int=1,version=4)))
        self.assertTrue(all(f.fields['edge_session']==SESSION for f in frames))
        self.assertEqual(self.writes,count)

    def test_set_state_duplicate_and_query_never_repeat_gpio(self):
        self.activate()
        first = self.command(state='1')
        self.assertEqual([f.message_type for f in first], ['ACK','STATE','ACK'])
        self.assertEqual(first[-1].fields['basis'], 'output_applied')
        count = self.writes
        replay = self.command(state='1')
        self.assertEqual(self.writes, count)
        self.assertEqual([(f.message_type,f.fields) for f in replay], [(f.message_type,f.fields) for f in first])
        query = self.send('QUERY', boot_id=BOOT, edge_session=SESSION,
                          target='command', command_uuid=str(UUID(int=1, version=4)))
        self.assertEqual(self.writes, count)
        self.assertEqual(query[-1].fields['stage'], 'completed')
        conflict = self.command(state='0')
        self.assertEqual(conflict[0].fields['code'], 'IDEMPOTENCY_CONFLICT')
        self.assertEqual(self.writes, count)

    def test_timed_completion_only_after_off_and_watchdog_is_independent(self):
        self.activate()
        frames = self.command(operation='run_for', key='flora_micro_pump', duration_ms='100')
        self.assertEqual([f.message_type for f in frames], ['ACK','STATE'])
        count = self.writes
        self.assertFalse(self.clock(99))
        self.assertEqual(self.writes, count)
        done = self.clock(100)
        self.assertEqual([f.message_type for f in done], ['STATE','ACK'])
        self.assertEqual(done[0].fields['state'], '0')
        self.assertGreater(self.writes, count)
        timed = self.command(index=2, operation='run_for', duration_ms='5000')
        self.assertEqual(timed[0].fields['stage'], 'accepted')
        stopped = self.clock(5000)
        self.assertTrue(any(f.message_type=='ERROR' and f.fields['code']=='WATCHDOG_TIMEOUT' for f in stopped))
        rejected = self.command(index=3, state='1')
        self.assertEqual(rejected[0].fields['code'], 'NOT_READY')

    def test_rejection_has_command_identity_and_never_acknowledges_actuation(self):
        self.activate()
        count = self.writes
        for args, code in ((dict(expires=0,state='1'),'COMMAND_EXPIRED'),
                           (dict(operation='run_for',duration_ms='5001'),'SAFETY_LIMIT'),
                           (dict(key='not_a_pump',state='1'),'UNKNOWN_ACTUATOR'),
                           (dict(key='flora_micro_pump',state='1'),'UNSUPPORTED_OPERATION')):
            with self.subTest(code=code):
                frames = self.command(**args)
                self.assertEqual(len(frames), 1)
                self.assertEqual(frames[0].fields['code'], code)
                self.assertEqual(frames[0].fields['scope'], 'command')
                self.assertIn('command_uuid', frames[0].fields)
                self.assertEqual(self.writes, count)

    def test_three_active_runs_leave_space_for_all_off_without_replay(self):
        self.activate()
        for i, key in enumerate(('flora_grow_pump','flora_micro_pump','water_pump'),1):
            self.assertEqual(self.command(index=i,operation='run_for',key=key,duration_ms='3000')[0].fields['stage'],'accepted')
        stopped = self.command(index=4, operation='all_off')
        self.assertEqual(sum(f.message_type=='ERROR' and f.fields['code']=='PREEMPTED' for f in stopped), 3)
        self.assertEqual(stopped[-1].fields['stage'],'completed')
        self.assertEqual(stopped[-1].fields['basis'],'safe_state_applied')
        count = self.writes
        again = self.command(index=4, operation='all_off')
        self.assertEqual(self.writes,count)
        self.assertEqual(again[-1].fields['stage'],'completed')

    def test_replaying_all_off_does_not_consume_another_runs_pending_completion(self):
        self.activate()
        self.command(index=1,operation='all_off')
        self.command(index=2,operation='run_for',duration_ms='100')
        self.exchange(b'+100\n')
        frames=self.command(index=1,operation='all_off')
        self.assertFalse(any(f.message_type=='ERROR' for f in frames))
        target=str(UUID(int=2,version=4))
        self.assertTrue(any(f.message_type=='STATE' and f.fields.get('command_uuid')==target and f.fields['state']=='0' for f in frames))
        self.assertTrue(any(f.message_type=='ACK' and f.fields.get('command_uuid')==target and f.fields['stage']=='completed' for f in frames))

    def test_latched_output_max_on_is_enforced_while_heartbeats_continue(self):
        self.activate()
        self.command(state='1')
        for stamp in (1000,2000,3000,4000):
            self.clock(stamp)
            self.send('HEARTBEAT',boot_id=BOOT,edge_session=SESSION,role='edge',safety='armed',uptime_ms=str(stamp))
        frames = self.clock(5000)
        self.assertTrue(any(f.message_type=='STATE' and f.fields['actuator_key']=='fan' and f.fields['state']=='0' for f in frames))
        self.assertTrue(any(f.message_type=='ERROR' and f.fields['code']=='SAFETY_LIMIT' for f in frames))

    def test_telemetry_zero_negative_and_missing_have_original_units(self):
        self.activate()
        for stamp in range(1000,15000,1000):
            self.clock(stamp)
            self.send('HEARTBEAT',boot_id=BOOT,edge_session=SESSION,role='edge',safety='armed',uptime_ms=str(stamp))
        frames = self.clock(15000)
        values = {f.fields['sensor_key']:f.fields for f in frames if f.message_type=='TELEMETRY'}
        self.assertEqual(len(values),6)
        self.assertEqual(float(values['air_humidity']['value']),0)
        self.assertEqual(float(values['orp']['value']),-225.5)
        self.assertEqual(values['ph']['status'],'missing')
        self.assertNotIn('value',values['ph'])

    def test_invalid_crc_overflow_and_noise_never_apply_outputs(self):
        self.activate()
        count = self.writes
        rng = random.Random(11)
        for _ in range(200):
            wire = bytes(rng.randrange(32,127) for _ in range(rng.randrange(1,600)))+b'\n'
            frames = self.exchange(wire)
            self.assertFalse(any(f.message_type=='ACK' for f in frames))
            self.assertEqual(self.writes,count)
        damaged = serialize_frame('COMMAND',500,dict(boot_id=BOOT,edge_session=SESSION,
            command_uuid=str(UUID(int=9,version=4)),expires_uptime_ms='10000',operation='set_state',actuator_key='fan',state='1'))
        self.exchange(damaged.replace(b'state=1',b'state=0'))
        self.assertEqual(self.writes,count)
        self.assertEqual(self.command(index=10,state='1')[-1].fields['stage'],'completed')

    def test_millis_wrap_does_not_complete_a_timed_run_early(self):
        self.clock(0xffffff00)
        self.activate()
        self.command(operation='run_for',duration_ms='300',expires=200)
        self.assertFalse(self.clock(0xffffffff))
        complete = self.clock(44)
        self.assertEqual(complete[-1].fields['stage'],'completed')

if __name__=='__main__': unittest.main()
