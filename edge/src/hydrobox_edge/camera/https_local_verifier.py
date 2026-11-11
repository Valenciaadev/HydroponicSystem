"""Bounded asynchronous HTTPS proof verification. No human/Edge bearer or proxy."""
import asyncio
import json
import re
import ssl
from urllib.parse import urlsplit
from uuid import UUID

from .local_auth_client import LocalCameraAuthError, RPC_SECONDS
from .local_media_protocol import _pairs, _constant


def local_api_origin(base_url, site_key, device_key):
    try:
        parsed = urlsplit(base_url)
        port = 443 if parsed.port is None else parsed.port
        if (type(base_url) is not str or parsed.scheme != 'https' or not parsed.hostname
                or parsed.username is not None or parsed.password is not None
                or parsed.query or parsed.fragment or not 1 <= port <= 65535
                or not re.fullmatch(r'(?:/[A-Za-z0-9_-]+)*/api/v1', parsed.path)
                or any(ord(c) <= 32 or ord(c) == 127 or c == '\\' for c in base_url)
                or any(type(k) is not str or not re.fullmatch(r'[a-z][a-z0-9_-]{2,63}', k)
                       for k in (site_key, device_key))):
            raise ValueError
        host = parsed.hostname.encode('idna').decode('ascii')
        return host, port, parsed.path
    except (TypeError, ValueError, UnicodeError):
        raise ValueError('invalid local camera API origin') from None


