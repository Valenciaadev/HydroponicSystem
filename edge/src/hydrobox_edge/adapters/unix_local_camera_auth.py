"""Optional auth-only endpoint in Core; never a camera/media or login server.

Existing filesystem ownership, kernel peer checks, connection bound and drained
cleanup are reused. A distinct camera-service UID must be explicitly supplied.
Not composed by CLI/runtime; no directories, users or device permissions created.
"""
import asyncio

from .unix_local_read import UnixLocalEndpoint
from ..domain.local_camera_protocol import (
    SCOPE, InvalidCameraDocument, decode_auth_request, encode_auth_response,
)
from ..domain.local_recovery import RecoveryBusy, RecoveryDenied, RecoveryUnavailable


class UnixLocalCameraAuthServer(UnixLocalEndpoint):
    def __init__(self, *, path, camera_uid: int, viewer_uids: frozenset[int], authority,
                 io_timeout: float = 0.25):
        if (type(viewer_uids) is not frozenset or not viewer_uids
                or any(type(uid) is not int or not 0 <= uid < 2**32 for uid in viewer_uids)
                or type(camera_uid) is not int or camera_uid in viewer_uids):
            raise ValueError('local camera service and viewer identities must be separate')
        super().__init__(path=path, allowed_uids=frozenset({camera_uid}),
                         io_timeout=io_timeout, max_clients=1)
        self._authority, self._viewer_uids = authority, viewer_uids

    async def _send(self, writer, response, operation):
        writer.write(encode_auth_response(response, operation=operation))
        await asyncio.wait_for(writer.drain(), self._io_timeout)

    async def _serve(self, reader, writer):
        channel = object()  # own connection AFTER the endpoint checked SO_PEERCRED
        try:
            while not self._closing:
                first = await asyncio.wait_for(reader.read(1), 5.0)
                if not first:
                    break
                rest = await asyncio.wait_for(reader.readuntil(b'\n'), self._io_timeout)
                request = decode_auth_request(first + rest)
                operation, correlation = request['op'], request['id']
                try:
                    if operation == 'consume':
                        if request['viewer_uid'] not in self._viewer_uids:
                            raise RecoveryDenied()
                        permit = self._authority.consume(request['ticket'], viewer_uid=request['viewer_uid'],
                            service_channel=channel, site_key=request['site_key'], device_key=request['device_key'])
                    elif operation == 'renew':
                        permit = self._authority.renew(request['lease'], service_channel=channel)
                    else:
                        self._authority.release(request['lease'], service_channel=channel)
                        permit = None
                    data = {} if permit is None else {
                        'lease': permit.token, 'scope': SCOPE, 'site_key': permit.site_key,
                        'device_key': permit.device_key, 'valid_for_ms': permit.valid_for_ms}
                    response = {'v': 1, 'id': correlation, 'ok': True, 'data': data}
                except (RecoveryDenied, RecoveryBusy, RecoveryUnavailable) as error:
                    code = ('denied' if isinstance(error, RecoveryDenied) else
                            'busy' if isinstance(error, RecoveryBusy) else 'unavailable')
                    response = {'v': 1, 'id': correlation, 'ok': False, 'error': {'code': code}}
                await self._send(writer, response, operation)
        except asyncio.CancelledError:
            raise
        except (InvalidCameraDocument, asyncio.LimitOverrunError, asyncio.TimeoutError,
                asyncio.IncompleteReadError, ConnectionError, OSError):
            # No valid correlation on malformed/truncated/slow input. Close,
            # never echo it or fabricate a matching success/error permission.
            pass
        finally:
            self._authority.close_service_channel(channel)
            writer.close()
            try:
                await asyncio.wait_for(writer.wait_closed(), self._io_timeout)
            except (OSError, asyncio.TimeoutError):
                pass
