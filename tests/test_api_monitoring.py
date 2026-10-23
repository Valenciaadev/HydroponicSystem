"""Cycle/telemetry contracts and shared-session GETs; synthetic data only."""
from copy import deepcopy
from dataclasses import FrozenInstanceError, asdict, replace
import json
from pathlib import Path
from threading import Event, Thread
import unittest
from unittest.mock import Mock
from urllib.parse import parse_qs, urlsplit

from config.api import APIConfig
from services.api_client import APIClient, APIError, HTTPSJSONTransport
from services.api_monitoring import APIMonitoring
from services.api_session import APIHumanSession
from tests.test_api_catalogs import CatalogResponse
from tests.test_camera_api import KEY_UUID, PRINCIPAL_DATA, TOKEN_DATA


CONFIG = APIConfig("https://api.example.invalid/api/v1", "university-lab")
OTHER_UUID = "22222222-2222-4222-8222-222222222222"
STAMP = "2026-09-06T12:00:00.123456Z"
CYCLE = {"cycle_uuid": KEY_UUID, "crop_key": "lettuce", "started_at": STAMP,
         "ended_at": None, "planned_duration_days": 45, "is_active": True,
         "source": "api_v1", "notes": None, "created_at": STAMP, "updated_at": None}
MEASUREMENT = {"event_uuid": OTHER_UUID, "device_key": "edge_primary",
               "source_record_key": None, "captured_at": STAMP,
               "ingested_at": "2026-09-06T12:00:01.000000Z", "crop_key": "lettuce",
               "cycle_uuid": KEY_UUID, "readings": {"ph": 0, "water_level": 42.5}}


def page(rows, has_more=False, cursor=None):
    return {"data": rows, "meta": {"api_version": "1", "request_id": KEY_UUID,
                                   "has_more": has_more, "next_cursor": cursor}}


