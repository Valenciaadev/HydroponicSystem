"""Channel codecs, original permission budgets and HTTPS without live services."""
import asyncio
import json
import ssl
import unittest

from hydrobox_edge.camera.api_local_authority import APILocalAuthority
from hydrobox_edge.camera.https_local_verifier import HttpsLocalCameraVerifier, local_api_origin
from hydrobox_edge.camera.local_auth_client import LocalCameraAuthError
from hydrobox_edge.camera.local_media_protocol import (InvalidLocalFrame, API_HANDSHAKE_MS,
    encode_watch, decode_initial, encode_api_hello, encode_api_challenge, decode_api_challenge,
    encode_api_watch, decode_api_watch)

SITE, DEVICE = 'university-lab', 'edge_main'
BOOT = '11111111-1111-4111-8111-111111111111'
NONCE, GRANT = 'a'*64, 'api-lcam-grant-1.'+'b'*64


class ProtocolTests(unittest.TestCase):
    def test_watch1_unchanged_and_v2_explicit(self):
        token = 'lcam-ticket-1.'+'c'*64
        self.assertEqual(decode_initial(encode_watch(token)), ('recovery', token))
        self.assertEqual(decode_initial(encode_api_hello()), ('api', None))
        with self.assertRaises(InvalidLocalFrame):
            decode_initial(encode_api_watch(NONCE, GRANT))

    def test_challenge_is_tied_to_original_boot_scope_and_deadline(self):
        context = dict(boot_id=BOOT, site_key=SITE, device_key=DEVICE, now_ms=1000)
        wire = encode_api_challenge(NONCE, **context)
        self.assertEqual(decode_api_challenge(wire, **context)['challenge'], NONCE)
        for change in ({'boot_id': '22222222-2222-4222-8222-222222222222'},
                       {'site_key': 'other-site'}, {'device_key': 'other-device'},
                       {'now_ms': 1000+API_HANDSHAKE_MS}):
            with self.subTest(change=change), self.assertRaises(InvalidLocalFrame):
                decode_api_challenge(wire, **(context | change))

    def test_proof_shape_and_nonce_closed_before_verifier(self):
        wire = encode_api_watch(NONCE, GRANT)
        self.assertEqual(decode_api_watch(wire, challenge=NONCE), GRANT)
        for bad in (wire.replace(b'"v":2', b'"v":true'),
                    wire.replace(b'"v":2', b'"v":2,"v":2'),
                    wire.replace(b'"op":"watch"', b'"op":"watch","uid":0'),
                    wire.replace(NONCE.encode(), b'c'*64), b'x'*4097):
            with self.subTest(), self.assertRaises(InvalidLocalFrame):
                decode_api_watch(bad, challenge=NONCE)

    def test_api_origin_never_accepts_cleartext_credentials_query_or_ambiguous_paths(self):
        self.assertEqual(local_api_origin('https://api.example.invalid/base/api/v1', SITE, DEVICE),
                         ('api.example.invalid', 443, '/base/api/v1'))
        for url in ('http://api.example.invalid/api/v1', 'https://u:p@api.example.invalid/api/v1',
                    'https://api.example.invalid/api/v1?q=secret', 'https://api.example.invalid:0/api/v1',
                    'https://api.example.invalid/../api/v1', 'https://api.example.invalid/api/v1\n'):
            with self.subTest(url=url), self.assertRaises(ValueError):
                local_api_origin(url, SITE, DEVICE)


class Verifier:
    def __init__(self):
        self.block = None
        self.budget = 1000
        self.started = asyncio.Event()
        self.closed = False

    async def verify(self, grant, challenge):
        self.started.set()
        if self.block is not None:
            await self.block.wait()
        return self.budget

    async def close(self):
        self.closed = True


