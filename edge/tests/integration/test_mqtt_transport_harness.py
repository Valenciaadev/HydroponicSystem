import asyncio
import hashlib
import json
import os
from pathlib import Path
import ssl
import subprocess
import tempfile
import unittest

from hydrobox_edge.adapters.mqtt import PahoMqttMessageBus
from hydrobox_edge.adapters.sqlite import SQLiteEventStore
from hydrobox_edge.application.mqtt_consumer import MqttMessageBusSession
from hydrobox_edge.application.mqtt_ingress import MqttIntentIngress
from hydrobox_edge.config import EdgeConfig

from edge.tests.support.mqtt_test_broker import (
    MqttTestBroker,
    mqtt_connect,
    mqtt_publish,
    mqtt_subscribe,
    raw_connect,
)


ENABLED = os.environ.get("HYDROBOX_MQTT_TRANSPORT_INTEGRATION") == "1"
DESKTOP_ROOT = Path(__file__).parents[3]
WEB_ROOT = Path(os.environ.get("HYDROBOX_MQTT_TEST_WEB_ROOT", DESKTOP_ROOT.parent / "Web"))
PHP = os.environ.get("HYDROBOX_MQTT_TEST_PHP", "php")
OPENSSL = os.environ.get("HYDROBOX_MQTT_TEST_OPENSSL", "openssl")
FIXTURES = WEB_ROOT / "docs" / "mqtt" / "v1" / "golden_messages.json"
PHP_RUNNER = WEB_ROOT / "scripts" / "mqtt-v1-publish-fixture.php"
SITE_KEY = "university-lab"
DEVICE_KEY = "edge-main"
COMMAND_TOPIC = f"hydrobox/v1/sites/{SITE_KEY}/devices/{DEVICE_KEY}/commands"
MESSAGE_ID = "11111111-1111-4111-8111-111111111111"


