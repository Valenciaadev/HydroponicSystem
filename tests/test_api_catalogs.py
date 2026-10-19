"""Catalog contract/session/HTTPS checks. Synthetic data; no DB or real API."""
from dataclasses import FrozenInstanceError, asdict, replace
from email.message import Message
import io
import json
from pathlib import Path
from threading import Event, Thread
import unittest
from unittest.mock import Mock
from urllib.error import HTTPError

from config.api import APIConfig
from services.api_catalogs import (ACTUATOR_KEYS, CROP_KEYS, NUTRIENT_KEYS, SENSOR_KEYS,
                                   APICatalogs)
from services.api_client import APIClient, APIError, HTTPSJSONTransport
from services.api_session import APIHumanSession
from tests.test_camera_api import KEY_UUID, PRINCIPAL_DATA, TOKEN_DATA


CONFIG = APIConfig("https://api.example.invalid/api/v1", "university-lab")
CROP = {"crop_key": "lettuce", "name": "Lechuga", "description": None,
        "default_cycle_days": 45, "is_active": True}
SENSOR = {"sensor_key": "ph", "name": "pH del agua", "unit_symbol": "pH",
          "description": None, "display_order": 1, "is_active": True}
STATE = {"desired_state": 1, "reported_state": None, "availability_key": "unknown",
         "desired_changed_at": "2026-09-06T12:00:00.000000Z", "reported_at": None,
         "last_seen_at": None}
ACTUATOR = {"actuator_key": "water_pump", "name": "Bomba de agua", "actuator_type": "pump",
            "safe_state": 0, "is_active": True, "state": STATE}
NUTRIENT = {"nutrient_key": "flora_grow", "name": "Flora Grow", "description": None,
            "dosing_actuator_key": "flora_grow_pump", "is_active": True}
RANGE = {"sensor_key": "ph", "unit_symbol": "pH", "min_value": 5.5, "max_value": 6.5}
FIXTURES = {"crops": CROP, "sensors": SENSOR, "actuators": ACTUATOR,
            "nutrients": NUTRIENT, "crops/lettuce/sensor-ranges": RANGE}


class CatalogResponse(io.BytesIO):
    def __init__(self, data, *, meta=None):
        super().__init__(json.dumps({"data": data, "meta": meta if meta is not None else
                         {"api_version": "1", "request_id": KEY_UUID}}).encode())
        self.status = 200
        self.headers = Message()
        self.headers["Content-Type"] = "application/json"


