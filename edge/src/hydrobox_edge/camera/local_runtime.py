"""Explicit local capture profile, reusing the existing camera owner and IPC."""
import asyncio
import os
import signal
import sys

from ..adapters.simulation.clock import SystemClock
from ..config import Environment
from .composition import CameraAssembly
from .domain import CameraConfigurationError, CameraDemand, PermanentCameraError
from .gstreamer_capture import GStreamerCapture


class DisabledRemoteDemand:
    async def current_demand(self):
        return CameraDemand(0)


class DisabledRemotePublisher:
    async def open(self, demand):
        raise PermanentCameraError('camera.remote_disabled')

    async def publish(self, frame):
        raise PermanentCameraError('camera.remote_disabled')

    async def close(self):
        pass


def local_camera_assembly(config):
    local = config.local_preview
    if (sys.platform != 'linux' or os.geteuid() == 0 or not config.enabled
            or config.environment not in {Environment.TEST, Environment.DEVELOPMENT}
            or config.adapter != 'local' or local is None or not config.capture_device
            or os.geteuid() in local.viewer_uids or os.geteuid() == local.auth_server_uid):
        raise CameraConfigurationError('local camera service profile is not admissible')
    clock = SystemClock()
    return CameraAssembly(config, control_plane=DisabledRemoteDemand(),
        capture=GStreamerCapture(config.capture_device, clock=clock, capture_format=config.capture_format),
        publisher=DisabledRemotePublisher(), clock=clock)


async def run_local_camera(config, stop=None):
    assembly = local_camera_assembly(config)
    runtime_stop = stop if stop is not None else asyncio.Event()
    if stop is None:
        loop = asyncio.get_running_loop()
        for name in (signal.SIGINT, signal.SIGTERM):
            loop.add_signal_handler(name, runtime_stop.set)
    await assembly.run(runtime_stop)
    return 0