@unittest.skipUnless(ENABLED, "explicit MQTT transport harness only")
class MqttTransportHarnessTests(unittest.IsolatedAsyncioTestCase):
    async def test_web_to_broker_to_edge_with_mtls_acl_and_durable_ack(self):
        with tempfile.TemporaryDirectory(prefix="hydrobox-mqtt-v1-") as directory:
            root = Path(directory)
            material = await asyncio.to_thread(_create_test_pki, root)
            broker = MqttTestBroker(
                ca_file=material["ca"],
                certificate_file=material["server_cert"],
                key_file=material["server_key"],
                site_key=SITE_KEY,
                device_key=DEVICE_KEY,
            )
            store = SQLiteEventStore(root / "edge.sqlite3")
            session = None
            waiting = None
            try:
                broker.start()
                self.assertTrue(broker.ready.wait(2))
                store.open()
                config = EdgeConfig.from_environment(
                    {
                        "HYDROBOX_EDGE_SITE_ID": SITE_KEY,
                        "HYDROBOX_EDGE_DEVICE_ID": DEVICE_KEY,
                        "HYDROBOX_EDGE_ENVIRONMENT": "test",
                        "HYDROBOX_EDGE_STATE_DIR": str(root),
                        "HYDROBOX_EDGE_SERIAL_ADAPTER": "disabled",
                        "HYDROBOX_EDGE_MESSAGE_BUS_ADAPTER": "mqtt",
                        "HYDROBOX_EDGE_MQTT_HOST": "localhost",
                        "HYDROBOX_EDGE_MQTT_PORT": str(broker.port),
                        "HYDROBOX_EDGE_MQTT_CA_FILE": str(material["ca"]),
                        "HYDROBOX_EDGE_MQTT_CERT_FILE": str(material["edge_cert"]),
                        "HYDROBOX_EDGE_MQTT_KEY_FILE": str(material["edge_key"]),
                        "HYDROBOX_EDGE_MQTT_CONNECT_TIMEOUT_SECONDS": "5",
                        "HYDROBOX_EDGE_CENTRAL_API_ADAPTER": "disabled",
                    }
                )
                bus = PahoMqttMessageBus(config)
                session = MqttMessageBusSession(
                    bus=bus,
                    ingress=MqttIntentIngress(
                        store=store,
                        site_key=SITE_KEY,
                        device_key=DEVICE_KEY,
                    ),
                    store=store,
                )
                await session.connect()
                waiting = asyncio.create_task(session.wait_until_disconnected())
                self.assertTrue(await _wait_event(broker.edge_subscribed))

                first = await asyncio.to_thread(_publish_fixture, broker.port, material)
                self.assertTrue(await _wait_for(lambda: broker.edge_ack_count == 1))
                record = store.mqtt_message_record(MESSAGE_ID)
                self.assertIsNotNone(record)
                self.assertEqual(record["status"], "received")
                self.assertEqual(
                    hashlib.sha256(record["payload"]).hexdigest(),
                    first["payload_sha256"],
                )
                self.assertEqual(len(broker.published), 1)
                self.assertEqual(record["payload"], broker.published[0].payload)
                self.assertEqual(broker.published[0].qos, 1)
                self.assertFalse(broker.published[0].retained)

                second = await asyncio.to_thread(_publish_fixture, broker.port, material)
                self.assertEqual(second["message_id"], MESSAGE_ID)
                self.assertTrue(await _wait_for(lambda: broker.edge_ack_count == 2))
                self.assertEqual(len(broker.published), 2)
                self.assertEqual(
                    store.mqtt_message_record(MESSAGE_ID)["payload"],
                    broker.published[1].payload,
                )

                await asyncio.to_thread(_assert_acl_denial, broker.port, material)
                self.assertTrue(await _wait_event(broker.acl_denied))
                await asyncio.to_thread(_assert_topic_denial, broker.port, material)
                self.assertTrue(await _wait_event(broker.topic_denied))
                await asyncio.to_thread(_assert_client_certificate_required, broker.port, material)
                self.assertTrue(await _wait_event(broker.tls_rejected))
                self.assertEqual(broker.errors, [])
            finally:
                try:
                    if session is not None:
                        await session.close()
                    if waiting is not None:
                        await asyncio.wait_for(waiting, timeout=3)
                finally:
                    if waiting is not None and not waiting.done():
                        waiting.cancel()
                        await asyncio.gather(waiting, return_exceptions=True)
                    store.close()
                    broker.close()


async def _wait_event(event, timeout: float = 5.0) -> bool:
    return await asyncio.wait_for(asyncio.to_thread(event.wait, timeout), timeout + 1)


async def _wait_for(predicate, timeout: float = 5.0) -> bool:
    deadline = asyncio.get_running_loop().time() + timeout
    while asyncio.get_running_loop().time() < deadline:
        if predicate():
            return True
        await asyncio.sleep(0.01)
    return bool(predicate())


def _publish_fixture(port: int, material: dict[str, Path]) -> dict:
    completed = subprocess.run(
        [
            PHP,
            str(PHP_RUNNER),
            str(FIXTURES),
            "localhost",
            str(port),
            str(material["ca"]),
            str(material["web_cert"]),
            str(material["web_key"]),
            "set-state",
        ],
        cwd=WEB_ROOT,
        text=True,
        capture_output=True,
        timeout=15,
        check=False,
    )
    if completed.returncode != 0:
        raise AssertionError(
            f"Web publisher failed with exit {completed.returncode}: "
            f"{completed.stderr.strip()}"
        )
    result = json.loads(completed.stdout)
    if result.get("transport_accepted") is not True:
        raise AssertionError("Web publisher did not report transport acceptance")
    return result


def _assert_acl_denial(port: int, material: dict[str, Path]) -> None:
    connection = raw_connect(
        host="127.0.0.1",
        port=port,
        ca_file=material["ca"],
        cert_file=material["outsider_cert"],
        key_file=material["outsider_key"],
    )
    try:
        mqtt_connect(connection, "hydrobox-outsider-test")
        if mqtt_subscribe(connection, COMMAND_TOPIC) != 0x80:
            raise AssertionError("out-of-scope identity unexpectedly received topic access")
    finally:
        connection.close()