class MonitoringAdapterTests(unittest.TestCase):
    def setUp(self):
        self.transport = Mock()
        self.client = APIClient(CONFIG, self.transport)
        self.now = 1000
        self.identity = {**PRINCIPAL_DATA,
                         "scopes": ["profile:read", "cycle:read", "telemetry:read"]}
        self.cycle_page = page([deepcopy(CYCLE)])
        self.measurement_page = page([deepcopy(MEASUREMENT)])
        self.transport.request.side_effect = self.request
        self.session = APIHumanSession(self.client, lambda: self.now)
        self.reader = APIMonitoring(self.session)

    def request(self, method, url, **kwargs):
        path = urlsplit(url).path
        if path.endswith("/auth/token"):
            return TOKEN_DATA
        if path.endswith("/auth/refresh"):
            return {**TOKEN_DATA, "access_token": "rotated-" + "a" * 32,
                    "refresh_token": "rotated-" + "r" * 32,
                    "access_expires_at": "2030-01-01T00:30:00Z"}
        if path.endswith("/me"):
            return self.identity
        if path.endswith("/auth/logout"):
            return None
        if method != "GET" or not path.startswith("/api/v1/sites/university-lab/"):
            raise AssertionError("Unexpected endpoint or mutation")
        if path.endswith("/cycles"):
            return self.cycle_page
        if path.endswith("/cycles/" + KEY_UUID):
            return deepcopy(CYCLE)
        if path.endswith("/telemetry/measurements"):
            return self.measurement_page
        raise AssertionError("Unexpected endpoint")

    def sign_in(self):
        self.session.sign_in("api@example.invalid", "synthetic-password")
        self.transport.request.reset_mock()

    def resource_calls(self):
        return [call for call in self.transport.request.call_args_list if "/sites/" in call.args[1]]

    def test_cycles_measurements_and_show_share_one_api_identity(self):
        self.sign_in()
        self.assertEqual(asdict(self.reader.cycles().items[0]), CYCLE)
        self.assertEqual(asdict(self.reader.cycle(KEY_UUID)), CYCLE)
        self.assertEqual(self.reader.measurements().items[0].event_uuid, OTHER_UUID)
        calls = self.resource_calls()
        self.assertEqual(len(calls), 3)
        self.assertTrue(all(call.args[0] == "GET" for call in calls))
        self.assertTrue(all(call.kwargs["bearer"] == TOKEN_DATA["access_token"] for call in calls))
        self.assertEqual(calls[0].kwargs["page"], True)
        self.assertNotIn("page", calls[1].kwargs)
        self.assertFalse(any("auth/token" in call.args[1] for call in self.transport.request.call_args_list))

    def test_zero_missing_readings_and_original_utc_are_preserved(self):
        self.sign_in()
        item = self.reader.measurements().items[0]
        self.assertEqual({reading.sensor_key: reading.value for reading in item.readings},
                         {"ph": 0, "water_level": 42.5})
        self.assertEqual(item.captured_at, STAMP)
        self.assertNotEqual(item.captured_at, item.ingested_at)
        self.assertIsNone(item.source_record_key)

    def test_nested_readings_and_pages_are_immutable_and_detached(self):
        self.sign_in()
        result = self.reader.measurements()
        self.measurement_page["data"][0]["readings"]["ph"] = 9
        self.assertEqual(result.items[0].readings[0].value, 0)
        for target, field, value in ((result, "has_more", True),
                                      (result.items[0], "device_key", "other"),
                                      (result.items[0].readings[0], "value", 9)):
            with self.subTest(field=field), self.assertRaises(FrozenInstanceError):
                setattr(target, field, value)

    def test_empty_complete_pages_do_not_fabricate_a_cycle_or_measurements(self):
        self.cycle_page = page([])
        self.measurement_page = page([])
        self.sign_in()
        self.assertIsNone(self.reader.active_cycle())
        self.assertEqual(self.reader.measurements().items, ())

    def test_partial_page_is_explicit_and_does_not_fetch_automatically(self):
        self.measurement_page = page([MEASUREMENT], True, "opaque.next")
        self.sign_in()
        result = self.reader.measurements(limit=1)
        self.assertTrue(result.has_more)
        self.assertEqual(result.next_cursor, "opaque.next")
        self.assertEqual(len(self.resource_calls()), 1)

    def test_cursor_is_encoded_as_query_not_followed_as_a_server_url(self):
        self.sign_in()
        cursor = "https://other.invalid/path?x=a&active=true#fragment+="
        self.reader.measurements(cursor=cursor, limit=7)
        call = self.resource_calls()[0]
        self.assertEqual(urlsplit(call.args[1]).netloc, "api.example.invalid")
        self.assertEqual(urlsplit(call.args[1]).path,
                         "/api/v1/sites/university-lab/telemetry/measurements")
        self.assertEqual(call.kwargs["query"], {"cursor": cursor, "limit": 7})
        opener = Mock()
        envelope = page([MEASUREMENT])
        opener.open.return_value = CatalogResponse(envelope["data"], meta=envelope["meta"])
        HTTPSJSONTransport(CONFIG.base_url, opener).request(*call.args, **call.kwargs)
        url = opener.open.call_args.args[0].full_url
        self.assertEqual(urlsplit(url).netloc, "api.example.invalid")
        self.assertEqual(parse_qs(urlsplit(url).query), {"cursor": [cursor], "limit": ["7"]})
        self.assertEqual(urlsplit(url).fragment, "")

    def test_active_cycle_is_a_filtered_get_with_no_client_side_guess(self):
        self.sign_in()
        self.assertEqual(self.reader.active_cycle().cycle_uuid, KEY_UUID)
        query = self.resource_calls()[0].kwargs["query"]
        self.assertEqual(query, {"limit": 2, "active": "true"})

    def test_active_cycle_rejects_ambiguity_or_ignored_filter(self):
        self.sign_in()
        for response in (page([CYCLE, {**CYCLE, "cycle_uuid": OTHER_UUID}]),
                         page([{**CYCLE, "is_active": False}]),
                         page([CYCLE], True, "next")):
            self.cycle_page = response
            with self.subTest(response=response), self.assertRaises(APIError):
                self.reader.active_cycle()

    def test_inactive_filter_and_nullable_cycle_fields_are_preserved(self):
        self.cycle_page = page([{**CYCLE, "is_active": False, "started_at": None,
                                  "planned_duration_days": None, "notes": ""}])
        self.sign_in()
        result = self.reader.cycles(active=False).items[0]
        self.assertFalse(result.is_active)
        self.assertIsNone(result.started_at)
        self.assertIsNone(result.planned_duration_days)
        self.assertEqual(result.notes, "")

    def test_time_window_is_utc_inclusive_from_and_exclusive_before(self):
        self.sign_in()
        self.assertEqual(len(self.reader.measurements(
            captured_from=STAMP, captured_before="2026-09-07T00:00:00Z").items), 1)
        query = self.resource_calls()[0].kwargs["query"]
        self.assertEqual(query["captured_from"], STAMP)
        for query in ({"captured_before": STAMP},
                      {"captured_from": "2026-09-06T12:00:01Z"}):
            with self.subTest(query=query), self.assertRaises(APIError):
                self.reader.measurements(**query)

    def test_invalid_queries_and_untrusted_uuid_fail_before_network(self):
        queries = ({"limit": True}, {"limit": 0}, {"limit": 101}, {"limit": "5"},
                   {"cursor": ""}, {"cursor": "x" * 513}, {"cursor": "x\n"})
        for query in queries:
            for method in (self.reader.cycles, self.reader.measurements):
                with self.subTest(query=query), self.assertRaises(APIError):
                    method(**query)
        for active in (1, "true", [], {}):
            with self.subTest(active=active), self.assertRaises(APIError):
                self.reader.cycles(active=active)
        for key in (1, "../me", KEY_UUID + "?site=other"):
            with self.subTest(key=key), self.assertRaises(APIError):
                self.reader.cycle(key)
        for stamp in ("2026-09-06", "2026-09-06T12:00:00+00:00", "2026-02-30T00:00:00Z", 7):
            with self.subTest(stamp=stamp), self.assertRaises(APIError):
                self.reader.measurements(captured_from=stamp)
        for before in (STAMP, "2026-09-05T00:00:00Z"):
            with self.assertRaises(APIError):
                self.reader.measurements(captured_from=STAMP, captured_before=before)
        self.transport.request.assert_not_called()

    def test_cycle_wrong_types_numeric_ids_and_bad_dates_fail_entire_page(self):
        self.sign_in()
        for fields in ({"cycle_uuid": 7}, {"crop_key": 1}, {"is_active": 1},
                       {"planned_duration_days": True}, {"planned_duration_days": 0},
                       {"created_at": None}, {"started_at": "invalid"},
                       {"crop_id": 1}, {"notes": "x" * 501}, {"source": None}):
            self.cycle_page = page([CYCLE, {**CYCLE, "cycle_uuid": OTHER_UUID, **fields}])
            with self.subTest(fields=fields), self.assertRaises(APIError):
                self.reader.cycles()

    def test_measurements_do_not_coerce_missing_null_bool_nonfinite_or_unknown_readings(self):
        self.sign_in()
        for readings in ([1], None, {"ph": None}, {"ph": True}, {"ph": "0"},
                         {"ph": float("nan")}, {"ph": float("inf")}, {"ph": 10 ** 400},
                         {"legacy_ce": 2.1}):
            self.measurement_page = page([{**MEASUREMENT, "readings": readings}])
            with self.subTest(readings=readings), self.assertRaises(APIError):
                self.reader.measurements()

    def test_empty_measurement_readings_keep_missing_not_synthetic_values(self):
        self.sign_in()
        for readings in ({}, []):
            self.measurement_page = page([{**MEASUREMENT, "readings": readings}])
            self.assertEqual(self.reader.measurements().items[0].readings, ())

    def test_measurement_nullable_cycle_and_crop_do_not_gain_local_ids(self):
        self.measurement_page = page([{**MEASUREMENT, "cycle_uuid": None, "crop_key": None}])
        self.sign_in()
        item = self.reader.measurements().items[0]
        self.assertIsNone(item.crop_key)
        self.assertIsNone(item.cycle_uuid)
        self.assertFalse(hasattr(item, "measurement_batch_id"))

    def test_measurement_invalid_keys_fields_dates_and_ids_are_rejected(self):
        self.sign_in()
        for fields in ({"event_uuid": "1"}, {"device_key": "../other"},
                       {"cycle_uuid": 1}, {"crop_key": 1}, {"crop_id": 1},
                       {"captured_at": None}, {"ingested_at": "bad"},
                       {"source_record_key": "x" * 101}):
            self.measurement_page = page([{**MEASUREMENT, **fields}])
            with self.subTest(fields=fields), self.assertRaises(APIError):
                self.reader.measurements()

    def test_duplicates_excess_rows_and_repeated_cursor_are_rejected(self):
        self.sign_in()
        for response, kwargs in ((page([MEASUREMENT, MEASUREMENT]), {}),
                                 (page([MEASUREMENT, {**MEASUREMENT, "event_uuid": KEY_UUID}]), {"limit": 1}),
                                 (page([MEASUREMENT], True, "same"), {"cursor": "same"})):
            self.measurement_page = response
            with self.subTest(kwargs=kwargs), self.assertRaises(APIError):
                self.reader.measurements(**kwargs)

    def test_single_cycle_rejects_another_uuid_in_show_response(self):
        self.sign_in()
        original = self.request
        self.transport.request.side_effect = lambda method, url, **kw: (
            {**CYCLE, "cycle_uuid": OTHER_UUID} if url.endswith("/cycles/" + KEY_UUID)
            else original(method, url, **kw))
        with self.assertRaises(APIError):
            self.reader.cycle(KEY_UUID)

    def test_missing_read_scope_prevents_get_but_keeps_valid_profile_identity(self):
        self.sign_in()
        self.identity["scopes"] = ["profile:read"]
        for method in (self.reader.cycles, self.reader.measurements):
            with self.assertRaises(APIError) as caught:
                method()
            self.assertEqual(caught.exception.code, "forbidden")
        self.assertEqual(self.resource_calls(), [])
        self.assertIsNotNone(self.session.principal)

    def test_resource_failures_are_not_empty_data_or_automatic_retries(self):
        self.sign_in()
        original = self.request
        for code in ("forbidden", "unavailable", "invalid_response"):
            def request(method, url, **kwargs):
                if "/sites/" in url:
                    raise APIError(code)
                return original(method, url, **kwargs)
            self.transport.request.side_effect = request
            self.transport.request.reset_mock()
            with self.subTest(code=code), self.assertRaises(APIError):
                self.reader.measurements()
            self.assertEqual(len(self.resource_calls()), 1)
            self.assertIsNotNone(self.session.principal)

    def test_unauthorized_get_detaches_identity_without_replaying(self):
        self.sign_in()
        original = self.request
        def request(method, url, **kwargs):
            if "/sites/" in url:
                raise APIError("unauthorized")
            return original(method, url, **kwargs)
        self.transport.request.side_effect = request
        with self.assertRaises(APIError):
            self.reader.measurements()
        self.assertIsNone(self.session.principal)
        self.assertEqual(len(self.resource_calls()), 1)
        self.assertEqual(sum(call.args[1].endswith("/auth/logout") for call in
                             self.transport.request.call_args_list), 1)

    def test_shared_refresh_rotates_once_before_both_domain_reads(self):
        self.sign_in()
        from services.api_client import _expiry
        self.now = _expiry(TOKEN_DATA["access_expires_at"]) - 10
        self.reader.cycles()
        self.reader.measurements()
        self.assertEqual(sum(call.args[1].endswith("/auth/refresh") for call in
                             self.transport.request.call_args_list), 1)
        self.assertTrue(all(call.kwargs["bearer"].startswith("rotated-") for call in self.resource_calls()))

    def test_old_generation_is_rejected_before_any_read(self):
        self.sign_in()
        generation = self.session.generation
        self.session.invalidate()
        with self.assertRaises(APIError) as caught:
            self.reader.measurements(expected_generation=generation)
        self.assertEqual(caught.exception.code, "cancelled")
        self.transport.request.assert_not_called()

    def test_logout_while_get_is_running_discards_response(self):
        self.sign_in()
        started, release = Event(), Event()
        original = self.request
        results = []
        def request(method, url, **kwargs):
            if "/sites/" in url:
                started.set()
                if not release.wait(3):
                    raise AssertionError("Test worker did not resume")
            return original(method, url, **kwargs)
        def read():
            try:
                results.append(self.reader.measurements(expected_generation=self.session.generation))
            except APIError as error:
                results.append(error.code)
        self.transport.request.side_effect = request
        worker = Thread(target=read)
        worker.start()
        try:
            self.assertTrue(started.wait(3))
            self.session.invalidate()
        finally:
            release.set()
            worker.join(3)
        self.assertFalse(worker.is_alive())
        self.assertEqual(results, ["cancelled"])

    def test_config_change_during_get_discards_data(self):
        self.sign_in()
        original = self.request
        def request(method, url, **kwargs):
            result = original(method, url, **kwargs)
            if "/sites/" in url:
                self.client.config = replace(CONFIG, site_key="other")
            return result
        self.transport.request.side_effect = request
        with self.assertRaises(APIError) as caught:
            self.reader.cycles()
        self.assertEqual(caught.exception.code, "cancelled")

    def test_fields_routes_and_scopes_match_published_openapi(self):
        path = Path(__file__).resolve().parents[2] / "Web/docs/api/openapi.json"
        if not path.is_file():
            self.skipTest("Cross-repo OpenAPI requires the Web checkout.")
        spec = json.loads(path.read_text(encoding="utf-8"))
        for resource, scope in (("cycles", "cycle:read"), ("cycles/{cycle_uuid}", "cycle:read"),
                                ("telemetry/measurements", "telemetry:read")):
            operation = spec["paths"]["/api/v1/sites/{site_key}/" + resource]["get"]
            self.assertEqual(operation["x-required-scopes"], [scope])
        for name, fixture in (("Cycle", CYCLE), ("Measurement", MEASUREMENT)):
            schema = spec["components"]["schemas"][name]
            self.assertEqual(set(fixture), set(schema["properties"]))
            self.assertTrue(set(schema["required"]).issubset(fixture))


