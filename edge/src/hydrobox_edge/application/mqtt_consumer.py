"""Supervised message-bus session which drains MQTT v1 intents durably."""

from __future__ import annotations

import asyncio

from ..domain.errors import TransientAdapterError
from ..domain.mqtt_v1 import MqttContractError
from ..domain.sync_v1 import SyncContractError
from ..ports.event_store import EventStore
from ..ports.message_bus import MessageBus, MessageBusMessage
from .mqtt_ingress import MqttIntentIngress


class MqttMessageBusSession:
    def __init__(
        self, *, bus: MessageBus, ingress: MqttIntentIngress, store: EventStore
    ):
        self._bus = bus
        self._ingress = ingress
        self._store = store

    async def connect(self) -> None:
        await self._bus.connect()

    async def wait_until_disconnected(self) -> None:
        consuming = asyncio.create_task(self._consume(), name="mqtt-v1-consumer")
        disconnected = asyncio.create_task(
            self._bus.wait_until_disconnected(), name="mqtt-v1-disconnected"
        )
        try:
            done, _ = await asyncio.wait(
                {consuming, disconnected}, return_when=asyncio.FIRST_COMPLETED
            )
            if consuming in done:
                consuming.result()
                if disconnected not in done:
                    raise TransientAdapterError("MQTT message stream ended before disconnect")
            if disconnected in done:
                disconnected.result()
        finally:
            for task in (consuming, disconnected):
                if not task.done():
                    task.cancel()
            await asyncio.gather(consuming, disconnected, return_exceptions=True)

    async def close(self) -> None:
        await self._bus.close()

    async def _consume(self) -> None:
        async for message in self._bus.messages():
            try:
                self._validate_delivery(message)
                await self._ingress.handle(message.topic, message.payload)
            except (MqttContractError, SyncContractError) as error:
                self._store.append_journal(
                    "mqtt.message.rejected", {"code": error.code}
                )
            await self._bus.acknowledge(message)

    @staticmethod
    def _validate_delivery(message: MessageBusMessage) -> None:
        if message.qos != 1:
            raise MqttContractError(
                "mqtt.payload_invalid", "MQTT v1 delivery must use QoS 1"
            )
        if message.retained:
            raise MqttContractError(
                "mqtt.payload_invalid", "MQTT v1 delivery must not be retained"
            )
