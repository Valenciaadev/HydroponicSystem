"""Complete human-rule reads and editor catalogs on one API identity."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
from decimal import Decimal
import unittest

from services.api_client import APIError
from services.api_smart_rule_source import APISmartRuleSource
from tests.test_api_catalogs import ACTUATOR, SENSOR
from tests.test_api_monitoring import OTHER_UUID, page
from tests.test_api_smart_rules import RULE, SmartRuleFixture


class APISmartRuleSourceTests(unittest.TestCase):
    def setUp(self):
        self.f = SmartRuleFixture()
        self.f.identity['scopes'].append('catalog:read')
        self.f.session._principal = replace(self.f.session.principal, scopes=tuple(self.f.identity['scopes']))
        self.source = APISmartRuleSource(self.f.session)
        self.sensors = [deepcopy(SENSOR), {**SENSOR, 'sensor_key': 'air_temperature', 'is_active': False}]
        self.actuators = [{**ACTUATOR, 'actuator_key': 'fan', 'actuator_type': 'fan'},
                          {**ACTUATOR, 'actuator_key': 'led_lamp', 'actuator_type': 'light', 'is_active': False},
                          {**ACTUATOR, 'actuator_key': 'flora_grow_pump', 'actuator_type': 'dosing_pump'}]
        self.pages, self.hook = None, None
        original = self.f.request
        def request(method, url, **kwargs):
            if '/catalogs/' in url:
                self.assertEqual(method, 'GET')
                value = deepcopy(self.sensors if url.endswith('/sensors') else self.actuators)
            elif method == 'GET' and url.endswith('/smart-rules'):
                value = self.pages.pop(0) if self.pages else page([deepcopy(RULE)])
            else:
                return original(method, url, **kwargs)
            if self.hook:
                self.hook(url)
            if isinstance(value, Exception):
                raise value
            return value
        self.f.transport.request.side_effect = request

    def read(self):
        return self.source.snapshot(expected_generation=self.f.session.generation)

    def test_source_context_is_shared_session_identity_client_and_site(self):
        self.assertIs(self.source.rules.session, self.f.session)
        self.assertIs(self.source.catalogs.session, self.f.session)
        generation, principal, client, config = self.source.context()
        self.assertEqual(generation, self.f.session.generation)
        self.assertEqual(principal, self.f.session.principal.principal_uuid)
        self.assertIs(client, self.f.client)
        self.assertEqual(config.site_key, 'university-lab')
        self.f.transport.request.assert_not_called()

    def test_full_read_retains_active_rules_and_inactive_targets_but_filters_editor_options(self):
        self.f.identity['role_key'] = 'operator'
        self.pages = [page([{**RULE, 'is_enabled': True}], True, 'next'),
                      page([{**RULE, 'rule_uuid': OTHER_UUID}])]
        result = self.read()
        self.assertEqual(len(result.rules), 2)
        self.assertTrue(result.rules[0].is_enabled)
        # Existing air_temperature rule remains visible even though its target
        # is no longer offered by the active-only editor catalog.
        self.assertEqual(result.rules[0].sensor_key, 'air_temperature')
        self.assertEqual([item.sensor_key for item in result.sensors], ['ph'])
        self.assertEqual([item.actuator_key for item in result.actuators], ['fan'])
        self.assertIsInstance(result.rules[0].threshold, Decimal)
        self.assertEqual(len(self.f.calls('GET')), 4)
        self.assertEqual(self.f.calls('GET')[1].kwargs['query'], {'limit': 100, 'cursor': 'next'})
        self.assertTrue(all(call.kwargs['bearer'] == self.f.calls('GET')[0].kwargs['bearer']
                            for call in self.f.calls('GET')))
        self.assertEqual(self.f.calls('POST') + self.f.calls('PATCH') + self.f.calls('DELETE'), [])
        with self.assertRaises(FrozenInstanceError):
            result.rules = ()

    def test_empty_complete_list_is_success_not_missing_or_partial(self):
        self.pages = [page([])]
        result = self.read()
        self.assertEqual(result.rules, ())
        self.assertEqual(len(result.sensors), 1)

    def test_reversible_editor_catalog_types_include_water_pump_light_and_fan_not_dosing(self):
        self.actuators = [{**ACTUATOR, 'actuator_key': key, 'actuator_type': kind}
                          for key, kind in (('water_pump', 'water_pump'), ('led_lamp', 'light'), ('fan', 'fan'),
                                            ('flora_grow_pump', 'dosing_pump'))]
        sensors, actuators = self.source.editor_catalogs(expected_generation=self.f.session.generation)
        self.assertEqual([item.actuator_key for item in actuators], ['water_pump', 'led_lamp', 'fan'])
        self.assertEqual(len(sensors), 1)
        self.assertFalse(any('/smart-rules' in call.args[1] for call in self.f.calls('GET')))

    def test_late_page_failure_duplicate_or_bad_data_never_returns_partial_success(self):
        for last in (APIError('unavailable'), page([RULE]), page([{**RULE, 'threshold': 25.1234}])):
            self.pages = [page([RULE], True, 'next'), last]
            with self.assertRaises(APIError):
                self.read()
        self.assertFalse(any('/catalogs/' in call.args[1] for call in self.f.calls('GET')))

    def test_repeated_cursor_and_empty_continuation_terminate_with_error(self):
        for pages in ([page([RULE], True, 'a'), page([{**RULE, 'rule_uuid': OTHER_UUID}], True, 'a')],
                      [page([RULE], True, 'a'), page([], True, 'b')]):
            self.pages = pages
            with self.assertRaises(APIError):
                self.read()

    def test_catalog_failure_does_not_return_a_rules_only_snapshot(self):
        def reject(url):
            if url.endswith('/actuators'):
                raise APIError('unavailable')
        self.hook = reject
        with self.assertRaises(APIError):
            self.read()

    def test_duplicate_or_malformed_catalog_is_not_a_partial_editor(self):
        for sensors in ([SENSOR, SENSOR], [{**SENSOR, 'is_active': 1}]):
            self.sensors = sensors
            with self.assertRaises(APIError):
                self.read()

    def test_failed_read_can_be_called_again_without_manual_state_reset_or_cache(self):
        self.pages = [APIError('unavailable')]
        with self.assertRaises(APIError):
            self.read()
        self.pages = [page([{**RULE, 'name': 'Updated elsewhere', 'version': 8}])]
        result = self.read()
        self.assertEqual((result.rules[0].name, result.rules[0].version), ('Updated elsewhere', 8))

    def test_logout_client_or_config_change_midread_discards_whole_snapshot(self):
        for stage in ('/smart-rules', '/sensors', '/actuators'):
            self.setUp()
            def detach(url):
                if url.endswith(stage):
                    self.f.session.invalidate()
            self.hook = detach
            with self.assertRaises(APIError):
                self.read()
        self.setUp()
        def change_site(url):
            if url.endswith('/sensors'):
                self.f.client.config = replace(self.f.client.config, site_key='elsewhere')
        self.hook = change_site
        with self.assertRaises(APIError):
            self.read()

    def test_invalid_context_or_missing_scope_cannot_fall_back_to_core(self):
        self.f.identity['scopes'] = ['profile:read', 'automation:read']
        with self.assertRaises(APIError):
            self.read()
        self.assertFalse(any('/catalogs/' in call.args[1] for call in self.f.calls('GET')))
        self.f.session.invalidate()
        self.f.transport.request.reset_mock()
        with self.assertRaises(APIError):
            self.source.context()
        with self.assertRaises(APIError):
            self.source.snapshot(expected_generation=-1)
        self.f.transport.request.assert_not_called()

    def test_complete_list_has_no_silent_limit_of_100_or_200(self):
        rows = [{**RULE, 'rule_uuid': f'00000000-0000-4000-8000-{i:012d}'} for i in range(1, 206)]
        self.pages = [page(rows[:100], True, 'a'), page(rows[100:200], True, 'b'), page(rows[200:])]
        self.assertEqual(len(self.read().rules), 205)
        self.assertEqual(len(self.f.calls('GET')), 5)  # Three pages + two catalogs.

    def test_no_automation_execution_history_is_fabricated_for_smart_rules(self):
        self.assertFalse(hasattr(self.source, 'history'))
        self.read()
        self.assertFalse(any('/sync/' in call.args[1] or '/automation-executions' in call.args[1]
                             for call in self.f.calls('GET')))
