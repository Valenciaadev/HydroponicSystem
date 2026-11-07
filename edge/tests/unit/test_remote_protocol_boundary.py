"""Reject bad server responses without reclassifying damaged local inputs."""
import asyncio
from copy import deepcopy
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock

from hydrobox_edge.adapters.https import HttpsCentralApi
from hydrobox_edge.adapters.simulation import FakeClock
from hydrobox_edge.backoff import ExponentialBackoff
from hydrobox_edge.config import EdgeConfig
from hydrobox_edge.domain.errors import ProtocolViolation, RemoteProtocolViolation, StoreError, TransientAdapterError, validate_remote_value
from hydrobox_edge.health import ComponentState, HealthMonitor, RuntimeState
from hydrobox_edge.runtime import CatchUpWorker, SyncWorker
from hydrobox_edge.application.sync_coordinator import SyncBatchResult
from . import test_https_central_api as http


class RemoteHttpBoundaryTests(unittest.IsolatedAsyncioTestCase):
    setUp = http.HttpsCentralApiTests.setUp
    tearDown = http.HttpsCentralApiTests.tearDown
    authority_change = http.HttpsCentralApiTests.authority_change

    async def test_invalid_response_types_are_closed_but_retriable_and_never_echo_body(self):
        for response in (http.FakeResponse(b'not json'), http.FakeResponse(b'<html>SECRET</html>', content_type='text/html'),
                         http.FakeResponse(http._success('SECRET invalid receipts'))):
            opener = http.FakeOpener(response)
            api = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
            await api.connect()
            try:
                with self.assertRaises(RemoteProtocolViolation) as caught:
                    await api.ingest_events(self.batch)
                self.assertIsInstance(caught.exception, ProtocolViolation)
                self.assertIsInstance(caught.exception, TransientAdapterError)
                self.assertNotIn('SECRET', str(caught.exception))
            finally:
                await api.close()

    async def test_invalid_local_request_and_scope_are_not_remote_and_do_no_http(self):
        opener = http.FakeOpener()
        api = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
        await api.connect()
        try:
            batch = deepcopy(self.batch)
            batch['device_key'] = 'other_edge'
            with self.assertRaises(ProtocolViolation) as caught:
                await api.ingest_events(batch)
            self.assertNotIsInstance(caught.exception, TransientAdapterError)
            change = {**self.authority_change(), 'site_key': 'other-site'}
            with self.assertRaises(ProtocolViolation) as caught:
                await api.register_control_authority(change)
            self.assertNotIsInstance(caught.exception, TransientAdapterError)
            self.assertEqual(opener.requests, [])
        finally:
            await api.close()

    async def test_response_retry_reuses_canonical_post_and_idempotency_identity(self):
        receipts = [{'event_uuid': event['event_uuid'], 'status': 'accepted',
            'received_at': event['occurred_at'], 'error': None} for event in self.batch['events']]
        opener = http.FakeOpener(http.FakeResponse(b'bad response'), http.FakeResponse(http._success(receipts)))
        api = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
        await api.connect()
        try:
            with self.assertRaises(RemoteProtocolViolation):
                await api.ingest_events(self.batch)
            self.assertEqual(await api.ingest_events(self.batch), receipts)
            first, second = [request for request, timeout in opener.requests]
            self.assertEqual(first.data, second.data)
            self.assertEqual(first.get_header('Idempotency-key'), self.batch['batch_uuid'])
            self.assertEqual(second.get_header('Idempotency-key'), first.get_header('Idempotency-key'))
        finally:
            await api.close()

    def test_remote_validator_wrapper_never_hides_store_bugs_or_unexpected_types(self):
        for error_type in (StoreError, RuntimeError, ValueError, KeyError):
            def fail():
                raise error_type('synthetic local critical boundary')
            with self.subTest(error=error_type), self.assertRaises(error_type) as caught:
                validate_remote_value(fail)
            self.assertNotIsInstance(caught.exception, RemoteProtocolViolation)


class RemoteResponseWorkerTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.health = HealthMonitor(self.clock.now_utc)
        for component in ('store', 'serial', 'central_api'):
            self.health.update(component, ComponentState.ONLINE, 'ONLINE')
        self.stop = asyncio.Event()

    async def test_sync_diagnostic_survives_idle_retry_wait_and_clears_only_after_valid_receipts(self):
        calls = 0
        async def flush():
            nonlocal calls
            calls += 1
            if calls == 1:
                raise RemoteProtocolViolation('SECRET server body detail')
            self.assertEqual(self.health.snapshot().state, RuntimeState.DEGRADED_REMOTE)
            self.assertTrue(self.health.snapshot().ready)
            if calls == 2:
                return SyncBatchResult(0, 0, 0, 0, 0)
            self.stop.set()
            return SyncBatchResult(1, 1, 0, 0, 1)
        coordinator = SimpleNamespace(flush_once=flush, last_retry_attempts=1)
        with self.assertLogs('hydrobox_edge.remote', level='INFO') as logs:
            await SyncWorker(coordinator=coordinator, clock=self.clock, health=self.health).run(self.stop)
        self.assertEqual(calls, 3)
        self.assertEqual(self.health.snapshot().components['sync'].state, ComponentState.ONLINE)
        self.assertEqual(len(logs.output), 2)
        self.assertNotIn('SECRET', str(logs.output))

    async def test_feed_recovers_automatically_after_rejected_remote_response_with_backoff(self):
        calls = 0
        async def pull(*, now):
            nonlocal calls
            calls += 1
            if calls == 1:
                raise RemoteProtocolViolation('SECRET response detail')
            self.assertEqual(self.health.snapshot().state, RuntimeState.DEGRADED_REMOTE)
            self.stop.set()
        worker = CatchUpWorker(coordinator=SimpleNamespace(pull_once=pull), clock=self.clock,
            health=self.health, health_component='policy_feed',
            backoff=ExponentialBackoff(1000, 4000, 0, lambda: 0.5))
        with self.assertLogs('hydrobox_edge.remote', level='INFO') as logs:
            await worker.run(self.stop)
        self.assertEqual(calls, 2)
        self.assertEqual(self.clock.sleep_calls[0], 1.0)
        self.assertEqual(self.health.snapshot().components['policy_feed'].state, ComponentState.ONLINE)
        self.assertNotIn('SECRET', str(logs.output))