class MonitoringTransportTests(unittest.TestCase):
    def setUp(self):
        self.opener = Mock()
        self.transport = HTTPSJSONTransport(CONFIG.base_url, self.opener)

    def response(self, envelope):
        self.opener.open.return_value = CatalogResponse(envelope["data"], meta=envelope["meta"])

    def test_page_mode_retains_metadata_instead_of_truncating(self):
        envelope = page([CYCLE], True, "opaque.next")
        self.response(envelope)
        self.assertEqual(self.transport.request("GET", CONFIG.base_url + "/cycles", page=True), envelope)
        for options in ({}, {"collection": True}, {"collection": True, "page": True}):
            self.response(envelope)
            with self.subTest(options=options), self.assertRaises(APIError):
                self.transport.request("GET", CONFIG.base_url + "/cycles", **options)

    def test_bad_page_metadata_never_becomes_a_complete_empty_result(self):
        baseline = page([CYCLE])
        for meta in ({}, {**baseline["meta"], "api_version": "2"},
                     {**baseline["meta"], "request_id": "1"},
                     {**baseline["meta"], "has_more": 0},
                     {**baseline["meta"], "has_more": True},
                     {**baseline["meta"], "next_cursor": "next"},
                     {**baseline["meta"], "has_more": True, "next_cursor": "x" * 513}):
            self.response({"data": [CYCLE], "meta": meta})
            with self.subTest(meta=meta), self.assertRaises(APIError):
                self.transport.request("GET", CONFIG.base_url + "/cycles", page=True)
        self.response(page([], True, "next"))
        with self.assertRaises(APIError):
            self.transport.request("GET", CONFIG.base_url + "/cycles", page=True)

    def test_page_body_still_has_a_64k_limit_and_no_redirect_or_origin_escape(self):
        self.response(page([{**CYCLE, "notes": "x" * 65536}]))
        with self.assertRaises(APIError) as caught:
            self.transport.request("GET", CONFIG.base_url + "/cycles", page=True)
        self.assertEqual(caught.exception.code, "invalid_response")
        self.opener.open.reset_mock()
        with self.assertRaises(APIError):
            self.transport.request("GET", "https://other.invalid/cycles", page=True, bearer="a" * 32)
        self.opener.open.assert_not_called()

    def test_real_transport_client_session_and_both_readers_work_together(self):
        identity = {**PRINCIPAL_DATA, "scopes": ["profile:read", "cycle:read", "telemetry:read"]}
        self.opener.open.side_effect = [CatalogResponse(TOKEN_DATA), CatalogResponse(identity),
                                       CatalogResponse(identity), CatalogResponse([CYCLE], meta=page([])["meta"]),
                                       CatalogResponse(identity), CatalogResponse([MEASUREMENT], meta=page([])["meta"])]
        session = APIHumanSession(APIClient(CONFIG, self.transport), lambda: 1000)
        session.sign_in("api@example.invalid", "synthetic-password")
        reader = APIMonitoring(session)
        self.assertEqual(reader.active_cycle().crop_key, "lettuce")
        self.assertEqual(reader.measurements().items[0].readings[0].value, 0)
        self.assertEqual(self.opener.open.call_args.args[0].get_header("Authorization"),
                         "Bearer " + TOKEN_DATA["access_token"])


if __name__ == "__main__":
    unittest.main()
