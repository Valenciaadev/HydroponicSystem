"""Monitoring projection/read-source contracts, synthetic API only; no DB/Qt."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, asdict, replace
from datetime import datetime, timezone
import json
from pathlib import Path
import unittest
from unittest.mock import Mock
from urllib.parse import urlsplit

from services.api_catalogs import SENSOR_KEYS
from services.api_client import APIClient, APIError, HTTPSJSONTransport
from services.api_monitoring import APIMonitoring
from services.api_monitoring_source import APIMonitoringSource
from services.api_session import APIHumanSession
from services.operational_status import OperationalStatusService
from tests.test_api_catalogs import CONFIG, CROP, SENSOR, RANGE, ACTUATOR, CatalogResponse
from tests.test_api_monitoring import CYCLE, MEASUREMENT, STAMP, page
from tests.test_camera_api import KEY_UUID, PRINCIPAL_DATA, TOKEN_DATA


SUMMARY = {
    "latest": [{"sensor_key": "ph", "event_uuid": MEASUREMENT["event_uuid"],
                "captured_at": STAMP, "value": 0}],
    "averages": [{"sensor_key": key, "value": 0 if key == "ph" else None,
                  "sample_count": 7 if key == "ph" else 0} for key in sorted(SENSOR_KEYS)],
    "recent": [MEASUREMENT],
}


class MonitoringSourceTests(unittest.TestCase):
    def setUp(self):
        self.transport = Mock()
        self.identity = {**PRINCIPAL_DATA, "scopes": ["profile:read", "catalog:read", "cycle:read", "telemetry:read"]}
        self.data = {"catalogs/crops": [deepcopy(CROP)], "catalogs/sensors": [deepcopy(SENSOR)],
                     "catalogs/crops/lettuce/sensor-ranges": [deepcopy(RANGE)],
                     "cycles": page([deepcopy(CYCLE)]), "telemetry/summary": deepcopy(SUMMARY)}
        self.client = APIClient(CONFIG, self.transport)
        self.session = APIHumanSession(self.client, lambda: 1000)
        self.transport.request.side_effect = self.reply
        self.session.sign_in("api@example.invalid", "synthetic-password")
        self.transport.request.reset_mock()
        self.source = APIMonitoringSource(self.session)

    def reply(self, method, url, **kwargs):
        if url.endswith('/auth/token'):
            return TOKEN_DATA
        if url.endswith('/me'):
            return self.identity
        if url.endswith('/auth/logout'):
            return None
        self.assertEqual(method, "GET")
        self.assertEqual(urlsplit(url).netloc, "api.example.invalid")
        prefix = CONFIG.base_url + '/sites/university-lab/'
        self.assertTrue(url.startswith(prefix))
        return self.data[url[len(prefix):]]

    def read(self, name):
        return getattr(self.source, name)(expected_generation=self.session.generation)

    def resource_calls(self):
        return [call for call in self.transport.request.call_args_list if '/sites/' in call.args[1]]

    def test_all_three_sources_use_the_same_identity_and_only_gets(self):
        for name, count in (("sensors", 2), ("home", 5), ("crops", 4)):
            self.transport.request.reset_mock()
            self.read(name)
            calls = self.resource_calls()
            self.assertEqual(len(calls), count)
            self.assertTrue(all(call.args[0] == "GET" and call.kwargs['bearer'] == TOKEN_DATA['access_token'] for call in calls))
            self.assertFalse(any('/auth/token' in call.args[1] for call in self.transport.request.call_args_list))

    def test_actuator_source_filters_inactive_without_losing_unconfirmed_or_zero(self):
        self.data['catalogs/actuators'] = [deepcopy(ACTUATOR),
            {**deepcopy(ACTUATOR), 'actuator_key': 'fan', 'is_active': False}]
        result = self.read('actuators')
        self.assertEqual([item.actuator_key for item in result], ['water_pump'])
        self.assertIsNone(result[0].state.reported_state)
        self.assertEqual(result[0].safe_state, 0)
        detail = self.source.actuator_info('fan', expected_generation=self.session.generation)
        self.assertFalse(detail.is_active)
        self.assertFalse(hasattr(detail, 'actuator_id'))
        self.assertIsNone(self.source.actuator_info('led_lamp', expected_generation=self.session.generation))

    def test_actuator_source_context_change_rejects_before_network(self):
        self.data['catalogs/actuators'] = [deepcopy(ACTUATOR)]
        generation = self.session.generation
        self.session.invalidate()
        self.transport.request.reset_mock()
        for operation in (lambda: self.source.actuators(expected_generation=generation),
                          lambda: self.source.actuator_info('water_pump', expected_generation=generation)):
            with self.assertRaises(APIError):
                operation()
        self.transport.request.assert_not_called()

    def test_sensor_source_keeps_zero_and_individual_capture_time(self):
        result = self.read('sensors')
        reading = result.telemetry.latest[0]
        self.assertEqual(reading.value, 0)
        self.assertEqual(reading.captured_at, STAMP)
        status = OperationalStatusService(now_utc=lambda: datetime(2026, 9, 7, tzinfo=timezone.utc))
        self.assertEqual(status.telemetry(asdict(reading)).key, 'stale')
        self.assertIsNone(next(value for value in result.telemetry.averages if value.sensor_key == 'orp').value)

    def test_home_ranges_and_crops_selection_use_logical_keys_without_core_ids(self):
        home, crops = self.read('home'), self.read('crops')
        self.assertEqual(home.crop.crop_key, 'lettuce')
        self.assertEqual(home.active_cycle.cycle_uuid, KEY_UUID)
        self.assertEqual((home.ranges[0].minimum, home.ranges[0].maximum), (5.5, 6.5))
        self.assertTrue(crops.cards[0].selected)
        self.assertNotIn('crop_id', repr(home))
        self.assertNotIn('sensor_id', repr(crops))

    def test_missing_ranges_are_none_not_zero(self):
        self.data['catalogs/crops/lettuce/sensor-ranges'] = []
        for result in (self.read('home').ranges, self.read('crops').cards[0].ranges):
            self.assertIsNone(result[0].minimum)
            self.assertIsNone(result[0].maximum)
        self.data['catalogs/crops/lettuce/sensor-ranges'] = [{**RANGE, 'min_value': 0, 'max_value': 0}]
        self.assertEqual(self.read('home').ranges[0].minimum, 0)

    def test_disabled_catalog_items_are_not_selectable_and_sensors_keep_display_order(self):
        self.data['catalogs/crops'].append({**CROP, 'crop_key': 'spinach', 'is_active': False})
        self.data['catalogs/sensors'] = [
            {**SENSOR, 'sensor_key': 'orp', 'display_order': 3},
            {**SENSOR, 'is_active': False},
            {**SENSOR, 'sensor_key': 'water_level', 'display_order': 2}]
        result = self.read('crops')
        self.assertEqual(len(result.cards), 1)
        self.assertEqual([card.sensor.sensor_key for card in result.cards[0].ranges], ['water_level', 'orp'])

    def test_no_active_cycle_does_not_invent_a_crop_or_hide_site_telemetry(self):
        self.data['cycles'] = page([])
        home, crops = self.read('home'), self.read('crops')
        self.assertIsNone(home.active_cycle)
        self.assertIsNone(home.crop)
        self.assertIsNone(home.ranges[0].minimum)
        self.assertEqual(home.telemetry.latest[0].value, 0)
        self.assertFalse(any(card.selected for card in crops.cards))

    def test_concurrent_catalog_absence_does_not_invent_a_different_active_cycle(self):
        self.data['catalogs/crops'] = []
        result = self.read('home')
        self.assertIsNone(result.crop)
        self.assertEqual(result.active_cycle.crop_key, 'lettuce')
        self.assertFalse(any('sensor-ranges' in call.args[1] for call in self.resource_calls()))

    def test_returned_snapshots_are_immutable_and_not_backed_by_mutable_responses(self):
        result = self.read('home')
        self.data['telemetry/summary']['latest'][0]['value'] = 9
        self.assertEqual(result.telemetry.latest[0].value, 0)
        for item, field in ((result, 'crop'), (result.ranges[0], 'minimum'), (result.telemetry, 'latest')):
            with self.subTest(field=field), self.assertRaises(FrozenInstanceError):
                setattr(item, field, None)

    def test_generation_must_be_captured_before_queue_and_stale_work_never_reads(self):
        generation = self.session.generation
        self.session.invalidate()
        for name in ('home', 'sensors', 'crops'):
            with self.subTest(name=name), self.assertRaises(APIError) as caught:
                getattr(self.source, name)(expected_generation=generation)
            self.assertEqual(caught.exception.code, 'cancelled')
        self.transport.request.assert_not_called()

    def test_replaced_client_or_configuration_rejects_source_before_network(self):
        self.client.config = replace(CONFIG, site_key='other')
        with self.assertRaises(APIError):
            self.read('home')
        self.client.config = CONFIG
        self.session.api = APIClient(CONFIG, self.transport)
        with self.assertRaises(APIError):
            self.read('sensors')
        self.transport.request.assert_not_called()

    def test_logout_between_subreads_discards_entire_snapshot(self):
        original = self.reply
        def reply(method, url, **kwargs):
            result = original(method, url, **kwargs)
            if url.endswith('/catalogs/sensors'):
                self.session.invalidate()
            return result
        self.transport.request.side_effect = reply
        with self.assertRaises(APIError) as caught:
            self.read('home')
        self.assertEqual(caught.exception.code, 'cancelled')
        self.assertEqual(len(self.resource_calls()), 2)

    def test_read_failure_is_not_empty_or_a_cached_result_and_next_read_can_recover(self):
        self.read('sensors')
        self.data['telemetry/summary'] = {'latest': []}
        with self.assertRaises(APIError):
            self.read('sensors')
        self.assertIsNotNone(self.session.principal)
        self.data['telemetry/summary'] = deepcopy(SUMMARY)
        self.assertEqual(self.read('sensors').telemetry.latest[0].value, 0)

    def test_missing_scope_does_not_fall_back_to_db_or_reissue_login(self):
        self.identity['scopes'] = ['profile:read', 'catalog:read']
        with self.assertRaises(APIError):
            self.read('sensors')
        self.assertEqual(len(self.resource_calls()), 1)
        self.assertIsNotNone(self.session.principal)
        self.assertFalse(any('/auth/token' in call.args[1] for call in self.transport.request.call_args_list))

    def test_all_missing_snapshot_is_supported_only_in_new_summary_contract(self):
        self.data['telemetry/summary']['recent'][0]['readings'] = {}
        result = self.read('sensors')
        self.assertEqual(result.telemetry.recent[0].readings, ())
        self.data['telemetry/measurements'] = page([{**MEASUREMENT, 'readings': {}}])
        with self.assertRaises(APIError):
            APIMonitoring(self.session).measurements()

    def test_empty_latest_and_recent_do_not_fabricate_values(self):
        self.data['telemetry/summary'] = {'latest': [], 'recent': [], 'averages': [
            {'sensor_key': key, 'value': None, 'sample_count': 0} for key in sorted(SENSOR_KEYS)]}
        result = self.read('sensors').telemetry
        self.assertEqual(result.latest, ())
        self.assertEqual(result.recent, ())
        self.assertTrue(all(item.value is None for item in result.averages))

    def test_summary_rejects_invalid_bounds_duplicates_and_average_counts(self):
        invalid = []
        for field, value in (('latest', {}), ('latest', SUMMARY['latest'] * 7),
                             ('latest', SUMMARY['latest'] * 2), ('averages', []),
                             ('averages', [SUMMARY['averages'][0]] * 6),
                             ('recent', SUMMARY['recent'] * 11), ('recent', SUMMARY['recent'] * 2)):
            invalid.append({**deepcopy(SUMMARY), field: value})
        for value, count in ((None, 1), (0, 0), (False, 1), ('6', 1), (float('nan'), 1), (0, True), (0, -1)):
            row = deepcopy(SUMMARY)
            row['averages'][0].update(value=value, sample_count=count)
            invalid.append(row)
        for row in invalid:
            self.data['telemetry/summary'] = row
            with self.subTest(row=row), self.assertRaises(APIError):
                self.read('sensors')

    def test_summary_rejects_invalid_reading_value_identity_and_timestamps(self):
        for field, value in (('value', True), ('value', '0'), ('value', None), ('value', float('inf')),
                             ('sensor_key', 'password'), ('event_uuid', '123'),
                             ('captured_at', '2026-09-06 12:00:00')):
            self.data['telemetry/summary'] = deepcopy(SUMMARY)
            self.data['telemetry/summary']['latest'][0][field] = value
            with self.subTest(field=field, value=value), self.assertRaises(APIError):
                self.read('sensors')

    def test_recent_requires_descending_portable_order(self):
        row = {**MEASUREMENT, 'event_uuid': KEY_UUID, 'captured_at': '2026-09-07T00:00:00Z'}
        self.data['telemetry/summary']['recent'].append(row)
        with self.assertRaises(APIError):
            self.read('sensors')

    def test_real_https_transport_session_and_source_use_bounded_object_response(self):
        opener = Mock()
        rows = [TOKEN_DATA, self.identity, self.identity, [SENSOR], self.identity, SUMMARY]
        opener.open.side_effect = [CatalogResponse(row) for row in rows]
        session = APIHumanSession(APIClient(CONFIG, HTTPSJSONTransport(CONFIG.base_url, opener)), lambda: 1000)
        session.sign_in('api@example.invalid', 'synthetic-password')
        result = APIMonitoringSource(session).sensors(expected_generation=session.generation)
        self.assertEqual(result.telemetry.latest[0].value, 0)
        self.assertEqual(opener.open.call_args.args[0].full_url,
                         CONFIG.base_url + '/sites/university-lab/telemetry/summary')
        self.assertLess(len(json.dumps(SUMMARY)), HTTPSJSONTransport.MAX_BYTES)

    def test_source_and_summary_match_additive_web_contract(self):
        path = Path(__file__).resolve().parents[2] / 'Web/docs/api/openapi.json'
        if not path.is_file():
            self.skipTest('Cross-repo OpenAPI requires the Web checkout.')
        spec = json.loads(path.read_text(encoding='utf-8'))
        operation = spec['paths']['/api/v1/sites/{site_key}/telemetry/summary']['get']
        self.assertEqual(operation['x-required-scopes'], ['telemetry:read'])
        schema = spec['components']['schemas']['TelemetrySummary']
        self.assertEqual(set(schema['required']), set(SUMMARY))
        self.assertEqual(schema['properties']['recent']['maxItems'], 10)
        self.assertEqual(schema['properties']['averages']['minItems'], 6)
        self.assertNotIn('minProperties', spec['components']['schemas']['SummaryMeasurement']['properties']['readings'])
        self.assertEqual(spec['components']['schemas']['Readings']['minProperties'], 1)


if __name__ == '__main__':
    unittest.main()