class AuthorityTests(unittest.IsolatedAsyncioTestCase):
    async def asyncSetUp(self):
        self.now, self.channel = 10., object()
        self.verifier = Verifier()
        self.auth = APILocalAuthority(self.verifier, monotonic=lambda: self.now)

    async def asyncTearDown(self):
        await self.auth.close()

    async def test_original_request_time_not_receipt_time_owns_budget(self):
        self.verifier.block = asyncio.Event()
        task = asyncio.create_task(self.auth.consume(GRANT, NONCE, channel=self.channel))
        await self.verifier.started.wait()
        self.now += .8
        self.verifier.block.set()
        lease = await task
        self.assertEqual(lease.deadline, 11.)
        self.now = 11.
        self.assertFalse(self.auth.authorized(lease))

    async def test_late_result_and_invalid_budgets_never_create_permission(self):
        for budget in (True, 0, 1001):
            self.verifier.budget = budget
            with self.subTest(budget=budget), self.assertRaises(LocalCameraAuthError):
                await self.auth.consume(GRANT, NONCE, channel=object())
        self.verifier.budget, self.verifier.block = 1000, asyncio.Event()
        task = asyncio.create_task(self.auth.consume(GRANT, NONCE, channel=self.channel))
        await asyncio.sleep(0)
        self.now += 1
        self.verifier.block.set()
        with self.assertRaises(LocalCameraAuthError):
            await task

    async def test_renew_keeps_only_existing_budget_and_cannot_revive_closed_channel(self):
        lease = await self.auth.consume(GRANT, NONCE, channel=self.channel)
        self.verifier.block, self.verifier.started = asyncio.Event(), asyncio.Event()
        task = asyncio.create_task(self.auth.renew(lease))
        await self.verifier.started.wait()
        self.assertTrue(self.auth.authorized(lease))
        self.auth.retire_channel(self.channel)
        self.verifier.block.set()
        with self.assertRaises(LocalCameraAuthError):
            await task
        self.assertFalse(self.auth.authorized(lease))

    async def test_close_cannot_restore_late_permission_and_repr_hides_proofs(self):
        lease = await self.auth.consume(GRANT, NONCE, channel=self.channel)
        self.assertNotIn(GRANT, repr(lease))
        self.assertNotIn(NONCE, repr(lease))
        await self.auth.close()
        self.assertFalse(self.auth.authorized(lease))
        with self.assertRaises(LocalCameraAuthError):
            await self.auth.renew(lease)

    async def test_cap_and_duplicate_channel_and_clock_rollback_are_closed(self):
        leases = [await self.auth.consume(GRANT, NONCE, channel=object()) for _ in range(4)]
        with self.assertRaises(LocalCameraAuthError):
            await self.auth.consume(GRANT, NONCE, channel=object())
        with self.assertRaises(LocalCameraAuthError):
            await self.auth.consume(GRANT, NONCE, channel=leases[0].channel)
        self.now = 9.
        self.assertFalse(self.auth.authorized(leases[0]))
        self.now = 10.
        self.assertFalse(self.auth.authorized(leases[0]))


def response(data=None, *, chunked=False, status=b'200 OK'):
    data = data if data is not None else {'v': 1, 'scope': 'camera.local.read',
        'site_key': SITE, 'device_key': DEVICE, 'valid_for_ms': 1000}
    raw = json.dumps({'data': data, 'meta': {'api_version': '1', 'request_id': BOOT}}).encode()
    if chunked:
        body = f'{len(raw):x}\r\n'.encode()+raw+b'\r\n0\r\n\r\n'
        length = b'Transfer-Encoding: chunked\r\n'
    else:
        body, length = raw, f'Content-Length: {len(raw)}\r\n'.encode()
    return b'HTTP/1.1 '+status+b'\r\nContent-Type: application/json\r\n'+length+b'\r\n'+body


class Writer:
    def __init__(self):
        self.wire = bytearray()
        self.closed = False

    def write(self, wire):
        self.wire.extend(wire)

    async def drain(self):
        pass

    def close(self):
        self.closed = True

    async def wait_closed(self):
        pass