class CatalogAdapterTests(unittest.TestCase):
    def setUp(self):
        self.transport = Mock()
        self.client = APIClient(CONFIG, self.transport)
        self.now = 1000
        self.identity = {**PRINCIPAL_DATA, "scopes": ["profile:read", "catalog:read"]}
        self.rows = {key: [value] for key, value in FIXTURES.items()}
        self.transport.request.side_effect = self.request
        self.session = APIHumanSession(self.client, lambda: self.now)
        self.catalogs = APICatalogs(self.session)

    def request(self, method, url, **kwargs):
        if url.endswith("/auth/token"):
            return TOKEN_DATA
        if url.endswith("/auth/refresh"):
            return {**TOKEN_DATA, "access_token": "rotated-" + "a" * 32,
                    "refresh_token": "rotated-" + "r" * 32,
                    "access_expires_at": "2030-01-01T00:30:00Z"}
        if url.endswith("/me"):
            return self.identity
        if url.endswith("/auth/logout"):
            return None
        prefix = CONFIG.base_url + "/sites/" + CONFIG.site_key + "/catalogs/"
        if method != "GET" or not url.startswith(prefix):
            raise AssertionError("Unexpected endpoint or mutation")
        return self.rows[url[len(prefix):]]

    def sign_in(self):
        self.session.sign_in("api@example.invalid", "synthetic-password")
        self.transport.request.reset_mock()

    def fetch(self, resource):
        if resource.startswith("crops/"):
            return self.catalogs.sensor_ranges("lettuce")
        return getattr(self.catalogs, resource)()

    def test_five_gets_share_one_identity_and_have_no_numeric_core_ids(self):
        self.sign_in()
        for resource, row in FIXTURES.items():
            with self.subTest(resource=resource):
                result = self.fetch(resource)
                self.assertIsInstance(result, tuple)
                self.assertEqual(asdict(result[0]), row)
                self.assertFalse(hasattr(result[0], "id"))
                call = self.transport.request.call_args
                self.assertEqual(call.args, ("GET", CONFIG.base_url + "/sites/"
                                             + CONFIG.site_key + "/catalogs/" + resource))
                self.assertTrue(call.kwargs["collection"])
                self.assertEqual(call.kwargs["bearer"], TOKEN_DATA["access_token"])
        self.assertEqual(sum(call.args[1].endswith("/auth/token") for call in
                             self.transport.request.call_args_list), 0)

    def test_actuator_requested_reported_and_availability_remain_distinct(self):
        self.sign_in()
        item = self.catalogs.actuators()[0]
        self.assertEqual(item.state.desired_state, 1)
        self.assertIsNone(item.state.reported_state)
        self.assertEqual(item.state.availability_key, "unknown")
        self.assertIsNone(item.state.reported_at)

    def test_false_zero_nullable_description_and_cycle_days_are_not_missing(self):
        self.rows["crops"] = [{**CROP, "default_cycle_days": None, "is_active": False}]
        self.rows["crops/lettuce/sensor-ranges"] = [{**RANGE, "min_value": 0}]
        self.sign_in()
        crop = self.catalogs.crops()[0]
        self.assertFalse(crop.is_active)
        self.assertIsNone(crop.default_cycle_days)
        self.assertIsNone(crop.description)
        self.assertEqual(self.catalogs.sensor_ranges("lettuce")[0].min_value, 0)

    def test_optional_fields_and_empty_description_are_preserved(self):
        self.rows["crops"] = [{key: value for key, value in CROP.items() if key != "description"}]
        self.rows["sensors"] = [{**SENSOR, "description": ""}]
        self.rows["actuators"] = [{**ACTUATOR, "state": {
            key: STATE[key] for key in ("desired_state", "reported_state", "availability_key")}}]
        self.sign_in()
        self.assertIsNone(self.catalogs.crops()[0].description)
        self.assertEqual(self.catalogs.sensors()[0].description, "")
        self.assertIsNone(self.catalogs.actuators()[0].state.last_seen_at)

    def test_empty_complete_catalog_is_valid_but_not_the_same_as_an_error(self):
        self.rows["crops"] = []
        self.sign_in()
        self.assertEqual(self.catalogs.crops(), ())

    def test_dtos_and_nested_state_are_immutable_and_detached_from_json(self):
        self.sign_in()
        actuator = self.catalogs.actuators()[0]
        with self.assertRaises(FrozenInstanceError):
            actuator.name = "Changed"
        with self.assertRaises(FrozenInstanceError):
            actuator.state.reported_state = 1
        self.rows["actuators"] = []
        self.assertEqual(actuator.state.desired_state, 1)

    def test_untrusted_crop_path_is_rejected_before_any_network(self):
        for key in ("../other", "lettuce?token=x", "%2f", "unknown", 7, None):
            with self.subTest(key=key), self.assertRaises(APIError):
                self.catalogs.sensor_ranges(key)
        self.transport.request.assert_not_called()

    def test_missing_session_cannot_read_or_implicitly_login(self):
        with self.assertRaises(APIError):
            self.catalogs.sensors()
        self.transport.request.assert_not_called()

    def test_catalog_scope_is_revalidated_and_profile_only_session_is_not_logged_out(self):
        self.sign_in()
        self.identity = {**self.identity, "scopes": ["profile:read"]}
        with self.assertRaises(APIError):
            self.catalogs.sensors()
        self.assertEqual([call.args[1] for call in self.transport.request.call_args_list],
                         [CONFIG.base_url + "/me"])
        self.assertIsNotNone(self.session.principal)

    def test_wrong_site_or_uuid_cannot_read_using_a_stale_login(self):
        for key, value in (("site_keys", ["other"]),
                           ("principal_uuid", "11111111-2222-4333-8444-555555555555")):
            with self.subTest(key=key):
                self.setUp()
                self.sign_in()
                self.identity = {**self.identity, key: value}
                with self.assertRaises(APIError):
                    self.catalogs.crops()
                self.assertIsNone(self.session.principal)
                self.assertFalse(any("/catalogs/" in call.args[1] for call in
                                     self.transport.request.call_args_list))

    def test_expired_access_rotates_once_before_catalog_get(self):
        self.sign_in()
        self.now = self.client._tokens(TOKEN_DATA).access_expires_at - 10
        self.catalogs.sensors()
        self.assertEqual(self.transport.request.call_args.kwargs["bearer"], "rotated-" + "a" * 32)
        self.assertEqual(sum(call.args[1].endswith("/auth/refresh") for call in
                             self.transport.request.call_args_list), 1)

    def test_refresh_timeout_is_not_replayed_and_no_catalog_call_occurs(self):
        self.sign_in()
        self.now = self.client._tokens(TOKEN_DATA).access_expires_at - 10
        original = self.request
        def request(method, url, **kwargs):
            if url.endswith("/auth/refresh"):
                raise TimeoutError("private")
            return original(method, url, **kwargs)
        self.transport.request.side_effect = request
        for _ in range(2):
            with self.assertRaises(APIError):
                self.catalogs.sensors()
        self.assertIsNone(self.session.principal)
        self.assertEqual(sum(call.args[1].endswith("/auth/refresh") for call in
                             self.transport.request.call_args_list), 1)
        self.assertFalse(any("/catalogs/" in call.args[1] for call in
                             self.transport.request.call_args_list))

    def test_duplicate_keys_or_numeric_ids_do_not_become_partial_results(self):
        self.sign_in()
        for rows in ([CROP, CROP], [{**CROP, "crop_id": 7}], [CROP, None],
                     [{**CROP, "crop_key": "7"}]):
            self.rows["crops"] = rows
            with self.subTest(rows=rows), self.assertRaises(APIError):
                self.catalogs.crops()

    def test_bool_and_string_coercion_is_not_used_for_typed_fields(self):
        self.sign_in()
        for resource, field, value in (("crops", "is_active", 1),
                                       ("crops", "default_cycle_days", True),
                                       ("sensors", "display_order", "1"),
                                       ("sensors", "display_order", 0),
                                       ("actuators", "safe_state", True),
                                       ("nutrients", "description", {})):
            self.rows[resource] = [{**FIXTURES[resource], field: value}]
            with self.subTest(resource=resource, field=field), self.assertRaises(APIError):
                self.fetch(resource)

    def test_invalid_reported_state_timestamps_and_availability_are_rejected(self):
        self.sign_in()
        for field, value in (("reported_state", False), ("desired_state", 2),
                             ("availability_key", "healthy"),
                             ("last_seen_at", "2026-09-06T12:00:00"),
                             ("reported_at", "not-a-date")):
            self.rows["actuators"] = [{**ACTUATOR, "state": {**STATE, field: value}}]
            with self.subTest(field=field), self.assertRaises(APIError):
                self.catalogs.actuators()

    def test_invalid_nonfinite_or_reversed_ranges_are_rejected(self):
        self.sign_in()
        for low, high in ((True, 6), ("5", 6), (float("nan"), 6),
                          (5, float("inf")), (10, 5), (10**400, 10**401)):
            self.rows["crops/lettuce/sensor-ranges"] = [{**RANGE, "min_value": low,
                                                       "max_value": high}]
            with self.subTest(low=type(low)), self.assertRaises(APIError):
                self.catalogs.sensor_ranges("lettuce")

    def test_get_failure_has_no_retry_db_fallback_or_forged_empty_catalog(self):
        self.sign_in()
        original = self.request
        def request(method, url, **kwargs):
            if "/catalogs/" in url:
                raise TimeoutError("private SQL password")
            return original(method, url, **kwargs)
        self.transport.request.side_effect = request
        with self.assertRaises(APIError) as caught:
            self.catalogs.sensors()
        self.assertNotIn("private", str(caught.exception))
        self.assertEqual(sum("/catalogs/" in call.args[1] for call in
                             self.transport.request.call_args_list), 1)

    def test_catalog_401_detaches_session_but_does_not_replay_a_get(self):
        self.sign_in()
        original = self.request
        def request(method, url, **kwargs):
            if "/catalogs/" in url:
                raise APIError("unauthorized")
            return original(method, url, **kwargs)
        self.transport.request.side_effect = request
        with self.assertRaises(APIError):
            self.catalogs.sensors()
        self.assertIsNone(self.session.principal)
        self.assertEqual(sum("/catalogs/" in call.args[1] for call in
                             self.transport.request.call_args_list), 1)

    def test_resource_forbidden_is_not_an_automatic_logout_or_refresh_retry(self):
        self.sign_in()
        original = self.request
        def request(method, url, **kwargs):
            if "/catalogs/" in url:
                raise APIError("forbidden")
            return original(method, url, **kwargs)
        self.transport.request.side_effect = request
        with self.assertRaises(APIError):
            self.catalogs.sensors()
        self.assertIsNotNone(self.session.principal)
        self.assertEqual([call.args[1] for call in self.transport.request.call_args_list],
                         [CONFIG.base_url + "/me",
                          CONFIG.base_url + "/sites/university-lab/catalogs/sensors"])

    def test_inflight_get_can_be_invalidated_without_waiting_for_its_io(self):
        self.sign_in()
        entered, release = Event(), Event()
        original = self.request
        errors, results = [], []
        def request(method, url, **kwargs):
            if "/catalogs/" in url:
                entered.set()
                if not release.wait(3):
                    raise AssertionError("test timeout")
            return original(method, url, **kwargs)
        self.transport.request.side_effect = request
        def worker():
            try:
                results.append(self.catalogs.sensors())
            except APIError as error:
                errors.append(error.code)
        thread = Thread(target=worker)
        thread.start()
        try:
            self.assertTrue(entered.wait(2))
            ticket = self.session.invalidate()
            self.assertIsNotNone(ticket.pair)
            self.assertIsNone(self.session.principal)
        finally:
            release.set()
            thread.join(3)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, ["cancelled"])
        self.assertEqual(results, [])

    def test_two_catalog_workers_share_one_rotation_and_serialized_reads(self):
        self.sign_in()
        self.now = self.client._tokens(TOKEN_DATA).access_expires_at - 10
        entered, release, second_started = Event(), Event(), Event()
        original = self.request
        errors, results = [], []
        calls = []
        def request(method, url, **kwargs):
            if "/catalogs/" in url:
                calls.append(url)
                if len(calls) == 1:
                    entered.set()
                    if not release.wait(3):
                        raise AssertionError("test timeout")
            return original(method, url, **kwargs)
        self.transport.request.side_effect = request
        def worker(second=False):
            if second:
                second_started.set()
            try:
                results.append(self.catalogs.sensors())
            except APIError as error:
                errors.append(error.code)
        first, second = Thread(target=worker), Thread(target=worker, args=(True,))
        first.start()
        try:
            self.assertTrue(entered.wait(2))
            second.start()
            self.assertTrue(second_started.wait(2))
            self.assertEqual(len(calls), 1)
        finally:
            release.set()
            first.join(3)
            if second.ident is not None:
                second.join(3)
        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(len(results), 2)
        self.assertEqual(len(calls), 2)
        self.assertEqual(sum(call.args[1].endswith("/auth/refresh") for call in
                             self.transport.request.call_args_list), 1)

    def test_queued_old_generation_cannot_read_a_new_sessions_catalogs(self):
        self.sign_in()
        generation = self.session.generation
        self.session.invalidate()
        self.session.sign_in("other@example.invalid", "synthetic-password")
        self.transport.request.reset_mock()
        with self.assertRaises(APIError):
            self.catalogs.sensors(expected_generation=generation)
        self.transport.request.assert_not_called()

    def test_logout_during_get_discards_late_data(self):
        self.sign_in()
        original = self.request
        def request(method, url, **kwargs):
            result = original(method, url, **kwargs)
            if "/catalogs/" in url:
                self.session.invalidate()
            return result
        self.transport.request.side_effect = request
        with self.assertRaises(APIError) as caught:
            self.catalogs.sensors()
        self.assertEqual(caught.exception.code, "cancelled")
        self.assertIsNone(self.session.principal)

    def test_configuration_change_during_me_does_not_send_a_catalog_request(self):
        self.sign_in()
        original = self.request
        def request(method, url, **kwargs):
            result = original(method, url, **kwargs)
            if url.endswith("/me"):
                self.client.config = replace(CONFIG, site_key="other")
            return result
        self.transport.request.side_effect = request
        with self.assertRaises(APIError) as caught:
            self.catalogs.sensors()
        # me's site validation fails first, before the adapter's binding guard.
        self.assertEqual(caught.exception.code, "forbidden")
        self.assertFalse(any("/catalogs/" in call.args[1] for call in
                             self.transport.request.call_args_list))

    def test_configuration_change_during_get_discards_result(self):
        self.sign_in()
        original = self.request
        def request(method, url, **kwargs):
            result = original(method, url, **kwargs)
            if "/catalogs/" in url:
                self.client.config = replace(CONFIG, site_key="other")
            return result
        self.transport.request.side_effect = request
        with self.assertRaises(APIError) as caught:
            self.catalogs.sensors()
        self.assertEqual(caught.exception.code, "cancelled")

    def test_read_boundary_rejects_write_scopes_before_authentication(self):
        operation = Mock()
        with self.assertRaises(APIError):
            self.session.read(operation, scope="command:write")
        operation.assert_not_called()
        self.transport.request.assert_not_called()

    def test_published_paths_fields_enums_and_no_pagination_match_openapi(self):
        path = Path(__file__).resolve().parents[2] / "Web/docs/api/openapi.json"
        if not path.is_file():
            self.skipTest("Cross-repo OpenAPI requires the Web checkout.")
        schema = json.loads(path.read_text(encoding="utf-8"))
        for resource in FIXTURES:
            api_path = "/api/v1/sites/{site_key}/catalogs/" + resource.replace("lettuce", "{crop_key}")
            self.assertIn("get", schema["paths"][api_path])
        for name, fixture in (("Crop", CROP), ("Sensor", SENSOR), ("Actuator", ACTUATOR),
                              ("ActuatorState", STATE), ("Nutrient", NUTRIENT), ("SensorRange", RANGE)):
            definition = schema["components"]["schemas"][name]
            self.assertTrue(set(definition["required"]).issubset(fixture))
            self.assertEqual(set(fixture), set(definition["properties"]))
        for name, key, values in (("Crop", "crop_key", CROP_KEYS), ("Sensor", "sensor_key", SENSOR_KEYS),
                                  ("Actuator", "actuator_key", ACTUATOR_KEYS),
                                  ("Nutrient", "nutrient_key", NUTRIENT_KEYS)):
            self.assertEqual(values, frozenset(schema["components"]["schemas"][name]
                                              ["properties"][key]["enum"]))


