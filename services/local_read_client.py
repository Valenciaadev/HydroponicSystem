"""Explicit local recovery reads. No API fallback, Qt, polling or physical I/O.

Synchronous methods belong in the existing background-call owner, never in a
GUI callback. A client owns one connection/session; reconnect requires a new
explicit login. Passwords are not retained and tokens never leave this object.
"""
from dataclasses import dataclass, field, replace
from datetime import datetime
import json
import math
import os
from pathlib import Path
import re
import secrets
import socket
import stat
import struct
import sys
import threading
import time
from uuid import UUID


MAX_REQUEST = 4096
MAX_RESPONSE = 32768
SCOPES = ("sensors.read", "actuators.state.read")
CONTROL_SCOPE = 'actuators.local.control'
CAMERA_SCOPE = 'camera.local.read'
CONTROL_ACTUATORS = frozenset({'fan', 'led_lamp', 'water_pump'})
SENSOR_UNITS = {"air_humidity": "percent", "air_temperature": "degC", "orp": "mV",
                "ph": "pH", "water_level": "cm", "water_temperature": "degC"}
ACTUATORS = frozenset(("fan", "flora_bloom_pump", "flora_grow_pump",
                       "flora_micro_pump", "led_lamp", "water_pump"))
_TOKEN = re.compile(r"[0-9a-f]{64}\Z")


class LocalReadError(Exception):
    """Bounded diagnostics: never interpolate wire data, paths or exceptions."""
    def __init__(self, code="unavailable", *, retry_after_ms=None):
        messages = {
            "unsupported": "La recuperación local requiere Linux.",
            "untrusted": "No se pudo verificar el servicio local.",
            "invalid_request": "La solicitud local no es válida.",
            "invalid_response": "El servicio local respondió con datos no válidos.",
            "denied": "El acceso local no es válido o ha vencido.",
            "busy": "Hay una operación local en curso.",
            "throttled": "Espera antes de volver a intentar el acceso local.",
            "timeout": "El servicio local no respondió a tiempo.",
            "unavailable": "No se pudo conectar con el servicio local.",
            "cancelled": "El acceso local fue cerrado.",
            'blocked': 'No se admitió la orden. Espera a que se resuelva la operación pendiente.',
            'changed': 'Las políticas locales cambiaron. Vuelve a consultar la lista.',
        }
        self.code = code if code in messages else "unavailable"
        self.retry_after_ms = retry_after_ms if self.code == "throttled" else None
        super().__init__(messages[self.code])


@dataclass(frozen=True)
class LocalPrincipal:
    principal_uuid: str
    scopes: tuple[str, ...] = SCOPES


@dataclass(frozen=True)
class LocalCameraTicket:
    token: str = field(repr=False)
    site_key: str
    device_key: str


@dataclass(frozen=True)
class LocalEvidence:
    observed_at: datetime | None
    age_ms: int | None
    freshness: str
    reason: str


@dataclass(frozen=True)
class LocalSensor:
    sensor_key: str
    unit: str
    status: str | None
    value: float | int | None
    error_code: str | None
    evidence: LocalEvidence

    @property
    def is_live(self):
        return self.status == "ok" and self.evidence.freshness == "current"


@dataclass(frozen=True)
class LocalActuator:
    actuator_key: str
    reported_state: int | None
    basis: str | None
    command_uuid: str | None
    evidence: LocalEvidence


@dataclass(frozen=True)
class LocalReadSnapshot:
    generated_at: datetime
    sensors: tuple[LocalSensor, ...]
    actuators: tuple[LocalActuator, ...]
    authority: tuple = ()
    command: object | None = None


@dataclass(frozen=True)
class LocalAuthority:
    actuator_key: str
    mode: str
    remaining_ms: int | None
    clock_status: str


@dataclass(frozen=True)
class LocalCommand:
    command_uuid: str
    actuator_key: str
    requested_state: int
    status: str


