"""Worker read sources for monitoring/actuator views during migration B.

One shared human session, logical keys and immutable snapshots. No Qt/DB,
polling/cache, mutations or fallback. Views accept this
source explicitly and reuse their timers; Main has not yet switched to API.
"""
from dataclasses import dataclass

from services.api_catalogs import APICatalogs, APICrop, APISensor
from services.api_client import APIError, APIPrincipal
from services.api_monitoring import APICycle, APIMonitoring, APITelemetrySummary
from services.api_history import read_api_history


@dataclass(frozen=True)
class APIRangeCard:
    sensor: APISensor
    minimum: float | None
    maximum: float | None


@dataclass(frozen=True)
class APICropCard:
    crop: APICrop
    selected: bool
    ranges: tuple


@dataclass(frozen=True)
class APICropsSnapshot:
    cards: tuple
    active_cycle: APICycle | None


@dataclass(frozen=True)
class APISensorsSnapshot:
    sensors: tuple
    telemetry: APITelemetrySummary


@dataclass(frozen=True)
class APIHomeSnapshot:
    active_cycle: APICycle | None
    crop: APICrop | None
    ranges: tuple
    telemetry: APITelemetrySummary


def _range_cards(sensors, ranges):
    by_key = {item.sensor_key: item for item in ranges}
    return tuple(APIRangeCard(sensor,
                              by_key[sensor.sensor_key].min_value if sensor.sensor_key in by_key else None,
                              by_key[sensor.sensor_key].max_value if sensor.sensor_key in by_key else None)
                 for sensor in sensors)


class APIMonitoringSource:
    def __init__(self, session):
        self.session = session
        self._client, self._config = session.api, session.api.config
        self._catalogs, self._monitoring = APICatalogs(session), APIMonitoring(session)

    def context(self):
        """Capture on Qt before queuing; compare again before presenting."""
        generation = self.session.generation
        self._check(generation)
        principal = self.session.principal
        if not isinstance(principal, APIPrincipal):
            raise APIError("unauthorized")
        return generation, principal.principal_uuid, self._client, self._config

    def sensor_info(self, sensor_key, *, expected_generation):
        sensors = self._get(self._catalogs.sensors, expected_generation)
        return next((item for item in sensors if item.sensor_key == sensor_key), None)

    def actuators(self, *, expected_generation):
        items = self._get(self._catalogs.actuators, expected_generation)
        return tuple(item for item in items if item.is_active)

    def actuator_info(self, actuator_key, *, expected_generation):
        items = self._get(self._catalogs.actuators, expected_generation)
        return next((item for item in items if item.actuator_key == actuator_key), None)

    def nutrient_for_actuator(self, actuator_key, *, expected_generation):
        actuator = self.actuator_info(actuator_key, expected_generation=expected_generation)
        if actuator is None or not actuator.is_active or actuator.actuator_type != 'dosing_pump':
            return None
        nutrients = self._get(self._catalogs.nutrients, expected_generation)
        matches = tuple(item for item in nutrients if item.is_active and item.dosing_actuator_key == actuator_key)
        if len(matches) > 1:
            raise APIError('invalid_response')  # Never guess which nutrient a pump supplies.
        return matches[0] if matches else None

    def _check(self, generation):
        if (generation != self.session.generation or self.session.api is not self._client
                or self._client.config != self._config):
            raise APIError("cancelled")

    def _sensors(self, generation):
        sensors = self._get(self._catalogs.sensors, generation)
        return tuple(sorted((sensor for sensor in sensors if sensor.is_active),
                            key=lambda sensor: (sensor.display_order, sensor.sensor_key)))

    def _get(self, operation, generation, *args):
        self._check(generation)
        value = operation(*args, expected_generation=generation)
        self._check(generation)
        return value

    def sensors(self, *, expected_generation):
        self._check(expected_generation)
        sensors = self._sensors(expected_generation)
        telemetry = self._get(self._monitoring.summary, expected_generation)
        return APISensorsSnapshot(sensors, telemetry)

    def history(self, filter_name, *, expected_generation, now=None, cancelled=None):
        self._check(expected_generation)
        snapshot = read_api_history(self._monitoring, filter_name,
                                    expected_generation=expected_generation,
                                    now=now, cancelled=cancelled)
        self._check(expected_generation)
        return snapshot

    def crops(self, *, expected_generation):
        self._check(expected_generation)
        crops = self._get(self._catalogs.crops, expected_generation)
        sensors = self._sensors(expected_generation)
        cycle = self._get(self._monitoring.active_cycle, expected_generation)
        cards = []
        for crop in crops:
            if not crop.is_active:
                continue
            ranges = self._get(self._catalogs.sensor_ranges, expected_generation, crop.crop_key)
            cards.append(APICropCard(crop, cycle is not None and cycle.crop_key == crop.crop_key,
                                     _range_cards(sensors, ranges)))
        self._check(expected_generation)
        return APICropsSnapshot(tuple(cards), cycle)

    def home(self, *, expected_generation):
        self._check(expected_generation)
        crops = self._get(self._catalogs.crops, expected_generation)
        sensors = self._sensors(expected_generation)
        cycle = self._get(self._monitoring.active_cycle, expected_generation)
        crop = next((item for item in crops if cycle is not None and item.crop_key == cycle.crop_key), None)
        # The active cycle remains evidence even if its catalog entry was
        # concurrently removed/disabled. Do not invent a different selection.
        ranges = () if crop is None else self._get(
            self._catalogs.sensor_ranges, expected_generation, crop.crop_key)
        telemetry = self._get(self._monitoring.summary, expected_generation)
        return APIHomeSnapshot(cycle, crop, _range_cards(sensors, ranges), telemetry)