def _assert_topic_denial(port: int, material: dict[str, Path]) -> None:
    connection = raw_connect(
        host="127.0.0.1",
        port=port,
        ca_file=material["ca"],
        cert_file=material["web_cert"],
        key_file=material["web_key"],
    )
    try:
        mqtt_connect(connection, "hydrobox-web-wrong-topic")
        mqtt_publish(
            connection,
            f"hydrobox/v1/sites/{SITE_KEY}/devices/edge-other/commands",
            b"{}",
        )
        try:
            response = connection.recv(1)
        except (ConnectionError, OSError, ssl.SSLError):
            return
        if response == b"":
            return
        raise AssertionError("unauthorized topic publish was not disconnected")
    finally:
        connection.close()


def _assert_client_certificate_required(port: int, material: dict[str, Path]) -> None:
    try:
        connection = raw_connect(
            host="127.0.0.1",
            port=port,
            ca_file=material["ca"],
            cert_file=None,
            key_file=None,
        )
        mqtt_connect(connection, "hydrobox-no-certificate")
    except (ConnectionError, OSError, ssl.SSLError):
        return
    connection.close()
    raise AssertionError("TLS connection unexpectedly accepted a client without certificate")


def _create_test_pki(root: Path) -> dict[str, Path]:
    ca_key = root / "ca.key"
    ca = root / "ca.crt"
    _openssl(
        "req",
        "-x509",
        "-newkey",
        "rsa:2048",
        "-nodes",
        "-sha256",
        "-days",
        "1",
        "-subj",
        "/CN=HydroBox MQTT Test CA",
        "-keyout",
        str(ca_key),
        "-out",
        str(ca),
    )
    material: dict[str, Path] = {"ca": ca}
    _issue_certificate(root, ca, ca_key, "server", "localhost", "serverAuth", 2)
    _issue_certificate(
        root, ca, ca_key, "edge", "hydrobox-edge-test", "clientAuth", 3
    )
    _issue_certificate(
        root, ca, ca_key, "web", "hydrobox-web-test", "clientAuth", 4
    )
    _issue_certificate(
        root, ca, ca_key, "outsider", "hydrobox-outsider-test", "clientAuth", 5
    )
    for name in ("server", "edge", "web", "outsider"):
        material[f"{name}_cert"] = root / f"{name}.crt"
        material[f"{name}_key"] = root / f"{name}.key"
    return material


def _issue_certificate(
    root: Path,
    ca: Path,
    ca_key: Path,
    name: str,
    common_name: str,
    usage: str,
    serial: int,
) -> None:
    key = root / f"{name}.key"
    request = root / f"{name}.csr"
    certificate = root / f"{name}.crt"
    extension = root / f"{name}.ext"
    lines = [f"extendedKeyUsage={usage}"]
    if name == "server":
        lines.append("subjectAltName=DNS:localhost,IP:127.0.0.1")
    extension.write_text("\n".join(lines) + "\n", encoding="ascii")
    _openssl(
        "req",
        "-new",
        "-newkey",
        "rsa:2048",
        "-nodes",
        "-sha256",
        "-subj",
        f"/CN={common_name}",
        "-keyout",
        str(key),
        "-out",
        str(request),
    )
    _openssl(
        "x509",
        "-req",
        "-sha256",
        "-days",
        "1",
        "-in",
        str(request),
        "-CA",
        str(ca),
        "-CAkey",
        str(ca_key),
        "-set_serial",
        str(serial),
        "-extfile",
        str(extension),
        "-out",
        str(certificate),
    )


def _openssl(*arguments: str) -> None:
    completed = subprocess.run(
        [OPENSSL, *arguments],
        text=True,
        capture_output=True,
        timeout=15,
        check=False,
    )
    if completed.returncode != 0:
        raise AssertionError(f"OpenSSL test PKI setup failed ({completed.returncode})")


if __name__ == "__main__":
    unittest.main()