class HttpsTests(unittest.IsolatedAsyncioTestCase):
    async def test_complete_valid_response_does_not_wait_for_tls_shutdown(self):
        entered, release = asyncio.Event(), asyncio.Event()
        async def held_close():
            entered.set()
            await release.wait()
        self.writer.wait_closed = held_close
        task = asyncio.create_task(self.client.verify(GRANT, NONCE))
        try:
            await asyncio.wait_for(entered.wait(), 1)
            # Response is already fully validated. Peer TLS close-notify must
            # not consume the remaining permission-verification budget.
            result = await asyncio.wait_for(asyncio.shield(task), .05)
            self.assertEqual(result, 1000)
            self.assertTrue(self.writer.closed)
        finally:
            release.set()
            await asyncio.gather(task, return_exceptions=True)

    async def test_cancellation_during_response_retires_writer_tracking(self):
        entered, release = asyncio.Event(), asyncio.Event()
        async def held_close():
            entered.set()
            await release.wait()
        self.writer.wait_closed = held_close
        self.wire = None
        task = asyncio.create_task(self.client.verify(GRANT, NONCE))
        try:
            await asyncio.sleep(.01)
            task.cancel()
            with self.assertRaises(asyncio.CancelledError):
                await task
            await asyncio.wait_for(entered.wait(), 1)
            self.assertTrue(self.writer.closed)
        finally:
            release.set()
            await asyncio.gather(task, return_exceptions=True)
            await self.client.close()
            self.assertFalse(self.client._writers)
            self.assertFalse(self.client._retiring)

    async def test_stalled_tls_retirement_aborts_transport_and_component_close_drains_it(self):
        from types import SimpleNamespace
        aborted = []
        self.writer.transport = SimpleNamespace(abort=lambda: aborted.append(True))
        async def held_close():
            await asyncio.Event().wait()
        self.writer.wait_closed = held_close
        self.assertEqual(await self.client.verify(GRANT, NONCE), 1000)
        await self.client.close()
        self.assertEqual(aborted, [True])
        self.assertFalse(self.client._writers)
        self.assertFalse(self.client._retiring)

    async def test_pending_tls_retirements_are_bounded_without_opening_a_fifth_connection(self):
        release = asyncio.Event()
        fourth_opened = asyncio.Event()
        writers = []
        readers = []
        async def connector(*args, **kwargs):
            reader = asyncio.StreamReader()
            readers.append(reader)
            writer = Writer()
            async def held_close():
                await release.wait()
            writer.wait_closed = held_close
            writers.append(writer)
            if len(writers) == 4:
                fourth_opened.set()
            else:
                reader.feed_data(response())
                reader.feed_eof()
            return reader, writer
        self.client._connector = connector
        try:
            for _ in range(3):
                self.assertEqual(await self.client.verify(GRANT, NONCE), 1000)
            fourth = asyncio.create_task(self.client.verify(GRANT, NONCE))
            await asyncio.wait_for(fourth_opened.wait(), 1)
            # Three retiring transports PLUS one response in progress already
            # exhaust the shared bound, even though neither set alone has four.
            with self.assertRaises(LocalCameraAuthError):
                await self.client.verify(GRANT, NONCE)
            self.assertEqual(len(writers), 4)
            readers[3].feed_data(response())
            readers[3].feed_eof()
            self.assertEqual(await fourth, 1000)
            self.assertTrue(all(writer.closed for writer in writers))
        finally:
            release.set()
            await self.client.close()
        self.assertFalse(self.client._writers)
        self.assertFalse(self.client._retiring)

    async def asyncSetUp(self):
        self.wire = response()
        self.writer = Writer()
        self.context = ssl.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self.reader = None
        self.calls = []
        async def connector(host, port, **kwargs):
            self.calls.append((host, port, kwargs))
            self.reader = asyncio.StreamReader()
            if self.wire is not None:
                self.reader.feed_data(self.wire)
                self.reader.feed_eof()
            return self.reader, self.writer
        self.client = HttpsLocalCameraVerifier('https://api.example.invalid/api/v1', SITE, DEVICE,
            connector=connector, context_loader=lambda **_: self.context)
        await self.client.start()

    async def asyncTearDown(self):
        await self.client.close()

    async def test_fixed_tls_origin_no_bearer_or_proxy_and_closed_budget_response(self):
        self.assertEqual(await self.client.verify(GRANT, NONCE), 1000)
        host, port, options = self.calls[0]
        self.assertEqual((host, port), ('api.example.invalid', 443))
        self.assertIs(options['ssl'], self.context)
        self.assertEqual(options['server_hostname'], host)
        self.assertTrue(self.context.check_hostname)
        self.assertEqual(self.context.verify_mode, ssl.CERT_REQUIRED)
        self.assertNotIn(b'Authorization:', self.writer.wire)
        self.assertTrue(self.writer.closed)

    async def test_chunked_success_and_denial_or_redirect_never_followed(self):
        self.wire = response(chunked=True)
        self.assertEqual(await self.client.verify(GRANT, NONCE), 1000)
        for status in (b'302 Found', b'403 Forbidden', b'503 Unavailable'):
            self.wire = response(status=status)
            with self.subTest(status=status), self.assertRaises(LocalCameraAuthError):
                await self.client.verify(GRANT, NONCE)
        self.assertEqual(len(self.calls), 4)

    async def test_laravel_nginx_identical_nosniff_headers_preserve_valid_permission(self):
        # Laravel SecurityHeaders and Nginx both emit this singleton in C02.
        # It does not frame the body or carry permission data.
        headers = b'X-Content-Type-Options: nosniff\r\nx-content-type-options: nosniff\r\n'
        for chunked in (False, True):
            self.wire = response(chunked=chunked).replace(b'Content-Type:', headers+b'Content-Type:', 1)
            with self.subTest(chunked=chunked):
                self.assertEqual(await self.client.verify(GRANT, NONCE), 1000)

    async def test_duplicate_framing_or_conflicting_headers_remain_rejected(self):
        bad_headers = (
            b'Content-Type: application/json\r\n',
            b'Content-Length: 1\r\n',
            b'Transfer-Encoding: chunked\r\nTransfer-Encoding: chunked\r\n',
            b'X-Content-Type-Options: nosniff\r\nX-Content-Type-Options: other\r\n',
            b'X-Content-Type-Options: other\r\nX-Content-Type-Options: other\r\n',
            b'X-Unrecognized: same\r\nX-Unrecognized: same\r\n',
        )
        for headers in bad_headers:
            self.wire = response().replace(b'Content-Type:', headers+b'Content-Type:', 1)
            with self.subTest(headers=headers), self.assertRaises(LocalCameraAuthError):
                await self.client.verify(GRANT, NONCE)

    async def test_rejects_changed_scope_boolean_ttl_duplicate_or_oversized_document(self):
        bad = [response({'v': 1, 'scope': 'camera.local.read', 'site_key': SITE,
            'device_key': DEVICE, 'valid_for_ms': True}), response({'unexpected': 'private'}),
            response().replace(b'"v": 1', b'"v": 1, "v": 1'),
            b'HTTP/1.1 200 OK\r\nContent-Type: application/json\r\nContent-Length: 99999\r\n\r\n']
        for wire in bad:
            self.wire = wire
            with self.subTest(), self.assertRaises(LocalCameraAuthError):
                await self.client.verify(GRANT, NONCE)

    async def test_stalled_server_is_bounded_and_close_cancels_inflight_without_late_result(self):
        self.wire = None
        with self.assertRaises(LocalCameraAuthError):
            await self.client.verify(GRANT, NONCE)
        self.assertTrue(self.writer.closed)
        task = asyncio.create_task(self.client.verify(GRANT, NONCE))
        await asyncio.sleep(.01)
        await self.client.close()
        self.assertTrue(task.done())
        with self.assertRaises(asyncio.CancelledError):
            await task
