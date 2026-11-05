import json
from dataclasses import replace
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from urllib.error import HTTPError

from hydrobox_edge.adapters.https import HttpsCentralApi
from hydrobox_edge.config import EdgeConfig
from hydrobox_edge.config import Environment
from hydrobox_edge.domain.errors import (
    AuthenticationError,
    ConflictAdapterError,
    PermanentAdapterError,
    ProtocolViolation,
    RateLimitedError,
    TransientAdapterError,
)
from hydrobox_edge.security import InsecurePermissionsError
from hydrobox_edge.domain.local_command_registration import intent_hash
from hydrobox_edge.domain import control_authority as authority


FIXTURES = (
    Path(__file__).resolve().parents[3]
    / "protocol"
    / "sync"
    / "v1"
    / "fixtures"
    / "golden_batches.json"
)
REQUEST_ID = "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"


class FakeResponse:
    def __init__(
        self, body, *, status=200, content_type="application/json", headers=None
    ):
        self.body = body if isinstance(body, bytes) else json.dumps(body).encode("utf-8")
        self.status = status
        self.headers = {"Content-Type": content_type, **(headers or {})}

    def __enter__(self):
        return self

    def __exit__(self, *args):
        return False

    def getcode(self):
        return self.status

    def read(self, amount):
        return self.body[:amount]


class FakeOpener:
    def __init__(self, *responses):
        self.responses = list(responses)
        self.requests = []

    def open(self, request, *, timeout):
        self.requests.append((request, timeout))
        response = self.responses.pop(0)
        if isinstance(response, BaseException):
            raise response
        return response


