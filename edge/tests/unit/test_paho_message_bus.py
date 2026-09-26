import asyncio
from dataclasses import replace
from pathlib import Path
import ssl
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch

import paho.mqtt.client as mqtt

from hydrobox_edge.adapters.mqtt import PahoMqttMessageBus
from hydrobox_edge.config import EdgeConfig, Environment
from hydrobox_edge.domain.errors import ConfigurationError, TransientAdapterError
from hydrobox_edge.security import InsecurePermissionsError


class FakeTlsContext:
    check_hostname = True
    verify_mode = ssl.CERT_REQUIRED


class FakePahoClient:
    def __init__(
        self,
        *,
        grants=(1, 1),
        connect_reason=0,
        disconnect_error=None,
        loop_stop_error=None,
    ):
        self.grants = grants
        self.connect_reason = connect_reason
        self.disconnect_error = disconnect_error
        self.loop_stop_error = loop_stop_error
        self.on_connect = None
        self.on_subscribe = None
        self.on_message = None
        self.on_disconnect = None
        self.context = None
        self.insecure = None
        self.subscriptions = None
        self.connected_to = None
        self.loop_started = False
        self.loop_stop_calls = 0
        self.acked = []

    def tls_set_context(self, context):
        self.context = context

    def tls_insecure_set(self, value):
        self.insecure = value

    def connect(self, host, port, keepalive):
        self.connected_to = (host, port, keepalive)
        self.on_connect(self, None, None, self.connect_reason, None)
        return mqtt.MQTT_ERR_SUCCESS

    def subscribe(self, subscriptions):
        self.subscriptions = subscriptions
        self.on_subscribe(self, None, 1, list(self.grants), None)
        return mqtt.MQTT_ERR_SUCCESS, 1

    def loop_start(self):
        self.loop_started = True

    def ack(self, delivery_id, qos):
        self.acked.append((delivery_id, qos))
        return mqtt.MQTT_ERR_SUCCESS

    def disconnect(self):
        if self.disconnect_error is not None:
            raise self.disconnect_error
        if self.on_disconnect is not None:
            self.on_disconnect(self, None, None, 0, None)

    def loop_stop(self):
        self.loop_stop_calls += 1
        if self.loop_stop_error is not None:
            raise self.loop_stop_error
        self.loop_started = False

    def emit(self, topic, payload, *, mid=1, qos=1, retain=False):
        self.on_message(
            self,
            None,
            SimpleNamespace(
                topic=topic,
                payload=payload,
                mid=mid,
                qos=qos,
                retain=retain,
            ),
        )


def mqtt_config():
    root = Path.cwd().resolve()
    return EdgeConfig.from_environment(
        {
            "HYDROBOX_EDGE_SITE_ID": "site_test",
            "HYDROBOX_EDGE_DEVICE_ID": "edge_test",
            "HYDROBOX_EDGE_ENVIRONMENT": "test",
            "HYDROBOX_EDGE_STATE_DIR": str(root / "edge-test-state"),
            "HYDROBOX_EDGE_SERIAL_ADAPTER": "disabled",
            "HYDROBOX_EDGE_MESSAGE_BUS_ADAPTER": "mqtt",
            "HYDROBOX_EDGE_MQTT_HOST": "broker.test",
            "HYDROBOX_EDGE_MQTT_CA_FILE": str(root / "ca.pem"),
            "HYDROBOX_EDGE_MQTT_CERT_FILE": str(root / "cert.pem"),
            "HYDROBOX_EDGE_MQTT_KEY_FILE": str(root / "key.pem"),
            "HYDROBOX_EDGE_MQTT_CONNECT_TIMEOUT_SECONDS": "1",
        }
    )


class PahoMqttMessageBusTests(unittest.IsolatedAsyncioTestCase):
    def test_default_client_uses_v311_persistent_session_and_manual_ack(self):
        bus = PahoMqttMessageBus(
            mqtt_config(), tls_context_factory=FakeTlsContext
        )

        with patch(
            "hydrobox_edge.adapters.mqtt.paho_message_bus.mqtt.Client"
        ) as factory:
            bus._default_client("stable-edge-id")

        factory.assert_called_once_with(
            mqtt.CallbackAPIVersion.VERSION2,
            client_id="stable-edge-id",
            clean_session=False,
            protocol=mqtt.MQTTv311,
            reconnect_on_failure=False,
            manual_ack=True,
        )

    async def test_subscribes_exact_topics_and_acknowledges_only_on_request(self):
        client = FakePahoClient()
        client_ids = []
        bus = PahoMqttMessageBus(
            mqtt_config(),
            client_factory=lambda client_id: client_ids.append(client_id) or client,
            tls_context_factory=FakeTlsContext,
        )

        await bus.connect()
        self.assertEqual(client_ids, ["hydrobox-edge-edge_test"])
        self.assertEqual(client.connected_to, ("broker.test", 8883, 30))
        self.assertIs(client.context.__class__, FakeTlsContext)
        self.assertFalse(client.insecure)
        self.assertEqual(
            client.subscriptions,
            [
                ("hydrobox/v1/sites/site_test/devices/edge_test/commands", 1),
                (
                    "hydrobox/v1/sites/site_test/devices/edge_test/dosing-requests",
                    1,
                ),
            ],
        )

        client.emit(client.subscriptions[0][0], b"payload", mid=7)
        await asyncio.sleep(0)
        message = await anext(bus.messages())
        self.assertEqual(client.acked, [])
        await bus.acknowledge(message)
        self.assertEqual(client.acked, [(7, 1)])
        await bus.close()

    async def test_rejects_subscription_downgrade_or_acl_denial(self):
        client = FakePahoClient(grants=(1, 128))
        bus = PahoMqttMessageBus(
            mqtt_config(),
            client_factory=lambda _client_id: client,
            tls_context_factory=FakeTlsContext,
        )

        with self.assertRaisesRegex(TransientAdapterError, "mqtt.acl_denied"):
            await bus.connect()

    async def test_maps_v2_connack_authorization_without_leaking_details(self):
        client = FakePahoClient(connect_reason=135)
        bus = PahoMqttMessageBus(
            mqtt_config(),
            client_factory=lambda _client_id: client,
            tls_context_factory=FakeTlsContext,
        )

        with self.assertRaisesRegex(TransientAdapterError, "^mqtt.auth_denied$"):
            await bus.connect()

    async def test_close_attempts_loop_cleanup_and_surfaces_failure(self):
        client = FakePahoClient(disconnect_error=OSError("sensitive detail"))
        bus = PahoMqttMessageBus(
            mqtt_config(),
            client_factory=lambda _client_id: client,
            tls_context_factory=FakeTlsContext,
        )
        await bus.connect()

        with self.assertRaisesRegex(TransientAdapterError, "^mqtt.close_failed$"):
            await bus.close()

        self.assertEqual(client.loop_stop_calls, 1)

    def test_production_rejects_insecure_private_key_permissions(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            paths = [root / "ca.pem", root / "cert.pem", root / "key.pem"]
            for path in paths:
                path.touch()
            config = replace(
                mqtt_config(),
                environment=Environment.PRODUCTION,
                mqtt_ca_file=paths[0],
                mqtt_cert_file=paths[1],
                mqtt_key_file=paths[2],
            )
            bus = PahoMqttMessageBus(config)

            with patch(
                "hydrobox_edge.adapters.mqtt.paho_message_bus.require_private_file",
                side_effect=InsecurePermissionsError("unsafe"),
            ), self.assertRaisesRegex(ConfigurationError, "permissions are insecure"):
                bus._build_tls_context()


if __name__ == "__main__":
    unittest.main()
