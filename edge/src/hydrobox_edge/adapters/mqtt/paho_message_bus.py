"""MQTT 3.1.1 subscriber with mTLS and durable manual acknowledgements."""

from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator, Callable
import ssl
from typing import Any

import paho.mqtt.client as mqtt

from ...config import EdgeConfig, Environment
from ...domain.errors import ConfigurationError, TransientAdapterError
from ...ports.message_bus import MessageBusMessage
from ...security import InsecurePermissionsError, require_private_file


_CLOSED = object()


class PahoMqttMessageBus:
    def __init__(
        self,
        config: EdgeConfig,
        *,
        client_factory: Callable[[str], Any] | None = None,
        tls_context_factory: Callable[[], ssl.SSLContext] | None = None,
    ):
        if config.message_bus_adapter != "mqtt":
            raise ConfigurationError("Paho MQTT adapter requires message_bus_adapter=mqtt")
        self._config = config
        self._client_factory = client_factory or self._default_client
        self._tls_context_factory = tls_context_factory or self._build_tls_context
        self._client: Any | None = None
        self._loop: asyncio.AbstractEventLoop | None = None
        self._incoming: asyncio.Queue[MessageBusMessage | object] = asyncio.Queue(
            maxsize=config.mqtt_queue_limit
        )
        self._ready = asyncio.Event()
        self._disconnected = asyncio.Event()
        self._failure: TransientAdapterError | None = None
        self._closing = False

    async def connect(self) -> None:
        if self._client is not None:
            raise TransientAdapterError("mqtt.already_connected")
        self._loop = asyncio.get_running_loop()
        self._incoming = asyncio.Queue(maxsize=self._config.mqtt_queue_limit)
        self._ready.clear()
        self._disconnected.clear()
        self._failure = None
        self._closing = False
        client_id = f"hydrobox-edge-{self._config.device_id}"
        client = self._client_factory(client_id)
        self._client = client
        client.on_connect = self._on_connect
        client.on_subscribe = self._on_subscribe
        client.on_message = self._on_message
        client.on_disconnect = self._on_disconnect
        try:
            context = self._tls_context_factory()
            if not context.check_hostname or context.verify_mode != ssl.CERT_REQUIRED:
                raise ConfigurationError("mqtt TLS context must verify peer hostname")
            client.tls_set_context(context)
            client.tls_insecure_set(False)
            await asyncio.to_thread(
                client.connect,
                self._config.mqtt_host,
                self._config.mqtt_port,
                30,
            )
            client.loop_start()
            await asyncio.wait_for(
                self._ready.wait(),
                timeout=self._config.mqtt_connect_timeout_seconds,
            )
            if self._failure is not None:
                raise self._failure
        except ConfigurationError:
            await self.close()
            raise
        except asyncio.TimeoutError as error:
            await self.close()
            raise TransientAdapterError("mqtt.connect_timeout") from error
        except (OSError, ssl.SSLError) as error:
            await self.close()
            code = "mqtt.tls_failed" if isinstance(error, ssl.SSLError) else "mqtt.broker_unavailable"
            raise TransientAdapterError(code) from error
        except TransientAdapterError:
            await self.close()
            raise
        except Exception as error:
            await self.close()
            raise TransientAdapterError("mqtt.broker_unavailable") from error

    async def wait_until_disconnected(self) -> None:
        await self._disconnected.wait()
        if self._failure is not None:
            raise self._failure

    async def publish(
        self, topic: str, payload: bytes, *, idempotency_key: str
    ) -> None:
        del topic, payload, idempotency_key
        raise ConfigurationError("MQTT v1 Edge adapter is subscribe-only")

    async def acknowledge(self, message: MessageBusMessage) -> None:
        client = self._client
        if client is None:
            raise TransientAdapterError("mqtt.disconnected")
        result = await asyncio.to_thread(client.ack, int(message.delivery_id), message.qos)
        if result != mqtt.MQTT_ERR_SUCCESS:
            raise TransientAdapterError("mqtt.ack_failed")

    async def close(self) -> None:
        client, self._client = self._client, None
        self._closing = True
        cleanup_failed = False
        if client is not None:
            try:
                await asyncio.to_thread(client.disconnect)
            except Exception:
                cleanup_failed = True
            try:
                await asyncio.to_thread(client.loop_stop)
            except Exception:
                cleanup_failed = True
        self._disconnected.set()
        if cleanup_failed:
            raise TransientAdapterError("mqtt.close_failed")

    async def messages(self) -> AsyncIterator[MessageBusMessage]:
        while True:
            item = await self._incoming.get()
            if item is _CLOSED:
                return
            yield item

    def _default_client(self, client_id: str) -> mqtt.Client:
        return mqtt.Client(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id=client_id,
            clean_session=False,
            protocol=mqtt.MQTTv311,
            reconnect_on_failure=False,
            manual_ack=True,
        )

    def _build_tls_context(self) -> ssl.SSLContext:
        if None in (
            self._config.mqtt_ca_file,
            self._config.mqtt_cert_file,
            self._config.mqtt_key_file,
        ):
            raise ConfigurationError("mqtt TLS material is incomplete")
        for path in (
            self._config.mqtt_ca_file,
            self._config.mqtt_cert_file,
            self._config.mqtt_key_file,
        ):
            if not path.is_file():
                raise ConfigurationError("mqtt TLS material is unavailable")
        if self._config.environment is Environment.PRODUCTION:
            try:
                require_private_file(self._config.mqtt_key_file)
            except InsecurePermissionsError as error:
                raise ConfigurationError(
                    "mqtt private key permissions are insecure"
                ) from error
        try:
            context = ssl.create_default_context(
                ssl.Purpose.SERVER_AUTH,
                cafile=str(self._config.mqtt_ca_file),
            )
            context.minimum_version = ssl.TLSVersion.TLSv1_2
            context.check_hostname = True
            context.verify_mode = ssl.CERT_REQUIRED
            context.load_cert_chain(
                certfile=str(self._config.mqtt_cert_file),
                keyfile=str(self._config.mqtt_key_file),
            )
        except (OSError, ssl.SSLError) as error:
            raise ConfigurationError("mqtt TLS material is invalid") from error
        return context

    def _on_connect(self, client, _userdata, _flags, reason_code, _properties) -> None:
        value = _reason_value(reason_code)
        if value != 0:
            code = (
                "mqtt.auth_denied"
                if value in {4, 5, 134, 135}
                else "mqtt.broker_unavailable"
            )
            self._signal_failure(code)
            return
        result, _mid = client.subscribe(
            [
                (self._topic("commands"), 1),
                (self._topic("dosing-requests"), 1),
            ]
        )
        if result != mqtt.MQTT_ERR_SUCCESS:
            self._signal_failure("mqtt.subscribe_failed")

    def _on_subscribe(
        self, _client, _userdata, _mid, reason_code_list, _properties
    ) -> None:
        if len(reason_code_list) != 2 or any(
            _reason_value(reason) != 1 for reason in reason_code_list
        ):
            self._signal_failure("mqtt.acl_denied")
            return
        self._call_soon(self._ready.set)

    def _on_message(self, _client, _userdata, message) -> None:
        item = MessageBusMessage(
            topic=str(message.topic),
            payload=bytes(message.payload),
            delivery_id=int(message.mid),
            qos=int(message.qos),
            retained=bool(message.retain),
        )
        self._call_soon(self._enqueue, item)

    def _on_disconnect(
        self, _client, _userdata, _disconnect_flags, reason_code, _properties
    ) -> None:
        if not self._closing and _reason_value(reason_code) != 0:
            self._failure = TransientAdapterError("mqtt.disconnected")
        self._call_soon(self._mark_disconnected)

    def _enqueue(self, message: MessageBusMessage) -> None:
        try:
            self._incoming.put_nowait(message)
        except asyncio.QueueFull:
            self._failure = TransientAdapterError("mqtt.inbox_backpressure")
            self._mark_disconnected()

    def _signal_failure(self, code: str) -> None:
        self._failure = TransientAdapterError(code)
        self._call_soon(self._ready.set)

    def _mark_disconnected(self) -> None:
        self._disconnected.set()
        try:
            self._incoming.put_nowait(_CLOSED)
        except asyncio.QueueFull:
            pass

    def _call_soon(self, callback, *args) -> None:
        if self._loop is not None:
            self._loop.call_soon_threadsafe(callback, *args)

    def _topic(self, suffix: str) -> str:
        return (
            f"hydrobox/v1/sites/{self._config.site_id}/devices/"
            f"{self._config.device_id}/{suffix}"
        )


def _reason_value(reason: Any) -> int:
    value = getattr(reason, "value", reason)
    try:
        return int(value)
    except (TypeError, ValueError):
        return -1
