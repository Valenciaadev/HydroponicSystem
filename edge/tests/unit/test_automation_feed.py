"""Read-only calendar feed contract; synthetic HTTPS, no store or scheduler."""
import json
from pathlib import Path
import unittest
from urllib.error import HTTPError

from hydrobox_edge.adapters.https import HttpsCentralApi
from hydrobox_edge.adapters.simulation import FakeCentralApi
from hydrobox_edge.config import EdgeConfig
from hydrobox_edge.domain.automations import validate_definition
from hydrobox_edge.domain.errors import AuthenticationError, ProtocolViolation, RateLimitedError, TransientAdapterError
from tests.unit.test_https_central_api import FakeOpener, FakeResponse, REQUEST_ID
from tests.unit import test_https_central_api as https_tests

FIXTURE = Path(__file__).resolve().parents[3]/'protocol/automation/v1/golden_definitions.json'


def definitions():
    return json.loads(FIXTURE.read_text(encoding='utf-8'))['definitions']


def page(items=None, *, cursor=None):
    return {'data': definitions() if items is None else items,
            'meta': {'api_version':'1', 'request_id':REQUEST_ID, 'has_more':cursor is not None,
                     'next_cursor':cursor, 'revision':'a'*64}}


class AutomationDefinitionTests(unittest.TestCase):
    def test_golden_definitions_preserve_all_actions_and_detach_nested_data(self):
        for value in definitions():
            result = validate_definition(value)
            self.assertEqual(result, value)
            result['schedule']['misfire_grace_seconds'] = 1
            self.assertNotEqual(result, value)

    def test_invalid_scalar_fields_actions_dates_and_extra_ids_are_rejected(self):
        for changes in ({'version':True}, {'version':0}, {'rule_uuid':False}, {'is_enabled':False},
                        {'automation_rule_id':1}, {'updated_at':'2026-02-31T12:00:00.000000Z'},
                        {'updated_at':'2026-11-03T12:00:00+00:00'}, {'name':'x'*101}, {'name':'\ud800'}):
            value = {**definitions()[0], **changes}
            with self.subTest(changes=list(changes)), self.assertRaises(ProtocolViolation):
                validate_definition(value)
        for action in ({'actuator_key':'fan', 'action_key':'set_state', 'target_state':True},
                       {'actuator_key':'unknown', 'action_key':'set_state', 'target_state':1},
                       {'actuator_key':'fan', 'action_key':[], 'target_state':1},
                       {'actuator_key':'fan', 'action_key':'run_for', 'duration_seconds':0},
                       {'actuator_key':'fan', 'action_key':'set_state', 'target_state':1, 'duration_seconds':1}):
            with self.subTest(action=action), self.assertRaises(ProtocolViolation):
                validate_definition({**definitions()[0], 'action':action})

    def test_weekdays_timezone_grace_and_exact_dose_shape_are_checked_without_execution(self):
        for changes in ({'iso_weekdays':[True]}, {'iso_weekdays':[3,1]}, {'iso_weekdays':[1,1]},
                        {'iso_weekdays':[]}, {'iso_weekdays':[8]}, {'timezone_name':'Missing/Zone'},
                        {'time_of_day':'24:00:00'}, {'misfire_grace_seconds':0}, {'misfire_grace_seconds':True},
                        {'once_at':'2026-11-04T12:00:00.000000Z'}):
            value = definitions()[2];value['schedule'].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ProtocolViolation):
                validate_definition(value)
        for changes in ({'amount_ml':True}, {'amount_ml':float('nan')}, {'amount_ml':0},
                        {'amount_ml':5.1234}, {'nutrient_key':'flora_bloom'}):
            value = definitions()[2];value['action'].update(changes)
            with self.subTest(changes=changes), self.assertRaises(ProtocolViolation):
                validate_definition(value)