class UnixReadConnection:
    """One Linux filesystem stream, mutually checked before any secret is sent."""
    def __init__(self, path, server_uid, timeout):
        self._socket = None
        if sys.platform != "linux" or not hasattr(socket, "SO_PEERCRED"):
            raise LocalReadError("unsupported")
        try:
            path = Path(path)
            if (type(server_uid) is not int or not 0 <= server_uid <= 0xFFFFFFFF
                    or not path.is_absolute() or ".." in path.parts
                    or "\0" in str(path) or len(os.fsencode(path)) >= 108):
                raise LocalReadError("untrusted")
            before = self._endpoint(path, server_uid)
            connection = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
            self._socket = connection
            connection.settimeout(timeout)
            connection.connect(str(path))
            pid, uid, _ = struct.unpack("3i", connection.getsockopt(
                socket.SOL_SOCKET, socket.SO_PEERCRED, 12))
            after = self._endpoint(path, server_uid)
            if pid <= 0 or uid != server_uid or before != after:
                raise LocalReadError("untrusted")
        except LocalReadError:
            self.close()
            raise
        except (OSError, ValueError, TypeError):
            self.close()
            raise LocalReadError("untrusted") from None

    @staticmethod
    def _endpoint(path, uid):
        parent = path.parent.lstat()
        if (not stat.S_ISDIR(parent.st_mode) or parent.st_uid != uid
                or parent.st_mode & 0o027):
            raise LocalReadError("untrusted")
        for ancestor in path.parent.parents:
            details = ancestor.lstat()
            sticky_root = details.st_uid == 0 and details.st_mode & stat.S_ISVTX
            if (not stat.S_ISDIR(details.st_mode) or details.st_uid not in (0, uid)
                    or (details.st_mode & 0o022 and not sticky_root)):
                raise LocalReadError("untrusted")
        details = path.lstat()
        if (not stat.S_ISSOCK(details.st_mode) or details.st_uid != uid
                or details.st_gid != parent.st_gid or stat.S_IMODE(details.st_mode) != 0o660):
            raise LocalReadError("untrusted")
        return details.st_dev, details.st_ino

    def exchange(self, wire, timeout):
        """One total deadline; a trickling peer cannot renew it on each recv."""
        connection = self._socket
        deadline = time.monotonic() + timeout

        def remaining():
            left = deadline - time.monotonic()
            if left <= 0:
                raise LocalReadError("timeout")
            connection.settimeout(left)

        try:
            remaining()
            connection.sendall(wire)
            result = bytearray()
            while True:
                remaining()
                chunk = connection.recv(min(4096, MAX_RESPONSE + 1 - len(result)))
                if not chunk:
                    raise LocalReadError("unavailable")
                result.extend(chunk)
                if len(result) > MAX_RESPONSE:
                    raise LocalReadError("invalid_response")
                if b"\n" in chunk:
                    if not result.endswith(b"\n") or result.count(b"\n") != 1:
                        raise LocalReadError("invalid_response")
                    return bytes(result)
        except socket.timeout:
            raise LocalReadError("timeout") from None
        except (OSError, AttributeError):
            raise LocalReadError("unavailable") from None

    def close(self):
        connection, self._socket = self._socket, None
        if connection is not None:
            try:
                connection.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass
            connection.close()