class HttpsCentralApiTests(unittest.IsolatedAsyncioTestCase):
    def setUp(self):
        self.directory = tempfile.TemporaryDirectory()
        root = Path(self.directory.name)
        self.ca_file = root / "ca.pem"
        self.credential_file = root / "credential"
        self.ca_file.write_text("test-ca", encoding="ascii")
        self.credential_file.write_text("test-bearer-token\n", encoding="ascii")
        self.values = {
            "HYDROBOX_EDGE_SITE_ID": "university-lab",
            "HYDROBOX_EDGE_DEVICE_ID": "edge_main",
            "HYDROBOX_EDGE_ENVIRONMENT": "test",
            "HYDROBOX_EDGE_STATE_DIR": str(root / "state"),
            "HYDROBOX_EDGE_CENTRAL_API_ADAPTER": "https",
            "HYDROBOX_EDGE_API_BASE_URL": "https://api.example.invalid/base",
            "HYDROBOX_EDGE_API_CA_FILE": str(self.ca_file),
            "HYDROBOX_EDGE_API_CREDENTIAL_FILE": str(self.credential_file),
            "HYDROBOX_EDGE_API_REQUEST_TIMEOUT_SECONDS": "9",
        }
        self.batch = json.loads(FIXTURES.read_text(encoding="utf-8"))["valid"][0]["batch"]

    def tearDown(self):
        self.directory.cleanup()

    async def test_posts_a_canonical_batch_with_bounded_authenticated_request(self):
        receipts = [
            {
                "event_uuid": event["event_uuid"],
                "status": "accepted",
                "received_at": event["occurred_at"],
                "error": None,
            }
            for event in self.batch["events"]
        ]
        opener = FakeOpener(FakeResponse(_success(receipts)))
        adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
        await adapter.connect()

        result = await adapter.ingest_events(self.batch)

        self.assertEqual(result, receipts)
        request, timeout = opener.requests[0]
        self.assertEqual(request.full_url, "https://api.example.invalid/base/api/v1/sites/university-lab/sync/events")
        self.assertEqual(request.method, "POST")
        self.assertEqual(timeout, 9)
        self.assertEqual(request.get_header("Authorization"), "Bearer test-bearer-token")
        self.assertEqual(request.get_header("Idempotency-key"), self.batch["batch_uuid"])
        self.assertEqual(json.loads(request.data), self.batch)
        await adapter.close()

    def authority_change(self):
        path = Path(__file__).parents[3] / "protocol/control-authority/v1/golden_authority.json"
        value = json.loads(path.read_text())["valid"][0]["change"]
        return {**value, "site_key": "university-lab"}

    async def test_timed_history_uses_same_endpoint_and_preserves_the_duration_without_dispatch(self):
        path = Path(__file__).parents[3] / "protocol/local-command/v3/golden_registrations.json"
        for case in json.loads(path.read_bytes())["valid"]:
            for status, code in (("registered", 201), ("duplicate", 200)):
                receipt = {**case["receipt"], "status": status}
                opener = FakeOpener(FakeResponse(_success(receipt), status=code))
                adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
                await adapter.connect()
                self.assertEqual(await adapter.register_local_command(case["registration"], site_key="university-lab"), receipt)
                request, timeout = opener.requests[0]
                self.assertTrue(request.full_url.endswith('/api/v1/sites/university-lab/sync/local-commands'))
                self.assertEqual(request.get_header('Idempotency-key'), case['registration']['command_uuid'])
                self.assertEqual(json.loads(request.data), case['registration'])
                self.assertEqual(timeout, 9)
                await adapter.close()

    async def test_explicit_v2_batches_use_same_authenticated_endpoint_without_downgrade(self):
        path = Path(__file__).parents[3] / "protocol/sync/v2/fixtures/golden_batches.json"
        for case in json.loads(path.read_bytes())["valid"]:
            batch = case["batch"]
            receipts = [{"event_uuid": event["event_uuid"], "status": "accepted",
                         "received_at": event["occurred_at"], "error": None} for event in batch["events"]]
            opener = FakeOpener(FakeResponse(_success(receipts), status=202))
            adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
            await adapter.connect()
            self.assertEqual(await adapter.ingest_events(batch), receipts)
            request, timeout = opener.requests[0]
            self.assertEqual(request.full_url, "https://api.example.invalid/base/api/v1/sites/university-lab/sync/events")
            self.assertEqual(request.get_header("Authorization"), "Bearer test-bearer-token")
            self.assertEqual(request.get_header("Idempotency-key"), batch["batch_uuid"])
            self.assertEqual(json.loads(request.data), batch)
            self.assertEqual(timeout, 9)
            for version in (3, 2.0, "2"):
                with self.assertRaises(ProtocolViolation):
                    await adapter.ingest_events({**batch, "payload_version": version})
            self.assertEqual(len(opener.requests), 1)
            await adapter.close()

    async def test_authority_uses_same_tls_bearer_uuid_body_and_bounded_timeout(self):
        change = self.authority_change()
        for status, code in (("registered", 201), ("duplicate", 200)):
            receipt = {"change_uuid": change["change_uuid"], "change_hash": authority.change_hash(change),
                       "status": status, "registered_at": change["occurred_at"]}
            opener = FakeOpener(FakeResponse(_success(receipt), status=code))
            adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
            await adapter.connect()
            self.assertEqual(await adapter.register_control_authority(change), receipt)
            request, timeout = opener.requests[0]
            self.assertTrue(request.full_url.endswith("/api/v1/sites/university-lab/sync/control-authority"))
            self.assertEqual(request.get_header("Idempotency-key"), change["change_uuid"])
            self.assertEqual(request.get_header("Authorization"), "Bearer test-bearer-token")
            self.assertEqual(json.loads(request.data), change)
            self.assertEqual(timeout, 9)
            await adapter.close()

    async def test_authority_rejects_retargeting_or_invalid_contract_before_http(self):
        opener = FakeOpener()
        adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
        await adapter.connect()
        for field, value in (("site_key", "other-site"), ("device_key", "other_device"), ("hold_ms", 0.0)):
            with self.assertRaises(ProtocolViolation):
                await adapter.register_control_authority({**self.authority_change(), field: value})
        self.assertEqual(opener.requests, [])
        await adapter.close()

    async def test_authority_rejects_mismatched_receipt_or_http_status(self):
        change = self.authority_change()
        receipt = {"change_uuid": change["change_uuid"], "change_hash": authority.change_hash(change),
                   "status": "registered", "registered_at": change["occurred_at"]}
        for body, code in (({**receipt, "change_hash": "0" * 64}, 201), (receipt, 200), ({**receipt, "extra": 1}, 201)):
            opener = FakeOpener(FakeResponse(_success(body), status=code))
            adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
            await adapter.connect()
            with self.assertRaises(ProtocolViolation):
                await adapter.register_control_authority(change)
            await adapter.close()

    async def test_authority_preserves_transport_failure_categories_without_replay(self):
        for code, expected in ((401, AuthenticationError), (403, AuthenticationError), (409, ConflictAdapterError),
                               (422, PermanentAdapterError), (429, RateLimitedError), (503, TransientAdapterError)):
            opener = FakeOpener(HTTPError("https://example.invalid", code, "not logged", {"Retry-After": "12"}, None))
            adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
            await adapter.connect()
            with self.assertRaises(expected):
                await adapter.register_control_authority(self.authority_change())
            self.assertEqual(len(opener.requests), 1)
            await adapter.close()

    def registration(self):
        path = Path(__file__).parents[3] / "protocol/local-command/v1/golden_registrations.json"
        return json.loads(path.read_text(encoding="utf-8"))["valid"][1]["registration"]

    async def test_registers_local_fact_with_same_tls_auth_and_original_uuid(self):
        registration = self.registration()
        for status, code in (("registered", 201), ("duplicate", 200)):
            receipt = {"command_uuid": registration["command_uuid"], "status": status,
                       "intent_hash": intent_hash(registration), "registered_at": registration["admitted_at"]}
            opener = FakeOpener(FakeResponse(_success(receipt), status=code))
            adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
            await adapter.connect()
            self.assertEqual(await adapter.register_local_command(registration, site_key="university-lab"), receipt)
            request, timeout = opener.requests[0]
            self.assertTrue(request.full_url.endswith("/api/v1/sites/university-lab/sync/local-commands"))
            self.assertEqual(request.get_header("Idempotency-key"), registration["command_uuid"])
            self.assertEqual(request.get_header("Authorization"), "Bearer test-bearer-token")
            self.assertEqual(timeout, 9)
            self.assertEqual(json.loads(request.data), registration)
            await adapter.close()

    def calendar_registration(self):
        path = Path(__file__).parents[3] / "protocol/local-command/v2/golden_registrations.json"
        return json.loads(path.read_bytes())["valid"][0]["registration"]

    async def test_calendar_fact_uses_same_endpoint_and_preserves_original_microseconds(self):
        from hydrobox_edge.domain import automation_registration as calendar
        registration = self.calendar_registration()
        for status, code in (("registered", 201), ("duplicate", 200)):
            receipt = {"command_uuid": registration["command_uuid"], "status": status,
                       "intent_hash": calendar.intent_hash(registration), "registered_at": "2026-11-04T12:00:00.001Z"}
            opener = FakeOpener(FakeResponse(_success(receipt), status=code))
            adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
            await adapter.connect()
            self.assertEqual(await adapter.register_local_command(registration, site_key="university-lab"), receipt)
            request, timeout = opener.requests[0]
            self.assertTrue(request.full_url.endswith("/api/v1/sites/university-lab/sync/local-commands"))
            self.assertEqual(request.get_header("Idempotency-key"), registration["command_uuid"])
            self.assertEqual(request.get_header("Authorization"), "Bearer test-bearer-token")
            self.assertEqual(json.loads(request.data), registration)
            self.assertEqual(timeout, 9)
            await adapter.close()

    async def test_calendar_fact_rejects_unknown_version_and_wrong_scope_before_http(self):
        from copy import deepcopy
        value = self.calendar_registration()
        opener = FakeOpener()
        adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
        await adapter.connect()
        for path, replacement in (("schema", "hydrobox.local-command-registration.v3"),
                                  ("schema", "hydrobox.local-command-registration.v1"),
                                  ("device_key", "another_edge"), ("target_state", True)):
            changed = deepcopy(value)
            changed[path] = replacement
            with self.subTest(field=path, value=replacement), self.assertRaises(ProtocolViolation):
                await adapter.register_local_command(changed, site_key="university-lab")
        with self.assertRaises(ProtocolViolation):
            await adapter.register_local_command(value, site_key="other-site")
        self.assertEqual(opener.requests, [])
        await adapter.close()

    async def test_calendar_fact_rejects_unbound_receipts_and_never_retries_or_downgrades(self):
        from hydrobox_edge.domain import automation_registration as calendar
        value = self.calendar_registration()
        receipt = {"command_uuid": value["command_uuid"], "status": "registered",
                   "intent_hash": calendar.intent_hash(value), "registered_at": "2026-11-04T12:00:00.001Z"}
        for body, status in (({**receipt, "intent_hash": "0" * 64}, 201), (receipt, 200),
                             ({**receipt, "command_uuid": value["actor"]["execution_uuid"]}, 201),
                             ({**receipt, "registered_at": value["admitted_at"]}, 201),
                             ({**receipt, "status": "accepted"}, 201),
                             ({**receipt, "acknowledged": True}, 201)):
            opener = FakeOpener(FakeResponse(_success(body), status=status))
            adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
            await adapter.connect()
            with self.assertRaises(ProtocolViolation):
                await adapter.register_local_command(value, site_key="university-lab")
            self.assertEqual(len(opener.requests), 1)
            await adapter.close()
        for code, expected in ((409, ConflictAdapterError), (422, PermanentAdapterError),
                               (503, TransientAdapterError)):
            opener = FakeOpener(HTTPError("https://example.invalid", code, "not logged", {}, None))
            adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
            await adapter.connect()
            with self.assertRaises(expected):
                await adapter.register_local_command(value, site_key="university-lab")
            self.assertEqual(len(opener.requests), 1)
            self.assertEqual(json.loads(opener.requests[0][0].data), value)
            await adapter.close()

    async def test_calendar_fake_keeps_original_receipt_and_conflicting_uuid(self):
        from copy import deepcopy
        from hydrobox_edge.adapters.simulation.central_api import FakeCentralApi
        from hydrobox_edge.domain import automation_registration as calendar
        value = self.calendar_registration()
        api = FakeCentralApi()
        await api.connect()
        receipt = await api.register_local_command(value, site_key="university-lab")
        calendar.validate_receipt(receipt, registration=value)
        duplicate = await api.register_local_command(deepcopy(value), site_key="university-lab")
        self.assertEqual(duplicate, {**receipt, "status": "duplicate"})
        changed = deepcopy(value)
        changed["target_state"] = 1 - value["target_state"]
        with self.assertRaises(ConflictAdapterError):
            await api.register_local_command(changed, site_key="university-lab")
        self.assertEqual(api.registration_calls[:2], [value, value])
        await api.close()

    async def test_local_fact_cannot_be_retargeted_before_http(self):
        opener = FakeOpener()
        adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
        await adapter.connect()
        with self.assertRaises(ProtocolViolation):
            await adapter.register_local_command(self.registration(), site_key="other-site")
        registration = self.registration()
        registration["device_key"] = "other_device"
        with self.assertRaises(ProtocolViolation):
            await adapter.register_local_command(registration, site_key="university-lab")
        self.assertEqual(opener.requests, [])
        await adapter.close()

    async def test_local_fact_requires_bound_receipt_and_correct_http_status(self):
        registration = self.registration()
        receipt = {"command_uuid": registration["command_uuid"], "status": "registered",
                   "intent_hash": intent_hash(registration), "registered_at": registration["admitted_at"]}
        for body, status in (({**receipt, "intent_hash": "0" * 64}, 201), (receipt, 200),
                             ({**receipt, "status": "accepted"}, 201)):
            opener = FakeOpener(FakeResponse(_success(body), status=status))
            adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
            await adapter.connect()
            with self.assertRaises(ProtocolViolation):
                await adapter.register_local_command(registration, site_key="university-lab")
            await adapter.close()

    async def test_local_fact_preserves_auth_conflict_and_retry_after_categories(self):
        for code, error_type in ((401, AuthenticationError), (403, AuthenticationError),
                                 (409, ConflictAdapterError), (422, PermanentAdapterError),
                                 (429, RateLimitedError), (503, TransientAdapterError)):
            opener = FakeOpener(HTTPError("https://example.invalid", code, "not logged", {"Retry-After": "12"}, None))
            adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
            await adapter.connect()
            with self.assertRaises(error_type) as caught:
                await adapter.register_local_command(self.registration(), site_key="university-lab")
            if code == 429:
                self.assertEqual(caught.exception.retry_after_seconds, 12)
            self.assertEqual(len(opener.requests), 1)
            await adapter.close()

    async def test_fetches_a_scoped_command_page_and_preserves_opaque_cursor(self):
        command = json.loads(
            (Path(__file__).resolve().parents[3] / "protocol" / "mqtt" / "v1" / "fixtures" / "golden_messages.json").read_text(encoding="utf-8")
        )["valid"][0]["payload"]
        cursor = "opaque+/cursor=="
        opener = FakeOpener(
            FakeResponse(_success([command], has_more=False, next_cursor="terminal-cursor"))
        )
        adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
        await adapter.connect()

        items, next_cursor = await adapter.fetch_commands(cursor)

        self.assertEqual(items, [command])
        self.assertEqual(next_cursor, "terminal-cursor")
        request, _ = opener.requests[0]
        self.assertIn("limit=100", request.full_url)
        self.assertIn("cursor=opaque%2B%2Fcursor%3D%3D", request.full_url)

    async def test_fetches_and_validates_a_versioned_smart_rule_snapshot(self):
        revision = "a" * 64
        rule = _smart_rule()
        opener = FakeOpener(
            FakeResponse(
                _smart_rule_success([rule], revision=revision, next_cursor="opaque+/next=="),
                headers={"ETag": f'"{revision}"'},
            ),
            FakeResponse(
                _smart_rule_success([], revision=revision, next_cursor=None),
                headers={"ETag": f'"{revision}"'},
            ),
        )
        adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
        await adapter.connect()

        first = await adapter.fetch_smart_rules(None, None)
        second = await adapter.fetch_smart_rules(first.next_cursor, None)

        self.assertEqual(first.items, [rule])
        self.assertEqual(first.revision, revision)
        self.assertEqual(second.items, [])
        self.assertIsNone(second.next_cursor)
        self.assertIn("cursor=opaque%2B%2Fnext%3D%3D", opener.requests[1][0].full_url)

    async def test_uses_revision_etag_and_accepts_not_modified_without_json(self):
        revision = "b" * 64
        opener = FakeOpener(FakeResponse(b"", status=304, content_type="text/plain"))
        adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
        await adapter.connect()

        page = await adapter.fetch_smart_rules(None, revision)

        self.assertTrue(page.not_modified)
        self.assertEqual(page.revision, revision)
        self.assertEqual(
            opener.requests[0][0].get_header("If-none-match"), f'"{revision}"'
        )

    async def test_rejects_invalid_smart_rule_snapshot_metadata_and_etag(self):
        revision = "c" * 64
        opener = FakeOpener(
            FakeResponse(
                _smart_rule_success([_smart_rule()], revision=revision, next_cursor=None),
                headers={"ETag": '"' + "d" * 64 + '"'},
            )
        )
        adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=opener)
        await adapter.connect()

        with self.assertRaisesRegex(ProtocolViolation, "ETag"):
            await adapter.fetch_smart_rules(None, None)

    async def test_retries_a_smart_rule_snapshot_that_changed_during_pagination(self):
        error = HTTPError(
            "https://api.example.invalid", 409, "snapshot changed", {}, None
        )
        adapter = HttpsCentralApi(
            EdgeConfig.from_environment(self.values), opener=FakeOpener(error)
        )
        await adapter.connect()

        with self.assertRaisesRegex(TransientAdapterError, "snapshot_changed"):
            await adapter.fetch_smart_rules("opaque-cursor", None)

    async def test_classifies_http_failures_without_exposing_response_bodies(self):
        cases = [
            (401, AuthenticationError),
            (403, AuthenticationError),
            (409, ConflictAdapterError),
            (429, RateLimitedError),
            (503, TransientAdapterError),
            (422, PermanentAdapterError),
        ]
        for status, expected in cases:
            with self.subTest(status=status):
                error = HTTPError(
                    "https://api.example.invalid",
                    status,
                    "unsafe remote detail",
                    {"Retry-After": "1200"},
                    None,
                )
                adapter = HttpsCentralApi(
                    EdgeConfig.from_environment(self.values), opener=FakeOpener(error)
                )
                await adapter.connect()
                with self.assertRaises(expected) as raised:
                    await adapter.fetch_commands(None)
                self.assertNotIn("unsafe", str(raised.exception))
                if status == 429:
                    self.assertEqual(raised.exception.retry_after_seconds, 900)

    async def test_rejects_malformed_responses_and_noncanonical_uploads(self):
        malformed = FakeOpener(FakeResponse({"data": [], "meta": {}}, content_type="text/plain"))
        adapter = HttpsCentralApi(EdgeConfig.from_environment(self.values), opener=malformed)
        await adapter.connect()
        with self.assertRaisesRegex(ProtocolViolation, "not JSON"):
            await adapter.fetch_commands(None)

        invalid = dict(self.batch, device_key="edge_other")
        with self.assertRaisesRegex(ProtocolViolation, "identity"):
            await adapter.ingest_events(invalid)
        with self.assertRaisesRegex(ProtocolViolation, "canonical batch"):
            await adapter.sync_batch([])

    async def test_credentials_are_loaded_only_on_connect_and_fail_closed(self):
        config = EdgeConfig.from_environment(self.values)
        adapter = HttpsCentralApi(config, opener=FakeOpener())
        self.credential_file.write_text("invalid token with spaces", encoding="ascii")
        with self.assertRaisesRegex(PermanentAdapterError, "credential_invalid"):
            await adapter.connect()
        self.assertEqual(adapter._credential, None)

    async def test_production_rejects_insecure_credential_permissions(self):
        config = replace(
            EdgeConfig.from_environment(self.values),
            environment=Environment.PRODUCTION,
        )
        adapter = HttpsCentralApi(config, opener=FakeOpener())

        with patch(
            "hydrobox_edge.adapters.https.central_api.require_private_file",
            side_effect=InsecurePermissionsError("unsafe"),
        ), self.assertRaisesRegex(
            PermanentAdapterError, "credential_file_permissions"
        ):
            await adapter.connect()


def _success(data, *, has_more=None, next_cursor=None):
    meta = {"api_version": "1", "request_id": REQUEST_ID}
    if has_more is not None:
        meta.update({"has_more": has_more, "next_cursor": next_cursor})
    return {"data": data, "meta": meta}


def _smart_rule_success(data, *, revision, next_cursor):
    return {
        "data": data,
        "meta": {
            "api_version": "1",
            "request_id": REQUEST_ID,
            "has_more": next_cursor is not None,
            "next_cursor": next_cursor,
            "revision": revision,
        },
    }


def _smart_rule():
    return {
        "rule_uuid": "11111111-1111-4111-8111-111111111111",
        "version": 1,
        "sensor_key": "air_temperature",
        "direction": "above",
        "threshold": 30.0,
        "hysteresis": 2.0,
        "debounce_seconds": 30,
        "cooldown_seconds": 300,
        "freshness_seconds": 60,
        "priority": 50,
        "actuator_key": "ventilation_fan",
        "actuator_type": "fan",
        "active_state": 1,
        "inactive_state": 0,
        "is_enabled": True,
    }


if __name__ == "__main__":
    unittest.main()
