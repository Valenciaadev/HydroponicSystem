"""Installed policy reads over the real private store/Unix recovery channel."""
import asyncio
import importlib.util
import json
import os
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.adapters.simulation import FakeClock
from hydrobox_edge.adapters.unix_local_read import UnixLocalReadServer
from hydrobox_edge.application.local_recovery import LocalRecoveryAccess
from hydrobox_edge.domain.errors import StoreError
from hydrobox_edge.domain.local_policies import PAGE_SIZE, POLICY_SCOPE, PolicyRevisionChanged
from hydrobox_edge.domain.local_read_protocol import InvalidLocalRequest, decode_request, encode_response
from tests.integration.test_automation_feed import rule, STAMP
from tests.integration.test_smart_rule_feed import _rule
from tests.integration.test_local_recovery_access import SyntheticHasher
from tests.integration.test_unix_local_read import EmptySource
from tests.unit.test_local_recovery import PASSWORD, credential


class LocalPolicyStoreTests(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        self.store = SQLiteEventStore(Path(self.folder.name)/'private'/'edge.sqlite3', private=True)
        self.store.open()
        self.addCleanup(self.store.close)

    def install(self, count=19, revision='a'*64, previous=None):
        self.store.replace_automations([rule(n) for n in range(1, count+1)], revision=revision,
                                       expected_revision=previous, updated_at=STAMP)

    def test_keyset_pages_are_bounded_ordered_complete_and_do_not_write(self):
        self.install()
        connection = self.store._require_connection()
        changes = connection.total_changes
        with patch.object(self.store, '_execute', wraps=self.store._execute) as sql:
            first = self.store.local_policy_page('automations')
            self.assertEqual(len(first['items']), PAGE_SIZE)
            self.assertTrue(any('LIMIT ?' in c.args[0] and c.args[1][-1] == PAGE_SIZE+1
                                for c in sql.call_args_list))
        all_items, page = [], first
        while True:
            self.assertLess(len(encode_response({'v': 4, 'id': 'x', 'ok': True, 'data': page})), 32768)
            all_items += page['items']
            if page['next_after'] is None:
                break
            page = self.store.local_policy_page('automations', after=page['next_after'], revision=page['revision'])
        self.assertEqual([i['definition']['rule_uuid'] for i in all_items], [rule(n)['rule_uuid'] for n in range(1,20)])
        self.assertEqual(connection.total_changes, changes)
        self.assertEqual(list(self.store.pending_commands(1)), [])
        self.assertEqual(list(self.store.pending_outbox(1)), [])

    def test_revision_change_rejects_continuation_instead_of_mixing_pages(self):
        self.install()
        page = self.store.local_policy_page('automations')
        self.install(1, 'b'*64, 'a'*64)
        with self.assertRaises(PolicyRevisionChanged):
            self.store.local_policy_page('automations', after=page['next_after'], revision=page['revision'])
        current = self.store.local_policy_page('automations')
        self.assertEqual((current['revision'], len(current['items'])), ('b'*64, 1))

    def test_absent_and_installed_empty_are_distinct_and_removed_calendars_are_hidden(self):
        absent = self.store.local_policy_page('automations')
        self.assertIsNone(absent['revision'])
        self.install(2)
        self.install(0, 'b'*64, 'a'*64)
        empty = self.store.local_policy_page('automations')
        self.assertEqual(empty, dict(collection='automations', revision='b'*64, items=[], next_after=None))

    def test_smart_definitions_keep_enabled_flag_and_have_independent_revision(self):
        disabled = {**_rule(2), 'is_enabled': False}
        self.store.replace_smart_rules([disabled, _rule(1)], revision='c'*64, updated_at=STAMP)
        page = self.store.local_policy_page('smart_rules')
        self.assertEqual(page['revision'], 'c'*64)
        self.assertEqual([i['definition']['is_enabled'] for i in page['items']], [True, False])
        self.assertEqual([i['received_at'] for i in page['items']], [STAMP, STAMP])
        self.assertIsNone(self.store.local_policy_page('automations')['revision'])

    def test_corrupt_oversized_or_unversioned_rows_fail_without_partial_document(self):
        self.install(2)
        identifier = rule(2)['rule_uuid']
        original = self.store._execute('SELECT payload_hash, payload_json FROM automation_definitions_local '
                                       'WHERE rule_uuid = ?', (identifier,)).fetchone()
        for mutation in (
            "UPDATE automation_definitions_local SET payload_hash = 'ffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffffff' WHERE rule_uuid = ?",
            "UPDATE automation_definitions_local SET payload_json = printf('%04000d', 1) WHERE rule_uuid = ?",
        ):
            with self.subTest(mutation=mutation):
                try:
                    self.store._execute(mutation, (identifier,))
                    with self.assertRaises(StoreError):
                        self.store.local_policy_page('automations')
                finally:
                    self.store._execute('UPDATE automation_definitions_local SET payload_hash = ?, '
                                        'payload_json = ? WHERE rule_uuid = ?', (*original, identifier))
        self.store._execute("DELETE FROM metadata WHERE key = 'sync.automations.revision.v1'")
        with self.assertRaises(StoreError):
            self.store.local_policy_page('automations')

    def test_request_validation_versions_and_no_extra_write_fields(self):
        request = dict(v=4, id='x', op='policy_page', token='a'*64,
                       collection='automations', after=None, revision=None)
        wire = lambda value: (json.dumps(value)+'\n').encode()
        self.assertEqual(decode_request(wire(request), allow_policies=True), request)
        for change in ({'v': 1}, {'v': 2}, {'v': 3}, {'collection': 'journal'},
                       {'after': rule()['rule_uuid']}, {'revision': 'BAD'}, {'enabled': True}):
            with self.subTest(change=change), self.assertRaises(InvalidLocalRequest):
                decode_request(wire({**request, **change}), allow_policies=True, allow_camera=True, allow_control=True)
        with self.assertRaises(InvalidLocalRequest):
            decode_request(wire(request))


@unittest.skipUnless(sys.platform == 'linux', 'Linux peer credentials required')
class LocalPolicyUnixTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.folder = tempfile.TemporaryDirectory(prefix='hb-policies-')
        self.addCleanup(self.folder.cleanup)
        root = Path(self.folder.name)
        (root/'ipc').mkdir(mode=0o750)
        self.path = root/'ipc'/'read.sock'
        self.store = SQLiteEventStore(root/'private'/'edge.sqlite3', private=True)
        self.store.open()
        self.addCleanup(self.store.close)
        self.clock = FakeClock()
        self.access = LocalRecoveryAccess(store=self.store, clock=self.clock, hasher=SyntheticHasher())
        self.access.install_credential_for_owner(credential())
        self.addAsyncCleanup(self.access.aclose)
        self.server = UnixLocalReadServer(path=self.path, allowed_uids=frozenset({os.geteuid()}),
            access=self.access, source=EmptySource(self.clock), policies=self.store)
        await self.server.start()
        self.addAsyncCleanup(self.server.close)

    async def connect(self):
        reader, writer = await asyncio.open_unix_connection(self.path)
        self.addCleanup(writer.close)
        return reader, writer

    async def request(self, peer, op, *, v=4, **fields):
        reader, writer = peer
        writer.write((json.dumps(dict(v=v, id='x', op=op, **fields))+'\n').encode())
        await writer.drain()
        return json.loads(await asyncio.wait_for(reader.readline(), 2))

    async def test_real_authenticated_paging_and_changed_response_preserve_same_channel(self):
        self.store.replace_automations([rule(n) for n in range(1,10)], revision='a'*64,
                                       expected_revision=None, updated_at=STAMP)
        peer = await self.connect()
        login = await self.request(peer, 'login', password=PASSWORD)
        self.assertEqual(login['data']['scopes'], ['sensors.read', 'actuators.state.read', POLICY_SCOPE])
        token = login['data']['token']
        first = await self.request(peer, 'policy_page', token=token, collection='automations', after=None, revision=None)
        self.assertTrue(first['ok'])
        self.store.replace_automations([], revision='b'*64, expected_revision='a'*64, updated_at=STAMP)
        result = await self.request(peer, 'policy_page', token=token, collection='automations',
                                    after=first['data']['next_after'], revision=first['data']['revision'])
        self.assertEqual(result['error'], {'code': 'changed'})
        self.assertTrue((await self.request(peer, 'snapshot', token=token))['ok'])
        self.assertTrue((await self.request(peer, 'logout', token=token))['ok'])
        self.assertEqual(await peer[0].read(1), b'')
        self.assertEqual(list(self.store.pending_commands(1)), [])

    async def test_wrong_token_or_other_channel_never_calls_store(self):
        peer, other = await self.connect(), await self.connect()
        token = (await self.request(peer, 'login', password=PASSWORD))['data']['token']
        with patch.object(self.store, 'local_policy_page', wraps=self.store.local_policy_page) as read:
            denied = await self.request(other, 'policy_page', token=token, collection='automations', after=None, revision=None)
            self.assertEqual(denied['error'], {'code': 'denied'})
            read.assert_not_called()
        self.assertTrue((await self.request(peer, 'snapshot', token=token))['ok'])

    async def test_v1_login_and_snapshot_contract_remain_unchanged(self):
        peer = await self.connect()
        login = await self.request(peer, 'login', v=1, password=PASSWORD)
        self.assertEqual(login['data']['scopes'], ['sensors.read', 'actuators.state.read'])
        result = await self.request(peer, 'snapshot', v=1, token=login['data']['token'])
        self.assertEqual(set(result['data']), {'generated_at', 'sensors', 'actuators'})

    @unittest.skipUnless(all(importlib.util.find_spec(name) is not None
                             for name in ('mysql', 'dotenv', 'bcrypt')),
                         'Desktop vendor dependencies required for cross-component client')
    async def test_desktop_v4_client_reads_real_store_over_same_recovery_socket(self):
        with patch.object(sys, 'path', [str(Path(__file__).resolve().parents[3]), *sys.path]):
            from services.local_policy_client import LocalPolicyClient, LocalCalendarDefinition
        self.store.replace_automations([rule(n) for n in range(1,10)], revision='a'*64,
                                       expected_revision=None, updated_at=STAMP)
        client = LocalPolicyClient(str(self.path), os.geteuid())
        self.addCleanup(client.close)
        principal = await asyncio.to_thread(client.login, PASSWORD)
        self.assertIn(POLICY_SCOPE, principal.scopes)
        first = await asyncio.to_thread(client.policy_page, 'automations')
        second = await asyncio.to_thread(client.policy_page, 'automations',
                                         after=first.next_after, revision=first.revision)
        self.assertEqual((len(first.items), len(second.items)), (8, 1))
        self.assertIsInstance(first.items[0].definition, LocalCalendarDefinition)
        snapshot = await asyncio.to_thread(client.snapshot)
        self.assertEqual(len(snapshot.sensors), 6)
        await asyncio.to_thread(client.logout)
        self.assertEqual(list(self.store.pending_commands(1)), [])

    async def test_source_failures_do_not_echo_details_or_stop_other_viewers(self):
        peer, other = await self.connect(), await self.connect()
        token = (await self.request(peer, 'login', password=PASSWORD))['data']['token']
        second = (await self.request(other, 'login', v=1, password=PASSWORD))['data']['token']
        with patch.object(self.store, 'local_policy_page', side_effect=RuntimeError('private-detail')):
            result = await self.request(peer, 'policy_page', token=token, collection='smart_rules', after=None, revision=None)
        self.assertEqual(result['error'], {'code': 'unavailable'})
        self.assertNotIn('private-detail', json.dumps(result))
        self.assertTrue((await self.request(other, 'snapshot', v=1, token=second))['ok'])