class LocalReadClient:
    VERSION = 1
    def __init__(self, path, server_uid, *, timeout=5.0, connector=UnixReadConnection):
        if type(timeout) not in (int, float) or not math.isfinite(timeout) or not 0 < timeout <= 5:
            raise ValueError("local read timeout must be positive and at most five seconds")
        self._path, self._uid, self._timeout = path, server_uid, timeout
        self._connector = connector  # Test port, never selected by remote data/config.
        self._operation = threading.Lock()
        self._state = threading.Lock()
        self._closed = False
        self._connection = self._token = None
        self._scopes = ()

    def login(self, password):
        if not self._operation.acquire(blocking=False):
            raise LocalReadError("busy")
        connection = None
        try:
            with self._state:
                if self._closed:
                    raise LocalReadError("cancelled")
                if self._connection is not None:
                    raise LocalReadError("invalid_request")
            # Do not trim, retain, print or hash the human password in Desktop.
            if type(password) is not str or not 15 <= len(password) <= 128 or len(password.encode("utf-8")) > 512:
                raise LocalReadError("invalid_request")
            connection = self._connector(self._path, self._uid, self._timeout)
            with self._state:
                if self._closed:
                    raise LocalReadError("cancelled")
                self._connection = connection
            data = self._request(connection, "login", password=password)
            _fields(data, {"token", "principal_uuid", "scopes"})
            if (type(data["token"]) is not str or not _TOKEN.fullmatch(data["token"])
                    or not _uuid(data["principal_uuid"]) or not self._valid_scopes(data['scopes'])):
                raise LocalReadError("invalid_response")
            with self._state:
                if self._closed:
                    raise LocalReadError("cancelled")
                self._token = data["token"]
                self._scopes = tuple(data['scopes'])
            return LocalPrincipal(data["principal_uuid"], tuple(data['scopes']))
        except UnicodeError:
            self.close()
            raise LocalReadError("invalid_request") from None
        except Exception:
            self.close()
            raise
        finally:
            password = None
            if connection is not None and self._closed:
                connection.close()
            self._operation.release()

    def snapshot(self):
        return self._authenticated("snapshot")

    def _valid_scopes(self, scopes):
        return scopes == list(SCOPES)

    def _parse_snapshot(self, data):
        return _snapshot(data)

    def logout(self):
        return self._authenticated("logout")

    def _authenticated(self, operation):
        if not self._operation.acquire(blocking=False):
            raise LocalReadError("busy")
        try:
            with self._state:
                if self._closed:
                    raise LocalReadError("cancelled")
                connection, token = self._connection, self._token
            if connection is None or token is None:
                raise LocalReadError("denied")
            data = self._request(connection, operation, token=token)
            if operation == "logout":
                _fields(data, set())
                self.close()
                return None
            result = self._parse_snapshot(data)
            with self._state:
                if self._closed:
                    raise LocalReadError("cancelled")
            return result
        except Exception:
            self.close()
            raise
        finally:
            self._operation.release()

    def _request(self, connection, operation, **fields):
        correlation = secrets.token_hex(16)
        wire = (json.dumps({"v": self.VERSION, "id": correlation, "op": operation, **fields},
                           ensure_ascii=True, allow_nan=False, separators=(",", ":")) + "\n").encode("ascii")
        if len(wire) > MAX_REQUEST:
            raise LocalReadError("invalid_request")
        try:
            raw = connection.exchange(wire, self._timeout)
        finally:
            fields.clear()
            wire = None
        try:
            if type(raw) is not bytes or not 1 <= len(raw) <= MAX_RESPONSE or not raw.endswith(b"\n"):
                raise LocalReadError("invalid_response")
            response = json.loads(raw.decode("utf-8"), object_pairs_hook=_unique,
                                  parse_constant=_invalid)
            if (type(response) is not dict or type(response.get("v")) is not int
                    or response["v"] != self.VERSION or response.get("id") != correlation
                    or type(response.get("ok")) is not bool):
                raise LocalReadError("invalid_response")
            if response["ok"]:
                _fields(response, {"v", "id", "ok", "data"})
                return response["data"]
            _fields(response, {"v", "id", "ok", "error"})
            error = response["error"]
            _fields(error, {"code", "retry_after_ms"} if type(error) is dict and error.get("code") == "throttled" else {"code"})
            if error["code"] not in (("invalid_request", "denied", "busy", "throttled", "unavailable", "timeout")
                                      + (('blocked',) if self.VERSION in (2, 3, 4) else ())
                                      + (('changed',) if self.VERSION == 4 else ())):
                raise LocalReadError("invalid_response")
            retry = error.get("retry_after_ms")
            if error["code"] == "throttled" and (type(retry) is not int or not 0 <= retry <= 30000):
                raise LocalReadError("invalid_response")
            raise LocalReadError(error["code"], retry_after_ms=retry)
        except (ValueError, UnicodeError, TypeError, RecursionError):
            raise LocalReadError("invalid_response") from None

    def close(self):
        # May be called while a worker is blocked. Never wait for its slot or
        # send logout/control from the GUI thread; EOF retires only this channel.
        with self._state:
            self._closed = True
            connection, self._connection, self._token = self._connection, None, None
            self._scopes = ()
        if connection is not None:
            connection.close()