class CatalogTransportTests(unittest.TestCase):
    def setUp(self):
        self.opener = Mock()
        self.transport = HTTPSJSONTransport(CONFIG.base_url, self.opener)

    def test_list_envelope_is_opt_in_and_auth_object_validation_remains_strict(self):
        self.opener.open.return_value = CatalogResponse([CROP])
        self.assertEqual(self.transport.request("GET", CONFIG.base_url + "/sites/university-lab/catalogs/crops",
                                                collection=True), [CROP])
        self.opener.open.return_value = CatalogResponse([CROP])
        with self.assertRaises(APIError):
            self.transport.request("GET", CONFIG.base_url + "/me")
        self.opener.open.return_value = CatalogResponse(TOKEN_DATA)
        with self.assertRaises(APIError):
            self.transport.request("GET", CONFIG.base_url + "/sites/university-lab/catalogs/crops",
                                   collection=True)

    def test_bad_envelope_version_cursor_or_request_id_never_looks_like_empty_list(self):
        for meta in ({"api_version": "2", "request_id": KEY_UUID},
                     {"api_version": "1", "request_id": "7"},
                     {"api_version": "1", "request_id": KEY_UUID, "has_more": True},
                     {"api_version": "1", "request_id": KEY_UUID, "next_cursor": "next"}):
            self.opener.open.return_value = CatalogResponse([], meta=meta)
            with self.subTest(meta=meta), self.assertRaises(APIError):
                self.transport.request("GET", CONFIG.base_url + "/catalogs", collection=True)

    def test_oversized_collection_is_rejected_instead_of_truncated(self):
        self.opener.open.return_value = CatalogResponse([{**CROP, "name": "x" * 65536}])
        with self.assertRaises(APIError) as caught:
            self.transport.request("GET", CONFIG.base_url + "/catalogs", collection=True)
        self.assertEqual(caught.exception.code, "invalid_response")

    def test_collection_http_errors_are_sanitized_and_not_retried(self):
        for status in (401, 403, 404, 409, 422, 429, 500, 503):
            self.opener.open.reset_mock()
            self.opener.open.side_effect = HTTPError(CONFIG.base_url, status, "private", {},
                                                     io.BytesIO(b"password=private"))
            with self.subTest(status=status), self.assertRaises(APIError) as caught:
                self.transport.request("GET", CONFIG.base_url + "/catalogs", collection=True)
            self.assertNotIn("private", str(caught.exception))
            self.opener.open.assert_called_once()

    def test_real_transport_client_session_and_catalog_adapter_work_together(self):
        identity = {**PRINCIPAL_DATA, "scopes": ["profile:read", "catalog:read"]}
        self.opener.open.side_effect = [CatalogResponse(TOKEN_DATA), CatalogResponse(identity),
                                       CatalogResponse(identity), CatalogResponse([ACTUATOR])]
        session = APIHumanSession(APIClient(CONFIG, self.transport), lambda: 1000)
        session.sign_in("api@example.invalid", "synthetic-password")
        result = APICatalogs(session).actuators()[0]
        self.assertIsNone(result.state.reported_state)
        self.assertEqual(result.state.desired_state, 1)
        self.assertEqual(self.opener.open.call_args.args[0].get_header("Authorization"),
                         "Bearer " + TOKEN_DATA["access_token"])


if __name__ == "__main__":
    unittest.main()