class HttpsLocalCameraVerifier:
    MAX_BYTES = 4096

    def __init__(self, base_url, site_key, device_key, *, ca_file=None,
                 connector=asyncio.open_connection, context_loader=ssl.create_default_context):
        self._host, port, path = local_api_origin(base_url, site_key, device_key)
        host = '['+self._host+']' if ':' in self._host else self._host
        self._host_header = host + (':'+str(port) if port != 443 else '')
        self._port, self._site, self._device = port, site_key, device_key
        self._path = path+'/sites/'+site_key+'/camera-local/verify'
        self._ca, self._loader, self._connector = ca_file, context_loader, connector
        self._context = None
        self._closed = False
        self._tasks, self._writers = set(), set()
        self._retiring = set()

    async def start(self):
        # Distribution trust-store loading stays off the event-loop/capture thread.
        task = asyncio.create_task(asyncio.to_thread(self._loader, cafile=self._ca))
        try:
            context = await asyncio.shield(task)
        except asyncio.CancelledError:
            await asyncio.gather(task, return_exceptions=True)
            raise
        if (self._closed or not isinstance(context, ssl.SSLContext)
                or context.verify_mode != ssl.CERT_REQUIRED or not context.check_hostname):
            raise LocalCameraAuthError('untrusted')
        self._context = context

    async def verify(self, grant, challenge):
        if self._closed or self._context is None:
            raise LocalCameraAuthError('unavailable')
        if len(self._tasks)+len(self._retiring) >= 4:
            raise LocalCameraAuthError('busy')
        if (type(challenge) is not str or not re.fullmatch(r'[0-9a-f]{64}', challenge)
                or type(grant) is not str or len(grant) > 3072
                or re.fullmatch(r'api-lcam-grant-1\.[A-Za-z0-9+/=]{32,}', grant) is None):
            raise LocalCameraAuthError('invalid_request')
        task = asyncio.current_task()
        self._tasks.add(task)
        try:
            return await asyncio.wait_for(self._exchange(grant, challenge), RPC_SECONDS)
        except asyncio.CancelledError:
            raise
        except Exception:
            raise LocalCameraAuthError('unavailable') from None
        finally:
            self._tasks.discard(task)

    async def _exchange(self, grant, challenge):
        writer = None
        try:
            reader, writer = await self._connector(self._host, self._port, ssl=self._context,
                server_hostname=self._host, limit=self.MAX_BYTES+1)
            self._writers.add(writer)
            if self._closed:
                raise LocalCameraAuthError('cancelled')
            body = json.dumps({'device_key': self._device, 'challenge': challenge, 'grant': grant},
                              separators=(',', ':')).encode('ascii')
            wire = ('POST '+self._path+' HTTP/1.1\r\nHost: '+self._host_header+
                    '\r\nAccept: application/json\r\nContent-Type: application/json\r\nConnection: close'+
                    '\r\nContent-Length: '+str(len(body))+'\r\n\r\n').encode('ascii')+body
            writer.write(wire)
            await writer.drain()
            status = await reader.readuntil(b'\r\n')
            if not re.fullmatch(rb'HTTP/1\.[01] 200 [^\r\n]*\r\n', status) or len(status) > 256:
                raise LocalCameraAuthError('denied')
            headers, size = {}, len(status)
            while True:
                line = await reader.readuntil(b'\r\n')
                size += len(line)
                if size > self.MAX_BYTES:
                    raise ValueError
                if line == b'\r\n':
                    break
                name, value = line[:-2].split(b':', 1)
                if not re.fullmatch(rb'[A-Za-z0-9-]+', name):
                    raise ValueError
                name, value = name.lower(), value.strip().lower()
                if name in headers:
                    # Laravel and the reverse proxy can both emit nosniff.
                    # Accept only this identical informational singleton; body
                    # framing/type duplicates and all conflicting values fail.
                    if name == b'x-content-type-options' and headers[name] == value == b'nosniff':
                        continue
                    raise ValueError
                headers[name] = value
            if headers.get(b'content-type', b'').split(b';')[0] != b'application/json':
                raise ValueError
            encoding, length = headers.get(b'transfer-encoding'), headers.get(b'content-length')
            if encoding is not None:
                if encoding != b'chunked' or length is not None:
                    raise ValueError
                result = bytearray()
                while True:
                    chunk = await reader.readuntil(b'\r\n')
                    if not re.fullmatch(rb'[0-9a-fA-F]{1,8}\r\n', chunk):
                        raise ValueError
                    count = int(chunk[:-2], 16)
                    if count > self.MAX_BYTES-len(result):
                        raise ValueError
                    if count == 0:
                        if await reader.readexactly(2) != b'\r\n':
                            raise ValueError
                        break
                    result.extend(await reader.readexactly(count))
                    if await reader.readexactly(2) != b'\r\n':
                        raise ValueError
                raw = bytes(result)
            elif length is not None:
                if not re.fullmatch(rb'[0-9]{1,6}', length) or int(length) > self.MAX_BYTES:
                    raise ValueError
                raw = await reader.readexactly(int(length))
            else:
                raw = bytearray()
                while True:
                    chunk = await reader.read(self.MAX_BYTES+1-len(raw))
                    if not chunk:
                        break
                    raw.extend(chunk)
                    if len(raw) > self.MAX_BYTES:
                        raise ValueError
                raw = bytes(raw)
            document = json.loads(raw, object_pairs_hook=_pairs, parse_constant=_constant)
            data, meta = document['data'], document['meta']
            if (type(document) is not dict or set(document) != {'data', 'meta'}
                    or type(meta) is not dict or set(meta) != {'api_version', 'request_id'}
                    or meta.get('api_version') != '1' or type(meta['request_id']) is not str
                    or str(UUID(meta['request_id'])) != meta['request_id']
                    or type(data) is not dict or set(data) != {'v', 'scope', 'site_key', 'device_key', 'valid_for_ms'}
                    or type(data['v']) is not int or data['v'] != 1 or data['scope'] != 'camera.local.read'
                    or (data['site_key'], data['device_key']) != (self._site, self._device)
                    or type(data['valid_for_ms']) is not int or not 1 <= data['valid_for_ms'] <= 1000):
                raise ValueError
            return data['valid_for_ms']
        finally:
            if writer is not None:
                writer.close()
                # A validated response must not wait for peer TLS close-notify.
                # Close immediately, then retain bounded ownership until retired.
                task = asyncio.create_task(self._retire_writer(writer))
                self._retiring.add(task)
                task.add_done_callback(self._retirement_done)

    def _retirement_done(self, task):
        self._retiring.discard(task)
        if not task.cancelled():
            task.exception()  # Retain no unobserved task or transport diagnostics.

    async def _retire_writer(self, writer):
        try:
            await asyncio.wait_for(writer.wait_closed(), .1)
        except (OSError, asyncio.TimeoutError, asyncio.CancelledError) as error:
            transport = getattr(writer, 'transport', None)
            if transport is not None:
                transport.abort()
            if isinstance(error, asyncio.CancelledError):
                raise
        finally:
            self._writers.discard(writer)

    async def close(self):
        self._closed = True
        self._context = None
        for writer in tuple(self._writers):
            writer.close()
        tasks = [task for task in self._tasks if task is not asyncio.current_task()]
        for task in tasks:
            task.cancel()
        await asyncio.gather(*tasks, return_exceptions=True)
        await asyncio.gather(*tuple(self._retiring), return_exceptions=True)