class LocalControlClient(LocalReadClient):
    VERSION = 2

    def _valid_scopes(self, scopes):
        return scopes in (list(SCOPES), [*SCOPES, CONTROL_SCOPE])

    def _parse_snapshot(self, data):
        _fields(data, {'generated_at', 'sensors', 'actuators', 'control'})
        snapshot = _snapshot({key: value for key, value in data.items() if key != 'control'})
        control = data['control']
        if control is None:
            return snapshot
        _fields(control, {'authority', 'command'})
        if type(control['authority']) is not list or len(control['authority']) != 3:
            _invalid()
        authority = []
        for value in control['authority']:
            _fields(value, {'actuator_key', 'mode', 'remaining_ms', 'clock_status'})
            key, mode, remaining, status = (value[k] for k in ('actuator_key', 'mode', 'remaining_ms', 'clock_status'))
            if (type(key) is not str or key not in CONTROL_ACTUATORS or mode not in ('local', 'automatic')
                    or (remaining is not None and (type(remaining) is not int or not 0 <= remaining <= 300000))
                    or (mode == 'automatic' and (remaining != 0 or status != 'not_required'))
                    or (mode == 'local' and not ((remaining is None and status == 'unavailable')
                                               or (remaining is not None and status == 'verified')))):
                _invalid()
            authority.append(LocalAuthority(key, mode, remaining, status))
        if len({a.actuator_key for a in authority}) != 3:
            _invalid()
        return replace(snapshot, authority=tuple(authority), command=_command(control['command']))

    def set_state(self, command_uuid, actuator_key, state):
        if (not _uuid(command_uuid) or type(actuator_key) is not str or actuator_key not in CONTROL_ACTUATORS
                or type(state) is not int or state not in (0, 1)):
            raise LocalReadError('invalid_request')
        return self._control('set_state', command_uuid=command_uuid, actuator_key=actuator_key, state=state)

    def command_status(self, command_uuid):
        if not _uuid(command_uuid):
            raise LocalReadError('invalid_request')
        return self._control('command_status', command_uuid=command_uuid)

    def _control(self, operation, **fields):
        if not self._operation.acquire(blocking=False):
            raise LocalReadError('busy')
        try:
            with self._state:
                if self._closed:
                    raise LocalReadError('cancelled')
                connection, token = self._connection, self._token
                if CONTROL_SCOPE not in self._scopes:
                    raise LocalReadError('blocked')
            if connection is None or token is None:
                raise LocalReadError('denied')
            data = self._request(connection, operation, token=token, **fields)
            _fields(data, {'command'})
            result = _command(data['command'])
            if operation == 'set_state' and (result is None or result.command_uuid != fields['command_uuid']
                    or result.actuator_key != fields['actuator_key'] or result.requested_state != fields['state']):
                _invalid()
            if result is not None and result.command_uuid != fields['command_uuid']:
                _invalid()
            return result
        except LocalReadError as error:
            if error.code not in ('blocked', 'busy'):
                self.close()
            raise
        except Exception:
            self.close()
            raise
        finally:
            self._operation.release()


class LocalCameraControlClient(LocalControlClient):
    """Explicit v3 only; original login/channel plus separate media tickets.

    Clients1/2 are unchanged. No downgrade, retained password or second login.
    Selecting this class alone does not open a camera or activate a UI feature.
    """
    VERSION = 3

    def _valid_scopes(self, scopes):
        return scopes in ([*SCOPES, CAMERA_SCOPE], [*SCOPES, CONTROL_SCOPE, CAMERA_SCOPE])

    def camera_ticket(self):
        if not self._operation.acquire(blocking=False):
            raise LocalReadError('busy')
        try:
            with self._state:
                if self._closed:
                    raise LocalReadError('cancelled')
                connection, token = self._connection, self._token
                if CAMERA_SCOPE not in self._scopes or connection is None or token is None:
                    raise LocalReadError('denied')
            data = self._request(connection, 'camera_ticket', token=token)
            _fields(data, {'ticket', 'scope', 'site_key', 'device_key', 'valid_for_ms'})
            if (type(data['ticket']) is not str or re.fullmatch(r'lcam-ticket-1\.[0-9a-f]{64}', data['ticket']) is None
                    or data['scope'] != CAMERA_SCOPE or type(data['valid_for_ms']) is not int
                    or not 1 <= data['valid_for_ms'] <= 5000
                    or any(type(data[k]) is not str or not re.fullmatch(r'[a-z][a-z0-9_-]{2,63}', data[k])
                           for k in ('site_key', 'device_key'))):
                _invalid()
            with self._state:
                if self._closed:
                    raise LocalReadError('cancelled')
            return LocalCameraTicket(data['ticket'], data['site_key'], data['device_key'])
        except LocalReadError as error:
            if error.code != 'busy':
                self.close()
            raise
        except Exception:
            self.close()
            raise
        finally:
            self._operation.release()


