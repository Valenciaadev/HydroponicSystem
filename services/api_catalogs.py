"""Site-scoped catalog GETs using the owner's shared human API session.

DTOs use logical keys only, not Core rows/IDs. Call from a worker; no Qt, DB,
cache, retry, mutation or UI wiring. The current root remains unchanged.
"""
from dataclasses import dataclass
import math
import re

from services.api_client import APIError, _expiry


CROP_KEYS = frozenset(("lettuce", "spinach", "chard", "arugula", "basil", "mustard"))
SENSOR_KEYS = frozenset(("ph", "water_temperature", "orp", "water_level",
                         "air_temperature", "air_humidity"))
ACTUATOR_KEYS = frozenset(("flora_grow_pump", "flora_micro_pump", "flora_bloom_pump",
                           "water_pump", "led_lamp", "fan"))
NUTRIENT_KEYS = frozenset(("flora_grow", "flora_micro", "flora_bloom"))


@dataclass(frozen=True)
class APICrop:
    crop_key: str
    name: str
    description: str | None
    default_cycle_days: int | None
    is_active: bool


@dataclass(frozen=True)
class APISensor:
    sensor_key: str
    name: str
    unit_symbol: str
    description: str | None
    display_order: int
    is_active: bool


@dataclass(frozen=True)
class APIActuatorState:
    desired_state: int
    reported_state: int | None
    availability_key: str
    desired_changed_at: str | None
    reported_at: str | None
    last_seen_at: str | None


@dataclass(frozen=True)
class APIActuator:
    actuator_key: str
    name: str
    actuator_type: str
    safe_state: int
    is_active: bool
    state: APIActuatorState


@dataclass(frozen=True)
class APINutrient:
    nutrient_key: str
    name: str
    dosing_actuator_key: str
    description: str | None
    is_active: bool


@dataclass(frozen=True)
class APISensorRange:
    sensor_key: str
    unit_symbol: str
    min_value: float
    max_value: float


def _record(value, required, optional=()):
    if (not isinstance(value, dict) or not set(required).issubset(value)
            or set(value) - set(required) - set(optional)):
        raise APIError("invalid_response")
    return value


def _string(value, nullable=False):
    if not isinstance(value, str) and not (nullable and value is None):
        raise APIError("invalid_response")
    return value


def _key(value, allowed=None):
    if (not isinstance(value, str) or not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,63}", value)
            or (allowed is not None and value not in allowed)):
        raise APIError("invalid_response")
    return value


def _integer(value, *, nullable=False, state=False):
    if nullable and value is None:
        return None
    if type(value) is not int or (value not in (0, 1) if state else value < 1):
        raise APIError("invalid_response")
    return value


def _active(value):
    if type(value) is not bool:
        raise APIError("invalid_response")
    return value


def _utc(value):
    if value is not None:
        _expiry(value)
    return value


def _crop(row):
    _record(row, ("crop_key", "name", "default_cycle_days", "is_active"), ("description",))
    return APICrop(_key(row["crop_key"], CROP_KEYS), _string(row["name"]),
                   _string(row.get("description"), True),
                   _integer(row["default_cycle_days"], nullable=True), _active(row["is_active"]))


def _sensor(row):
    _record(row, ("sensor_key", "name", "unit_symbol", "display_order", "is_active"),
            ("description",))
    return APISensor(_key(row["sensor_key"], SENSOR_KEYS), _string(row["name"]),
                     _string(row["unit_symbol"]), _string(row.get("description"), True),
                     _integer(row["display_order"]), _active(row["is_active"]))


def _actuator(row):
    _record(row, ("actuator_key", "name", "actuator_type", "safe_state", "is_active", "state"))
    state = _record(row["state"], ("desired_state", "reported_state", "availability_key"),
                    ("desired_changed_at", "reported_at", "last_seen_at"))
    if state["availability_key"] not in ("unknown", "online", "offline"):
        raise APIError("invalid_response")
    snapshot = APIActuatorState(_integer(state["desired_state"], state=True),
                               _integer(state["reported_state"], state=True, nullable=True),
                               state["availability_key"], _utc(state.get("desired_changed_at")),
                               _utc(state.get("reported_at")), _utc(state.get("last_seen_at")))
    return APIActuator(_key(row["actuator_key"], ACTUATOR_KEYS), _string(row["name"]),
                       _string(row["actuator_type"]), _integer(row["safe_state"], state=True),
                       _active(row["is_active"]), snapshot)


def _nutrient(row):
    _record(row, ("nutrient_key", "name", "dosing_actuator_key", "is_active"), ("description",))
    return APINutrient(_key(row["nutrient_key"], NUTRIENT_KEYS), _string(row["name"]),
                       _key(row["dosing_actuator_key"]), _string(row.get("description"), True),
                       _active(row["is_active"]))


def _range(row):
    _record(row, ("sensor_key", "unit_symbol", "min_value", "max_value"))
    low, high = row["min_value"], row["max_value"]
    if (type(low) not in (int, float) or type(high) not in (int, float)
            or not math.isfinite(low) or not math.isfinite(high) or low > high):
        raise APIError("invalid_response")
    return APISensorRange(_key(row["sensor_key"]), _string(row["unit_symbol"]), low, high)


class APICatalogs:
    def __init__(self, session):
        self.session = session

    def _read(self, resource, parser, key_field, expected_generation):
        client = self.session.api
        config = client.config
        path = "sites/" + config.site_key + "/catalogs/" + resource

        def operation(access):
            if self.session.api is not client or client.config != config:
                raise APIError("cancelled")
            rows = client._call("GET", path, bearer=access, collection=True)
            if self.session.api is not client or client.config != config:
                raise APIError("cancelled")
            try:
                if not isinstance(rows, list):
                    raise APIError("invalid_response")
                items = tuple(parser(row) for row in rows)
                if len({getattr(item, key_field) for item in items}) != len(items):
                    raise APIError("invalid_response")
                return items
            except (KeyError, TypeError, ValueError, OverflowError):
                raise APIError("invalid_response") from None

        return self.session.read(operation, scope="catalog:read",
                                 expected_generation=expected_generation)

    def crops(self, *, expected_generation=None):
        return self._read("crops", _crop, "crop_key", expected_generation)

    def sensors(self, *, expected_generation=None):
        return self._read("sensors", _sensor, "sensor_key", expected_generation)

    def actuators(self, *, expected_generation=None):
        return self._read("actuators", _actuator, "actuator_key", expected_generation)

    def nutrients(self, *, expected_generation=None):
        return self._read("nutrients", _nutrient, "nutrient_key", expected_generation)

    def sensor_ranges(self, crop_key, *, expected_generation=None):
        key = _key(crop_key, CROP_KEYS)
        return self._read("crops/" + key + "/sensor-ranges", _range, "sensor_key",
                          expected_generation)
