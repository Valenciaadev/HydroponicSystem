"""Root-only local credential administration, in the existing Edge owner."""
import asyncio
from dataclasses import asdict

from .unix_local_read import UnixLocalEndpoint
from ..domain.local_admin_protocol import InvalidAdminDocument, decode_request, encode_document
from ..domain.local_recovery import RecoveryBusy, RecoveryConflict


class UnixLocalAdminServer(UnixLocalEndpoint):
    def __init__(self, *, path, access, on_provisioned, io_timeout=5.0):
        super().__init__(path=path, allowed_uids=frozenset({0}), private=True,
                         max_clients=1, io_timeout=io_timeout)
        self._access, self._on_provisioned = access, on_provisioned

    async def _request(self, reader, *, prompting=False):
        first = await asyncio.wait_for(reader.read(1), 300 if prompting else self._io_timeout)
        if not first:
            return None
        if first == b"\n":
            raise InvalidAdminDocument()
        rest = await asyncio.wait_for(reader.readuntil(b"\n"), self._io_timeout)
        return decode_request(first + rest)

    async def _send(self, writer, document):
        writer.write(encode_document(document))
        await asyncio.wait_for(writer.drain(), self._io_timeout)

    async def _serve(self, reader, writer):
        correlation = None
        try:
            request = await self._request(reader)
            if request is None:
                return
            correlation = request["id"]
            if request["op"] != "status":
                raise InvalidAdminDocument()
            await self._send(writer, {"v": 1, "id": correlation, "ok": True,
                "data": {"generation": self._access.provision_generation_for_owner()}})
            correlation = None
            request = await self._request(reader, prompting=True)
            if request is None:
                return
            correlation = request["id"]
            if request["op"] != "provision":
                raise InvalidAdminDocument()
            # Public service shields admitted work; EOF/cancel cannot replay it.
            receipt = await self._access.provision_for_owner(request.pop("password"),
                expected_generation=request["expected_generation"])
            await self._on_provisioned()  # owner contains read bind errors, not password commit
            await self._send(writer, {"v": 1, "id": correlation, "ok": True, "data": asdict(receipt)})
        except asyncio.CancelledError:
            raise
        except (asyncio.IncompleteReadError, ConnectionError):
            pass
        except Exception as error:
            if isinstance(error, RecoveryBusy):
                code = "busy"
            elif isinstance(error, RecoveryConflict):
                code = "conflict"
            elif isinstance(error, (InvalidAdminDocument, asyncio.LimitOverrunError)):
                code = "invalid_request"
            elif isinstance(error, asyncio.TimeoutError):
                code = "timeout"
            else:
                code = "unavailable"
            try:
                await self._send(writer, {"v": 1, "id": correlation, "ok": False, "error": {"code": code}})
            except Exception:
                pass
        finally:
            writer.close()
            try:
                await asyncio.wait_for(writer.wait_closed(), self._io_timeout)
            except (OSError, asyncio.TimeoutError):
                pass