def _command(value):
    if value is None:
        return None
    _fields(value, {'command_uuid', 'actuator_key', 'requested_state', 'status'})
    if (not _uuid(value['command_uuid']) or type(value['actuator_key']) is not str
            or value['actuator_key'] not in CONTROL_ACTUATORS
            or type(value['requested_state']) is not int or value['requested_state'] not in (0, 1)
            or type(value['status']) is not str or value['status'] not in ('received', 'accepted', 'completed', 'failed', 'expired')):
        _invalid()
    return LocalCommand(**value)


def _invalid(_=None):
    raise LocalReadError("invalid_response")


def _unique(pairs):
    result = {}
    for key, value in pairs:
        if key in result:
            _invalid()
        result[key] = value
    return result


def _fields(value, keys):
    if type(value) is not dict or set(value) != keys:
        _invalid()


def _uuid(value):
    try:
        return type(value) is str and str(UUID(value)) == value and UUID(value).version in (1, 2, 3, 4, 5)
    except ValueError:
        return False


def _date(value):
    if type(value) is not str or not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d\.\d{3}Z", value):
        _invalid()
    try:
        return datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        _invalid()


def _evidence(value):
    _fields(value, {"observed_at", "age_ms", "freshness", "reason"})
    observed = _date(value["observed_at"]) if value["observed_at"] is not None else None
    age, freshness, reason = value["age_ms"], value["freshness"], value["reason"]
    if ((age is not None and (type(age) is not int or age < 0))
            or freshness not in ("absent", "unverified", "stale", "current")
            or type(reason) is not str or not re.fullmatch(r"[a-z_]{1,64}", reason)
            or (freshness in ("current", "stale") and (observed is None or age is None))
            or (freshness == "absent" and (observed is not None or age is not None))):
        _invalid()
    return LocalEvidence(observed, age, freshness, reason)


def _snapshot(data):
    _fields(data, {"generated_at", "sensors", "actuators"})
    generated = _date(data["generated_at"])
    sensors, actuators = [], []
    for field in ("sensors", "actuators"):
        if type(data[field]) is not list or len(data[field]) != 6:
            _invalid()
    for item in data["sensors"]:
        _fields(item, {"sensor_key", "unit", "status", "value", "error_code", "evidence"})
        key, value, status, error = item["sensor_key"], item["value"], item["status"], item["error_code"]
        if type(key) is not str or key not in SENSOR_UNITS or item["unit"] != SENSOR_UNITS[key]:
            _invalid()
        if status == "ok":
            try:
                valid = type(value) in (int, float) and math.isfinite(value) and error is None
            except OverflowError:
                valid = False
        elif status in ("missing", "error"):
            try:
                valid = value is None and type(error) is str and 1 <= len(error.encode("utf-8")) <= 1024
            except UnicodeError:
                valid = False
        else:
            valid = status is None and value is None and error is None
        evidence = _evidence(item["evidence"])
        if not valid or (status is None and evidence.freshness == "current"):
            _invalid()
        sensors.append(LocalSensor(key, item["unit"], status, value, error, evidence))
    for item in data["actuators"]:
        _fields(item, {"actuator_key", "reported_state", "basis", "command_uuid", "evidence"})
        key, state, basis, command = (item[k] for k in ("actuator_key", "reported_state", "basis", "command_uuid"))
        evidence = _evidence(item["evidence"])
        if (type(key) is not str or key not in ACTUATORS
                or (command is not None and not _uuid(command))
                or (state is not None and (type(state) is not int or state not in (0, 1)))
                or (state is not None and basis not in ("output_applied", "feedback_verified", "safe_state_applied"))
                or (state is None and (basis is not None or command is not None or evidence.freshness == "current"))):
            _invalid()
        actuators.append(LocalActuator(key, state, basis, command, evidence))
    if len({s.sensor_key for s in sensors}) != 6 or len({a.actuator_key for a in actuators}) != 6:
        _invalid()
    if any(item.evidence.freshness == "current" and item.evidence.observed_at > generated
           for item in (*sensors, *actuators)):
        _invalid()
    return LocalReadSnapshot(generated, tuple(sensors), tuple(actuators))
