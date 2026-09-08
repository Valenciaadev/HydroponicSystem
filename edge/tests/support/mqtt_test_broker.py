"""Small MQTT 3.1.1 TLS broker used only by the explicit WB-007 harness."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
import socket
import ssl
from threading import Event, Lock, Thread
from typing import BinaryIO


@dataclass(frozen=True)
class PublishedMessage:
    topic: str
    payload: bytes
    qos: int
    retained: bool


class MqttTestBroker:
    """Implements only CONNECT/SUBSCRIBE/PUBLISH/PUBACK/PING/DISCONNECT."""

    def __init__(
        self,
        *,
        ca_file: Path,
        certificate_file: Path,
        key_file: Path,
        site_key: str,
        device_key: str,
    ):
        self._ca_file = ca_file
        self._certificate_file = certificate_file
        self._key_file = key_file
        self._allowed_topics = (
            f"hydrobox/v1/sites/{site_key}/devices/{device_key}/commands",
            f"hydrobox/v1/sites/{site_key}/devices/{device_key}/dosing-requests",
        )
        self._listener: socket.socket | None = None
        self._accept_thread: Thread | None = None
        self._connections: list[ssl.SSLSocket] = []
        self._connection_threads: list[Thread] = []
        self._subscriber: ssl.SSLSocket | None = None
        self._subscriber_lock = Lock()
        self._state_lock = Lock()
        self._stop = Event()
        self.ready = Event()
        self.edge_subscribed = Event()
        self.edge_acknowledged = Event()
        self.tls_rejected = Event()
        self.acl_denied = Event()
        self.topic_denied = Event()
        self.published: list[PublishedMessage] = []
        self.edge_ack_count = 0
        self.errors: list[str] = []
        self.port = 0
        self._next_delivery_id = 1
        self._outstanding: set[int] = set()

    def start(self) -> None:
        context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
        context.minimum_version = ssl.TLSVersion.TLSv1_2
        context.verify_mode = ssl.CERT_REQUIRED
        context.load_verify_locations(cafile=str(self._ca_file))
        context.load_cert_chain(
            certfile=str(self._certificate_file), keyfile=str(self._key_file)
        )
        listener = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        listener.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
        listener.bind(("127.0.0.1", 0))
        listener.listen(8)
        listener.settimeout(0.2)
        self.port = int(listener.getsockname()[1])
        self._listener = listener
        self._accept_thread = Thread(
            target=self._accept_loop,
            args=(context,),
            name="mqtt-v1-test-broker",
            daemon=True,
        )
        self._accept_thread.start()
        self.ready.set()

    def close(self) -> None:
        self._stop.set()
        listener, self._listener = self._listener, None
        if listener is not None:
            try:
                listener.close()
            except OSError:
                pass
        with self._state_lock:
            connections = list(self._connections)
        for connection in connections:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            try:
                connection.close()
            except OSError:
                pass
        if self._accept_thread is not None:
            self._accept_thread.join(timeout=2)
        for thread in self._connection_threads:
            thread.join(timeout=2)

    def _accept_loop(self, context: ssl.SSLContext) -> None:
        while not self._stop.is_set():
            try:
                raw, _address = self._listener.accept() if self._listener else (None, None)
            except socket.timeout:
                continue
            except OSError:
                return
            if raw is None:
                return
            raw.settimeout(3)
            try:
                connection = context.wrap_socket(raw, server_side=True)
            except ssl.SSLError:
                self.tls_rejected.set()
                raw.close()
                continue
            with self._state_lock:
                self._connections.append(connection)
            thread = Thread(
                target=self._handle_connection,
                args=(connection,),
                name="mqtt-v1-test-client",
                daemon=True,
            )
            self._connection_threads.append(thread)
            thread.start()

    def _handle_connection(self, connection: ssl.SSLSocket) -> None:
        principal = _common_name(connection.getpeercert())
        try:
            first, body = _receive_packet(connection)
            if first >> 4 != 1:
                raise ValueError("first MQTT packet was not CONNECT")
            _parse_connect(body)
            connection.sendall(b"\x20\x02\x00\x00")
            while not self._stop.is_set():
                first, body = _receive_packet(connection)
                packet_type = first >> 4
                if packet_type == 8:
                    self._subscribe(connection, principal, body)
                elif packet_type == 3:
                    if not self._publish(connection, principal, first, body):
                        return
                elif packet_type == 4:
                    self._puback(principal, body)
                elif packet_type == 12:
                    connection.sendall(b"\xd0\x00")
                elif packet_type == 14:
                    return
                else:
                    raise ValueError(f"unsupported MQTT packet type {packet_type}")
        except (ConnectionError, OSError, socket.timeout):
            if not self._stop.is_set():
                return
        except Exception as error:
            if not self._stop.is_set():
                with self._state_lock:
                    self.errors.append(f"{type(error).__name__}: {error}")
        finally:
            with self._state_lock:
                if connection in self._connections:
                    self._connections.remove(connection)
            with self._subscriber_lock:
                if self._subscriber is connection:
                    self._subscriber = None
            try:
                connection.close()
            except OSError:
                pass

    def _subscribe(
        self, connection: ssl.SSLSocket, principal: str | None, body: bytes
    ) -> None:
        packet_id, topics = _parse_subscribe(body)
        allowed = (
            principal == "hydrobox-edge-test"
            and tuple(topic for topic, _qos in topics) == self._allowed_topics
            and all(qos == 1 for _topic, qos in topics)
        )
        grants = bytes([1] * len(topics) if allowed else [0x80] * len(topics))
        connection.sendall(_packet(0x90, packet_id.to_bytes(2, "big") + grants))
        if allowed:
            with self._subscriber_lock:
                self._subscriber = connection
            self.edge_subscribed.set()
        else:
            self.acl_denied.set()

    def _publish(
        self,
        connection: ssl.SSLSocket,
        principal: str | None,
        first: int,
        body: bytes,
    ) -> bool:
        topic, packet_id, payload = _parse_publish(first, body)
        qos = (first >> 1) & 0x03
        retained = bool(first & 0x01)
        allowed = (
            principal == "hydrobox-web-test"
            and topic in self._allowed_topics
            and qos == 1
            and not retained
            and packet_id is not None
        )
        if not allowed:
            self.topic_denied.set()
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            return False

        with self._subscriber_lock:
            subscriber = self._subscriber
            if subscriber is None:
                raise ConnectionError("authorized Edge subscriber is absent")
            delivery_id = self._next_delivery_id
            self._next_delivery_id = 1 if delivery_id == 0xFFFF else delivery_id + 1
            self._outstanding.add(delivery_id)
            subscriber.sendall(_publish_packet(topic, payload, delivery_id))
        with self._state_lock:
            self.published.append(PublishedMessage(topic, payload, qos, retained))
        connection.sendall(_packet(0x40, packet_id.to_bytes(2, "big")))
        return True

    def _puback(self, principal: str | None, body: bytes) -> None:
        if len(body) != 2:
            raise ValueError("invalid PUBACK")
        packet_id = int.from_bytes(body, "big")
        with self._subscriber_lock:
            if principal != "hydrobox-edge-test" or packet_id not in self._outstanding:
                raise ValueError("unexpected PUBACK")
            self._outstanding.remove(packet_id)
            self.edge_ack_count += 1
        self.edge_acknowledged.set()


def raw_connect(
    *, host: str, port: int, ca_file: Path, cert_file: Path | None, key_file: Path | None
) -> ssl.SSLSocket:
    context = ssl.create_default_context(ssl.Purpose.SERVER_AUTH, cafile=str(ca_file))
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    if cert_file is not None and key_file is not None:
        context.load_cert_chain(certfile=str(cert_file), keyfile=str(key_file))
    raw = socket.create_connection((host, port), timeout=3)
    connection = context.wrap_socket(raw, server_hostname="localhost")
    connection.settimeout(3)
    return connection


def mqtt_connect(connection: BinaryIO, client_id: str) -> None:
    variable = _utf8("MQTT") + b"\x04\x02\x00\x1e"
    connection.sendall(_packet(0x10, variable + _utf8(client_id)))
    first, body = _receive_packet(connection)
    if first != 0x20 or body != b"\x00\x00":
        raise AssertionError("test broker rejected MQTT CONNECT")


def mqtt_subscribe(connection: BinaryIO, topic: str, packet_id: int = 1) -> int:
    body = packet_id.to_bytes(2, "big") + _utf8(topic) + b"\x01"
    connection.sendall(_packet(0x82, body))
    first, response = _receive_packet(connection)
    if first != 0x90 or len(response) != 3:
        raise AssertionError("invalid SUBACK from test broker")
    return response[2]


def mqtt_publish(connection: BinaryIO, topic: str, payload: bytes, packet_id: int = 1) -> None:
    body = _utf8(topic) + packet_id.to_bytes(2, "big") + payload
    connection.sendall(_packet(0x32, body))


def _receive_packet(connection: BinaryIO) -> tuple[int, bytes]:
    first = _read_exact(connection, 1)[0]
    multiplier = 1
    remaining = 0
    for _ in range(4):
        encoded = _read_exact(connection, 1)[0]
        remaining += (encoded & 0x7F) * multiplier
        if encoded & 0x80 == 0:
            return first, _read_exact(connection, remaining)
        multiplier *= 128
    raise ValueError("invalid MQTT remaining length")


def _read_exact(connection: BinaryIO, size: int) -> bytes:
    chunks = bytearray()
    while len(chunks) < size:
        chunk = connection.recv(size - len(chunks))
        if not chunk:
            raise ConnectionError("MQTT connection closed")
        chunks.extend(chunk)
    return bytes(chunks)


def _parse_connect(body: bytes) -> str:
    protocol, position = _read_utf8(body, 0)
    if protocol != "MQTT" or len(body) < position + 4 or body[position] != 4:
        raise ValueError("unsupported MQTT CONNECT")
    position += 4
    client_id, _position = _read_utf8(body, position)
    if not client_id:
        raise ValueError("empty MQTT client id")
    return client_id


def _parse_subscribe(body: bytes) -> tuple[int, list[tuple[str, int]]]:
    if len(body) < 5:
        raise ValueError("invalid SUBSCRIBE")
    packet_id = int.from_bytes(body[:2], "big")
    position = 2
    topics: list[tuple[str, int]] = []
    while position < len(body):
        topic, position = _read_utf8(body, position)
        if position >= len(body):
            raise ValueError("missing subscription QoS")
        topics.append((topic, body[position]))
        position += 1
    return packet_id, topics


def _parse_publish(first: int, body: bytes) -> tuple[str, int | None, bytes]:
    topic, position = _read_utf8(body, 0)
    qos = (first >> 1) & 0x03
    packet_id = None
    if qos:
        if len(body) < position + 2:
            raise ValueError("missing PUBLISH packet id")
        packet_id = int.from_bytes(body[position : position + 2], "big")
        position += 2
    return topic, packet_id, body[position:]


def _read_utf8(body: bytes, position: int) -> tuple[str, int]:
    if len(body) < position + 2:
        raise ValueError("truncated MQTT string")
    size = int.from_bytes(body[position : position + 2], "big")
    position += 2
    end = position + size
    if end > len(body):
        raise ValueError("truncated MQTT string body")
    return body[position:end].decode("utf-8"), end


def _utf8(value: str) -> bytes:
    encoded = value.encode("utf-8")
    return len(encoded).to_bytes(2, "big") + encoded


def _packet(first: int, body: bytes) -> bytes:
    return bytes([first]) + _remaining_length(len(body)) + body


def _publish_packet(topic: str, payload: bytes, packet_id: int) -> bytes:
    return _packet(0x32, _utf8(topic) + packet_id.to_bytes(2, "big") + payload)


def _remaining_length(value: int) -> bytes:
    encoded = bytearray()
    while True:
        digit = value % 128
        value //= 128
        if value:
            digit |= 0x80
        encoded.append(digit)
        if not value:
            return bytes(encoded)


def _common_name(certificate: dict) -> str | None:
    for relative_name in certificate.get("subject", ()):  # type: ignore[union-attr]
        for key, value in relative_name:
            if key == "commonName":
                return str(value)
    return None
