"""SerialTransport backed by the real host-simulated C++ firmware peer."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from pathlib import Path

from hydrobox_edge.domain.errors import TransientAdapterError


class FirmwareProcessSerialTransport:
    """Test-only process boundary; it never opens an operating-system serial port."""

    def __init__(self, executable: Path):
        self._executable = Path(executable)
        self._process: asyncio.subprocess.Process | None = None
        self._stderr_task: asyncio.Task[bytes] | None = None
        self._handshake_complete = False

    async def connect(self) -> None:
        if self._process is not None:
            raise TransientAdapterError("firmware process already owns the transport")
        if not self._executable.is_file():
            raise TransientAdapterError("firmware host peer executable is absent")
        self._process = await asyncio.create_subprocess_exec(
            str(self._executable),
            stdin=asyncio.subprocess.PIPE,
            stdout=asyncio.subprocess.PIPE,
            stderr=asyncio.subprocess.PIPE,
        )
        assert self._process.stderr is not None
        self._stderr_task = asyncio.create_task(
            self._process.stderr.read(), name="firmware-host-peer-stderr"
        )

    async def handshake(self) -> None:
        process = self._require_process()
        if process.returncode is not None:
            raise TransientAdapterError("firmware process exited before handshake")
        self._handshake_complete = True

    async def wait_until_disconnected(self) -> None:
        process = self._require_process()
        await process.wait()

    async def send(self, frame: bytes) -> None:
        process = self._require_process()
        if not self._handshake_complete or process.stdin is None:
            raise TransientAdapterError("firmware process transport is not ready")
        if process.returncode is not None or process.stdin.is_closing():
            raise TransientAdapterError("firmware process is disconnected")
        process.stdin.write(bytes(frame))
        try:
            await process.stdin.drain()
        except (BrokenPipeError, ConnectionResetError) as error:
            raise TransientAdapterError("firmware process write failed") from error

    async def events(self) -> AsyncIterator[bytes]:
        process = self._require_process()
        if process.stdout is None:
            raise TransientAdapterError("firmware process output is absent")
        while True:
            line = await process.stdout.readline()
            if not line:
                return
            yield line

    async def close(self) -> None:
        process = self._process
        self._handshake_complete = False
        if process is None:
            return
        if process.stdin is not None and not process.stdin.is_closing():
            process.stdin.close()
            try:
                await process.stdin.wait_closed()
            except (BrokenPipeError, ConnectionResetError):
                pass
        try:
            await asyncio.wait_for(process.wait(), timeout=1.0)
        except asyncio.TimeoutError:
            process.kill()
            await process.wait()
        if self._stderr_task is not None:
            stderr = await self._stderr_task
            if process.returncode not in (0, None):
                raise TransientAdapterError(
                    f"firmware host peer exited {process.returncode}: "
                    f"{stderr.decode('utf-8', errors='replace').strip()}"
                )
        self._stderr_task = None
        self._process = None

    def _require_process(self) -> asyncio.subprocess.Process:
        if self._process is None:
            raise TransientAdapterError("firmware process is disconnected")
        return self._process
