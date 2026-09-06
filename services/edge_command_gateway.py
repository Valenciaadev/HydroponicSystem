from collections.abc import Mapping
from copy import deepcopy
from typing import Callable, Protocol
from uuid import RFC_4122, UUID


class EdgeCommandGateway(Protocol):
    """Desktop boundary for commands and Edge-originated UI events."""

    def start(self) -> None: ...

    def is_available(self) -> bool: ...

    def submit_command(self, command: Mapping) -> bool: ...

    def subscribe_telemetry(self, callback: Callable) -> Callable: ...

    def subscribe_measurement_saved(self, callback: Callable) -> Callable: ...

    def close(self) -> None: ...


class DisabledEdgeCommandGateway:
    """Fail-closed placeholder until a production transport is configured."""

    def start(self):
        return None

    def is_available(self):
        return False

    def submit_command(self, command):
        del command
        return False

    def subscribe_telemetry(self, callback):
        del callback
        return _noop

    def subscribe_measurement_saved(self, callback):
        del callback
        return _noop

    def close(self):
        return None


class SimulatedEdgeCommandGateway:
    """DEV-only ingress fake; acceptance is not Arduino ACK or reported state."""

    def __init__(self, *, accepting=True):
        self._accepting = bool(accepting)
        self._running = False
        self.submitted_commands = []
        self._telemetry_subscribers = []
        self._measurement_saved_subscribers = []

    def start(self):
        self._running = True

    def is_available(self):
        return self._running

    def submit_command(self, command):
        if not self._running or not self._accepting:
            return False
        normalized = _validate_command(command)
        self.submitted_commands.append(deepcopy(normalized))
        return True

    def subscribe_telemetry(self, callback):
        return self._subscribe(self._telemetry_subscribers, callback)

    def subscribe_measurement_saved(self, callback):
        return self._subscribe(self._measurement_saved_subscribers, callback)

    def publish_telemetry(self, payload):
        self._publish(self._telemetry_subscribers, payload)

    def publish_measurement_saved(self, payload):
        self._publish(self._measurement_saved_subscribers, payload)

    @staticmethod
    def _subscribe(subscribers, callback):
        if not callable(callback):
            raise TypeError("El subscriber Edge debe ser callable.")
        subscribers.append(callback)

        def unsubscribe():
            try:
                subscribers.remove(callback)
            except ValueError:
                pass

        return unsubscribe

    def _publish(self, subscribers, payload):
        if not self._running:
            raise RuntimeError("El gateway Edge simulado no está iniciado.")
        if not isinstance(payload, Mapping):
            raise ValueError("El evento Edge debe ser un mapping.")
        for callback in tuple(subscribers):
            callback(deepcopy(dict(payload)))

    def close(self):
        self._running = False


def _noop():
    return None


def _validate_command(command):
    if not isinstance(command, Mapping):
        raise ValueError("El comando Edge debe ser un mapping.")
    command_uuid = str(command.get("command_uuid") or "")
    try:
        parsed_uuid = UUID(command_uuid)
    except (ValueError, TypeError, AttributeError) as error:
        raise ValueError("command_uuid no es válido.") from error
    if (
        str(parsed_uuid) != command_uuid
        or parsed_uuid.variant != RFC_4122
        or parsed_uuid.version not in {1, 2, 3, 4, 5}
    ):
        raise ValueError("command_uuid no es canónico RFC 4122.")

    actuator_key = str(command.get("actuator_key") or "").strip()
    if not actuator_key:
        raise ValueError("actuator_key es obligatorio.")
    operation = str(command.get("command_key") or "")
    if operation == "set_state":
        target_state = command.get("target_state")
        if type(target_state) is not int or target_state not in (0, 1) or command.get("duration_ms") is not None:
            raise ValueError("set_state requiere target_state únicamente.")
    elif operation == "run_for":
        duration_ms = command.get("duration_ms")
        if type(duration_ms) is not int or duration_ms <= 0 or command.get("target_state") is not None:
            raise ValueError("run_for requiere duration_ms positivo únicamente.")
    else:
        raise ValueError("command_key no está soportado por Edge.")
    return dict(command)