class AutomationFeedClientTests(unittest.IsolatedAsyncioTestCase):
    setUp = https_tests.HttpsCentralApiTests.setUp
    tearDown = https_tests.HttpsCentralApiTests.tearDown

    async def adapter(self, *responses):
        opener = FakeOpener(*responses)
        adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
        self.addAsyncCleanup(adapter.close)
        await adapter.connect()
        return adapter, opener

    async def test_get_preserves_golden_data_scope_cursor_and_does_not_write(self):
        adapter, opener = await self.adapter(FakeResponse(page(cursor='opaque+/next=='), headers={'ETag':'"'+'a'*64+'"'}),
                                            FakeResponse(page([]), headers={'ETag':'"'+'a'*64+'"'}))
        first = await adapter.fetch_automations(None, None)
        second = await adapter.fetch_automations(first.next_cursor, None)
        self.assertEqual(first.items, definitions())
        self.assertEqual(second.items, [])
        self.assertEqual([request.get_method() for request,_ in opener.requests], ['GET','GET'])
        self.assertTrue(all('/sites/university-lab/sync/automations?' in request.full_url for request,_ in opener.requests))
        self.assertIn('cursor=opaque%2B%2Fnext%3D%3D', opener.requests[1][0].full_url)

    async def test_not_modified_requires_first_page_known_revision_and_matching_etag(self):
        etag='"'+'a'*64+'"'
        adapter, opener = await self.adapter(FakeResponse(b'', status=304, headers={'ETag':etag}))
        result=await adapter.fetch_automations(None, 'a'*64)
        self.assertTrue(result.not_modified)
        self.assertEqual(opener.requests[0][0].get_header('If-none-match'), etag)
        for cursor,revision,headers in ((None,None,{'ETag':etag}), ('next','a'*64,{'ETag':etag}), (None,'a'*64,{})):
            adapter,_=await self.adapter(FakeResponse(b'', status=304, headers=headers))
            with self.subTest(cursor=cursor,revision=revision), self.assertRaises(ProtocolViolation):
                await adapter.fetch_automations(cursor,revision)

    async def test_bad_metadata_etag_duplicate_order_disabled_and_size_reject_entire_page(self):
        values=[]
        broken=page();broken['meta']['has_more']=True;values.append(broken)
        broken=page();broken['meta']['extra']=1;values.append(broken)
        broken=page();broken['data'][0]['is_enabled']=False;values.append(broken)
        values.extend([page([definitions()[0]]*2),page(list(reversed(definitions()))),page([definitions()[0]]*101)])
        for document in values:
            adapter,_=await self.adapter(FakeResponse(document, headers={'ETag':'"'+'a'*64+'"'}))
            with self.subTest(document=document), self.assertRaises(ProtocolViolation):
                await adapter.fetch_automations(None,None)
        adapter,_=await self.adapter(FakeResponse(page(), headers={'ETag':'"'+'b'*64+'"'}))
        with self.assertRaises(ProtocolViolation):
            await adapter.fetch_automations(None,None)

    async def test_remote_failures_remain_explicit_without_internal_retry(self):
        for code,error in ((401,AuthenticationError),(403,AuthenticationError),(409,TransientAdapterError),
                           (429,RateLimitedError),(503,TransientAdapterError)):
            adapter,opener=await self.adapter(HTTPError('https://example.invalid', code, 'synthetic', {}, None))
            with self.subTest(code=code), self.assertRaises(error):
                await adapter.fetch_automations(None,None)
            self.assertEqual(len(opener.requests),1)

    async def test_invalid_request_never_reaches_transport(self):
        adapter,opener=await self.adapter()
        for cursor,revision in (('',None),('x'*513,None),(True,None),(None,'bad')):
            with self.subTest(cursor=cursor), self.assertRaises(ValueError):
                await adapter.fetch_automations(cursor,revision)
        self.assertEqual(opener.requests,[])

    async def test_fake_api_implements_same_read_port_without_creating_commands(self):
        api=FakeCentralApi();await api.connect()
        self.addAsyncCleanup(api.close)
        api.set_automations(definitions(),revision='a'*64)
        result=await api.fetch_automations(None,None)
        self.assertEqual(result.items,definitions())
        self.assertTrue((await api.fetch_automations(None,result.revision)).not_modified)
        self.assertEqual(api.registration_calls,[])
