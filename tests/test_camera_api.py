"""Synthetic contracts only: no real passwords, API, relay, DB or camera."""
from dataclasses import replace
from email.message import Message
import io
import json
from pathlib import Path
import ssl
from threading import Event, Thread
import unittest
from unittest.mock import Mock, patch
from urllib.error import HTTPError

from config.camera_api import CameraAPIConfig, https_origin
from services.camera_api import (CameraAPI, CameraAPIError, CameraGrant,
                                 CameraPrincipal, HTTPSJSONTransport, TokenPair, _NoRedirects)
from services.camera_session import CameraSession
from config.api import APIConfig
from services.api_client import APIClient
from services.api_session import APIHumanSession
from services.api_camera_playback import APICameraPlayback


CONFIG = CameraAPIConfig("https://api.example.invalid/api/v1", "university-lab",
                         "https://relay.example.invalid")
PRINCIPAL_UUID = "a538ff9a-6e15-4c3b-bd23-81d5476ee02f"
SESSION_UUID = "43d52a99-e1ca-4691-8e3c-75f7765effa7"
KEY_UUID = "12345678-1234-4234-9234-123456789abc"
TOKEN_DATA = {
    "token_type": "Bearer", "access_token": "synthetic-access-" + "a" * 32,
    "access_expires_at": "2030-01-01T00:15:00Z",
    "refresh_token": "synthetic-refresh-" + "r" * 32, "refresh_expires_at": "2030-01-31T00:00:00Z",
}
PRINCIPAL_DATA = {
    "principal_uuid": PRINCIPAL_UUID, "principal_type": "user", "name": "API User",
    "email": "api@example.invalid", "role_key": "operator", "status_key": "active",
    "site_keys": ["university-lab"], "scopes": ["profile:read", "camera:read"],
}
GRANT_DATA = {
    "session_uuid": SESSION_UUID, "site_key": "university-lab", "transport": "webrtc-whep",
    "status": "requested", "access_token": "synthetic-media-grant-" + "m" * 32,
    "expires_at": "2030-01-01T00:05:00Z",
    "playback_url": "https://relay.example.invalid/whep/sites/university-lab/" + SESSION_UUID,
}


class SharedPlaybackTests(unittest.TestCase):
    def setUp(self):
        self.now = 1893456000.0  # Synthetic 2030-01-01 UTC.
        self.transport = Mock()
        self.transport.request.side_effect = self.respond
        self.identity = dict(PRINCIPAL_DATA)
        self.grant = dict(GRANT_DATA)
        self.client = APIClient(APIConfig(CONFIG.base_url, CONFIG.site_key), self.transport)
        self.human = APIHumanSession(self.client, clock=lambda: self.now)
        self.human.sign_in("api@example.invalid", "synthetic-password")
        self.playback = APICameraPlayback(self.human, CONFIG.relay_origin)
        self.transport.request.reset_mock()

    def respond(self, method, url, **kwargs):
        if url.endswith('/auth/token'):
            return dict(TOKEN_DATA)
        if url.endswith('/auth/refresh'):
            return {**TOKEN_DATA, 'access_token': 'synthetic-refreshed-' + 'r' * 32,
                    'access_expires_at': '2030-01-01T00:30:00Z'}
        if url.endswith('/me'):
            return dict(self.identity)
        if method == 'POST' and url.endswith('/camera-sessions'):
            return dict(self.grant)
        if method == 'DELETE' or url.endswith('/auth/logout'):
            return None
        raise AssertionError('Unexpected synthetic operation')

    def open(self):
        return self.playback.open_camera(expected_generation=self.playback.generation,
                                         expected_session_generation=self.human.generation)

    def assert_no_logout(self):
        self.assertFalse(any(call.args[1].endswith('/auth/logout') for call in self.transport.request.call_args_list))

    def test_reuses_transport_identity_and_only_closes_this_viewer(self):
        principal, generation = self.human.principal, self.human.generation
        self.assertIs(self.playback.api.transport, self.client.transport)
        grant = self.open()
        self.assertIs(self.open(), grant)
        ticket = self.playback.invalidate()
        self.assertNotIn(grant.access_token, repr(ticket))
        self.assertTrue(self.playback.cleanup(ticket))
        self.assertIsNone(self.playback.invalidate())
        self.assertEqual((self.human.principal, self.human.generation), (principal, generation))
        calls = self.transport.request.call_args_list
        self.assertEqual(sum(call.args[0] == 'POST' for call in calls), 1)
        self.assertEqual([call.args[1] for call in calls if call.args[0] == 'DELETE'],
                         [CONFIG.base_url + '/sites/' + CONFIG.site_key + '/camera-sessions/' + SESSION_UUID])
        self.assert_no_logout()

    def test_expiry_detaches_only_video_and_does_not_erase_human_identity(self):
        self.open()
        self.now += 300
        ticket = self.playback.expire_if_due()
        self.assertIsNotNone(ticket)
        self.assertFalse(self.playback.active())
        self.assertIsNotNone(self.human.principal)
        self.assertTrue(self.playback.cleanup(ticket))
        self.assertIsNone(self.playback.expire_if_due())
        self.assert_no_logout()

    def test_scope_denial_or_invalid_media_response_does_not_log_out_human(self):
        for mode in ('scope', 'media'):
            with self.subTest(mode=mode):
                self.identity = {**PRINCIPAL_DATA, 'scopes': ['profile:read']} if mode == 'scope' else dict(PRINCIPAL_DATA)
                self.grant['playback_url'] = 'https://other.invalid/whep/' + SESSION_UUID
                with self.assertRaises(CameraAPIError):
                    self.open()
                self.assertIsNotNone(self.human.principal)
                self.assertIs(self.playback.principal, self.human.principal)
                self.assert_no_logout()

    def test_unauthorized_human_is_still_invalidated_by_shared_auth_policy(self):
        def response(method, url, **kwargs):
            if url.endswith('/camera-sessions'):
                raise CameraAPIError('unauthorized')
            return self.respond(method, url, **kwargs)
        self.transport.request.side_effect = response
        with self.assertRaises(CameraAPIError):
            self.open()
        self.assertIsNone(self.human.principal)

    def test_queued_open_cancelled_before_execution_never_contacts_api(self):
        generation = self.playback.generation
        self.playback.invalidate()
        with self.assertRaises(CameraAPIError):
            self.playback.open_camera(expected_generation=generation, expected_session_generation=self.human.generation)
        self.transport.request.assert_not_called()
        self.assertIsNotNone(self.human.principal)

    def test_stop_during_create_closes_late_grant_without_revoking_human(self):
        entered, release = Event(), Event()
        errors = []
        def response(method, url, **kwargs):
            if url.endswith('/camera-sessions'):
                entered.set()
                self.assertTrue(release.wait(3))
            return self.respond(method, url, **kwargs)
        self.transport.request.side_effect = response
        def open_late():
            try:
                self.open()
            except CameraAPIError as error:
                errors.append(error.code)
        thread = Thread(target=open_late)
        thread.start()
        try:
            self.assertTrue(entered.wait(2))
            self.playback.invalidate()
        finally:
            release.set()
            thread.join(4)
        self.assertFalse(thread.is_alive())
        self.assertEqual(errors, ['cancelled'])
        self.assertFalse(self.playback.active())
        self.assertIsNotNone(self.human.principal)
        self.assertEqual(sum(call.args[0] == 'DELETE' for call in self.transport.request.call_args_list), 1)
        self.assert_no_logout()

    def test_old_cleanup_cannot_borrow_a_new_login(self):
        self.open()
        ticket = self.playback.invalidate()
        self.human.invalidate()
        self.human.sign_in('api@example.invalid', 'synthetic-password')
        self.transport.request.reset_mock()
        self.assertFalse(self.playback.cleanup(ticket))
        self.transport.request.assert_not_called()
        self.assertIsNotNone(self.human.principal)

    def test_replaced_human_context_never_reuses_old_grant(self):
        self.open()
        self.human.invalidate()
        self.human.sign_in('api@example.invalid', 'synthetic-password')
        self.grant['session_uuid'] = KEY_UUID
        self.grant['playback_url'] = CONFIG.relay_origin + '/whep/sites/' + CONFIG.site_key + '/' + KEY_UUID
        self.assertEqual(self.open().session_uuid, KEY_UUID)
        self.assert_no_logout()

    def test_client_or_configuration_replacement_rejects_without_network(self):
        self.client.config = APIConfig('https://other.invalid/api/v1', CONFIG.site_key)
        with self.assertRaises(CameraAPIError):
            self.open()
        self.transport.request.assert_not_called()

    def test_cleanup_refreshes_same_human_session_instead_of_holding_an_old_bearer(self):
        self.grant['expires_at'] = '2030-01-01T01:00:00Z'
        self.open()
        self.now += 880
        generation = self.human.generation
        self.assertTrue(self.playback.cleanup(self.playback.invalidate()))
        close = next(call for call in self.transport.request.call_args_list if call.args[0] == 'DELETE')
        self.assertTrue(close.kwargs['bearer'].startswith('synthetic-refreshed-'))
        self.assertEqual(self.human.generation, generation)
        self.assert_no_logout()


class Response(io.BytesIO):
    def __init__(self, raw=None, status=200, content_type="application/json"):
        super().__init__(raw if raw is not None else json.dumps({"data": TOKEN_DATA,
                          "meta": {"api_version": "1", "request_id": KEY_UUID}}).encode())
        self.status = status
        self.headers = Message()
        self.headers["Content-Type"] = content_type


class CameraConfigTests(unittest.TestCase):
    def test_disabled_by_default_and_requires_complete_explicit_config(self):
        self.assertIsNone(CameraAPIConfig.from_environment({}))
        with self.assertRaises(ValueError):
            CameraAPIConfig.from_environment({"HYDROBOX_CAMERA_API_BASE_URL": CONFIG.base_url})
        self.assertEqual(CameraAPIConfig.from_environment({
            "HYDROBOX_CAMERA_API_BASE_URL": CONFIG.base_url,
            "HYDROBOX_CAMERA_SITE_KEY": CONFIG.site_key,
            "HYDROBOX_CAMERA_RELAY_ORIGIN": CONFIG.relay_origin,
        }), CONFIG)

    def test_unsafe_urls_and_site_paths_fail_closed(self):
        for value in ("http://api.invalid", "https://u:p@api.invalid", "https://api.invalid?token=x",
                      "https://api.invalid#x", "https://api.invalid:bad", "https://api.invalid\\evil",
                      "https://api.invalid\n", "https://api.invalid:0", "https:///api/v1"):
            with self.subTest(url=value), self.assertRaises(ValueError):
                https_origin(value)
        for site in ("../other", "Site", "", "x/y", "x" * 65):
            with self.subTest(site=site), self.assertRaises(ValueError):
                CameraAPIConfig(CONFIG.base_url, site, CONFIG.relay_origin)
        with self.assertRaises(ValueError):
            CameraAPIConfig(CONFIG.base_url, CONFIG.site_key, CONFIG.relay_origin + "/page")

    def test_canonical_origin_handles_case_and_default_port(self):
        self.assertEqual(https_origin("https://RELAY.example.invalid:443/path"),
                         https_origin(CONFIG.relay_origin))


class CameraTransportTests(unittest.TestCase):
    def setUp(self):
        self.opener = Mock()
        self.transport = HTTPSJSONTransport(CONFIG.base_url, self.opener)

    def test_json_request_is_bounded_with_no_credentials_in_url(self):
        self.opener.open.return_value = Response()
        data = self.transport.request("POST", CONFIG.base_url + "/auth/token",
                                      payload={"password": "synthetic-password"}, bearer="synthetic")
        req = self.opener.open.call_args.args[0]
        self.assertEqual(data, TOKEN_DATA)
        self.assertNotIn("synthetic", req.full_url)
        self.assertEqual(req.get_header("Authorization"), "Bearer synthetic")
        self.assertEqual(self.opener.open.call_args.kwargs["timeout"], 8)

    def test_cross_origin_and_cleartext_send_nothing(self):
        for url in ("https://other.invalid/api/v1/me", "http://api.example.invalid/api/v1/me"):
            with self.subTest(url=url), self.assertRaises(CameraAPIError):
                self.transport.request("GET", url, bearer="synthetic")
        self.opener.open.assert_not_called()

    def test_redirect_handler_never_builds_a_followup_request(self):
        response = Mock()
        with self.assertRaises(CameraAPIError):
            _NoRedirects().redirect_request(None, response, 307, "", {}, "https://evil.invalid")
        response.close.assert_called_once()

    def test_oversized_or_non_json_response_is_rejected(self):
        responses = (Response(b"x" * 65537), Response(b"{}", content_type="text/html"),
                     Response(b'{"data":[]}'), Response(b"null"))
        for response in responses:
            with self.subTest(response=response), self.assertRaises(CameraAPIError):
                self.opener.open.return_value = response
                self.transport.request("GET", CONFIG.base_url + "/me")

    def test_no_content_204_must_really_be_empty(self):
        self.opener.open.return_value = Response(b"", 204)
        self.assertIsNone(self.transport.request("POST", CONFIG.base_url + "/auth/logout", expected=204))
        self.opener.open.return_value = Response(b"secret", 204)
        with self.assertRaises(CameraAPIError):
            self.transport.request("POST", CONFIG.base_url + "/auth/logout", expected=204)

    def test_remote_errors_and_tls_failures_never_leak_details(self):
        for error in (ssl.SSLError("private certificate secret"), TimeoutError("private-host"),
                      HTTPError(CONFIG.base_url, 401, "password sql", {}, io.BytesIO(b"PII"))):
            with self.subTest(error=type(error)):
                self.opener.open.side_effect = error
                with self.assertRaises(CameraAPIError) as caught:
                    self.transport.request("GET", CONFIG.base_url + "/me")
                self.assertNotIn("private", str(caught.exception))
                self.assertNotIn("password", str(caught.exception))

    def test_trickling_response_has_a_total_read_deadline(self):
        self.opener.open.return_value = Response()
        with patch("services.camera_api.time.monotonic", side_effect=[0, 1, 16]):
            with self.assertRaises(CameraAPIError):
                self.transport.request("GET", CONFIG.base_url + "/me")

    def test_wrong_api_version_and_metadata_are_rejected(self):
        for meta in ({"api_version": "2", "request_id": KEY_UUID},
                     {"api_version": "1", "request_id": "7"}, None):
            with self.subTest(meta=meta), self.assertRaises(CameraAPIError):
                self.opener.open.return_value = Response(json.dumps({"data": TOKEN_DATA, "meta": meta}).encode())
                self.transport.request("GET", CONFIG.base_url + "/me")

    def test_real_transport_preserves_ca_verification_and_blocks_env_proxies(self):
        transport = HTTPSJSONTransport(CONFIG.base_url)
        https_handler = next(h for h in transport._opener.handlers
                             if h.__class__.__name__ == "HTTPSHandler")
        self.assertTrue(https_handler._context.check_hostname)
        self.assertEqual(https_handler._context.verify_mode, ssl.CERT_REQUIRED)
        self.assertFalse(any(h.__class__.__name__ == "ProxyHandler"
                             for h in transport._opener.handlers))


class CameraContractTests(unittest.TestCase):
    def setUp(self):
        self.transport = Mock()
        self.api = CameraAPI(CONFIG, self.transport)

    def test_issue_refresh_logout_use_published_paths_and_distinct_tokens(self):
        self.transport.request.return_value = TOKEN_DATA
        pair = self.api.issue("api@example.invalid", "synthetic-password")
        self.assertNotIn("synthetic", repr(pair))
        call = self.transport.request.call_args
        self.assertEqual(call.args[:2], ("POST", CONFIG.base_url + "/auth/token"))
        self.assertEqual(call.kwargs["payload"]["device_name"], "HydroBox Desktop cámara")
        self.api.refresh(pair.refresh_token)
        self.assertEqual(self.transport.request.call_args.kwargs["payload"],
                         {"refresh_token": TOKEN_DATA["refresh_token"]})
        self.api.logout(pair.access_token)
        self.assertEqual(self.transport.request.call_args.kwargs["expected"], 204)

    def test_token_types_dates_and_header_injection_are_rejected(self):
        for field, value in (("token_type", "Basic"), ("access_expires_at", "2030-01-01T00:00:00"),
                             ("refresh_token", "x\r\nInjected: yes"), ("access_token", "x y")):
            with self.subTest(field=field), self.assertRaises(CameraAPIError):
                self.transport.request.return_value = {**TOKEN_DATA, field: value}
                self.api.issue("api@example.invalid", "synthetic-password")

    def test_separate_api_principal_for_both_roles_is_not_core_numeric_id(self):
        for role in ("administrator", "operator"):
            self.transport.request.return_value = {**PRINCIPAL_DATA, "role_key": role}
            principal = self.api.principal("synthetic-access")
            self.assertEqual(principal.principal_uuid, PRINCIPAL_UUID)
            self.assertNotIn("api@example", repr(principal))
        self.transport.request.return_value = {**PRINCIPAL_DATA, "principal_uuid": "7"}
        with self.assertRaises(CameraAPIError):
            self.api.principal("synthetic-access")

    def test_role_status_site_scope_and_principal_type_are_authoritative(self):
        for field, value in (("role_key", "unknown"), ("status_key", "inactive"),
                             ("site_keys", ["other"]), ("scopes", ["profile:read"]),
                             ("principal_type", "edge")):
            with self.subTest(field=field), self.assertRaises(CameraAPIError):
                self.transport.request.return_value = {**PRINCIPAL_DATA, field: value}
                self.api.principal("synthetic-access")

    def test_create_and_close_are_scoped_and_idempotent(self):
        self.transport.request.return_value = GRANT_DATA
        grant = self.api.create("synthetic-access", KEY_UUID)
        call = self.transport.request.call_args
        self.assertEqual(call.kwargs["headers"]["Idempotency-Key"], KEY_UUID)
        self.assertEqual(call.kwargs["expected"], 201)
        self.assertNotIn("synthetic", repr(grant))
        self.api.close("synthetic-access", grant.session_uuid)
        self.assertEqual(self.transport.request.call_args.args[:2],
                         ("DELETE", CONFIG.base_url + "/sites/university-lab/camera-sessions/" + SESSION_UUID))

    def test_untrusted_playback_urls_site_and_transport_never_become_grants(self):
        for field, value in (("playback_url", "https://evil.invalid/whep"),
                             ("playback_url", "http://relay.example.invalid/whep"),
                             ("playback_url", GRANT_DATA["playback_url"] + "?token=secret"),
                             ("site_key", "other"), ("transport", "mjpeg"), ("status", "expired"),
                             ("status", "live"), ("access_token", "short")):
            with self.subTest(field=field), self.assertRaises(CameraAPIError):
                self.transport.request.return_value = {**GRANT_DATA, field: value}
                self.api.create("synthetic-access", KEY_UUID)

    def test_adapter_failures_are_safe_even_with_a_custom_transport(self):
        self.transport.request.side_effect = RuntimeError("password=private SQL SELECT")
        with self.assertRaises(CameraAPIError) as caught:
            self.api.issue("api@example.invalid", "synthetic-password")
        self.assertNotIn("private", str(caught.exception))

    def test_contract_paths_match_the_canonical_manifest(self):
        path = Path(__file__).resolve().parents[2] / "Web/docs/api/openapi.json"
        if not path.is_file():
            self.skipTest("Cross-repo OpenAPI check requires the Web checkout; unit tests remain standalone.")
        manifest = json.loads(path.read_text(encoding="utf-8"))
        for path, method in (("auth/token", "post"), ("auth/refresh", "post"),
                             ("auth/logout", "post"), ("me", "get"),
                             ("sites/{site_key}/camera-sessions", "post"),
                             ("sites/{site_key}/camera-sessions/{session_uuid}", "delete")):
            self.assertIn(method, manifest["paths"]["/api/v1/" + path])
        schemas = manifest["components"]["schemas"]
        token_schema = schemas["TokenEnvelope"]["properties"]["data"]
        for fixture, schema in ((TOKEN_DATA, token_schema),
                                (PRINCIPAL_DATA, schemas["Principal"]),
                                (GRANT_DATA, schemas["CameraSession"])):
            self.assertTrue(set(schema["required"]).issubset(fixture))
            self.assertTrue(set(fixture).issubset(schema["properties"]))
            for key, value in fixture.items():
                prop = schema["properties"][key]
                if "const" in prop:
                    self.assertEqual(value, prop["const"])
                if "enum" in prop:
                    self.assertIn(value, prop["enum"])
                if "minLength" in prop:
                    self.assertGreaterEqual(len(value), prop["minLength"])


class CameraSessionTests(unittest.TestCase):
    def setUp(self):
        self.api = Mock()
        self.api.issue.return_value = TokenPair("synthetic-access", 1900, "synthetic-refresh", 10000)
        self.api.principal.return_value = CameraPrincipal(
            PRINCIPAL_UUID, "API User", "api@example.invalid", "operator",
            (CONFIG.site_key,), ("profile:read", "camera:read"))
        self.api.create.return_value = CameraGrant(SESSION_UUID, CONFIG.site_key,
                                                  GRANT_DATA["playback_url"], "synthetic-media", 1300,
                                                  "requested")
        self.now = 1000
        self.session = CameraSession(self.api, lambda: self.now)

    def sign_in(self):
        return self.session.sign_in("api@example.invalid", "synthetic-password")

    def test_login_and_camera_do_not_persist_password_or_any_file(self):
        with patch("builtins.open", side_effect=AssertionError("file access")):
            self.sign_in()
            grant = self.session.open_camera()
            self.assertEqual(grant.status, "requested")
            self.assertNotIn("synthetic-password", repr(vars(self.session)))
            self.assertNotIn("synthetic-access", repr(vars(self.session)))

    def test_open_without_a_session_cannot_mint_a_fake_bearer(self):
        with self.assertRaises(CameraAPIError):
            self.session.open_camera()
        self.api.create.assert_not_called()

    def test_logout_detaches_immediately_and_cleanup_is_separate(self):
        self.sign_in()
        self.session.open_camera()
        ticket = self.session.invalidate()
        self.assertIsNone(self.session.principal)
        self.assertIsNone(self.session._pair)
        self.assertIsNone(self.session._grant)
        self.api.close.assert_not_called()
        self.assertTrue(self.session.cleanup(ticket))
        self.api.close.assert_called_once_with("synthetic-access", SESSION_UUID)
        self.api.logout.assert_called_once_with("synthetic-access")
        self.assertNotIn("synthetic", repr(ticket))

    def test_cleanup_reports_failure_without_retaining_the_local_session(self):
        self.sign_in()
        self.session.open_camera()
        self.api.close.side_effect = CameraAPIError()
        self.api.logout.side_effect = CameraAPIError()
        self.assertFalse(self.session.cleanup(self.session.invalidate()))
        self.assertIsNone(self.session.principal)
        self.api.logout.assert_called_once()

    def test_failed_principal_check_revokes_the_new_family(self):
        self.api.principal.side_effect = CameraAPIError("forbidden")
        with self.assertRaises(CameraAPIError):
            self.sign_in()
        self.assertIsNone(self.session.principal)
        self.api.logout.assert_called_once_with("synthetic-access")

    def test_expired_pair_is_not_accepted(self):
        self.api.issue.return_value = replace(self.api.issue.return_value, access_expires_at=999)
        with self.assertRaises(CameraAPIError):
            self.sign_in()
        self.api.logout.assert_called_once()

    def test_refresh_rotates_before_open_and_rechecks_principal(self):
        self.sign_in()
        self.now = 1890
        self.api.refresh.return_value = TokenPair("rotated-access", 2800, "rotated-refresh", 12000)
        self.api.create.return_value = replace(self.api.create.return_value, expires_at=2200)
        self.session.open_camera()
        self.api.refresh.assert_called_once_with("synthetic-refresh")
        self.api.principal.assert_called_with("rotated-access")
        self.assertEqual(self.session._pair.refresh_token, "rotated-refresh")
        self.assertEqual(self.api.create.call_args.args[0], "rotated-access")

    def test_refresh_timeout_reuse_or_rejection_are_not_replayed(self):
        for code in ("unavailable", "conflict", "unauthorized"):
            with self.subTest(code=code):
                self.setUp()
                self.sign_in()
                self.now = 1890
                self.api.refresh.side_effect = CameraAPIError(code)
                with self.assertRaises(CameraAPIError):
                    self.session.open_camera()
                with self.assertRaises(CameraAPIError):
                    self.session.open_camera()
                self.api.refresh.assert_called_once()
                self.assertIsNone(self.session._pair)

    def test_create_timeout_keeps_the_same_idempotency_key_for_explicit_retry(self):
        self.sign_in()
        self.api.create.side_effect = [CameraAPIError(), self.api.create.return_value]
        with self.assertRaises(CameraAPIError):
            self.session.open_camera()
        self.session.open_camera()
        self.assertEqual(self.api.create.call_args_list[0].args[1],
                         self.api.create.call_args_list[1].args[1])

    def test_reopening_reuses_only_a_valid_grant_and_rechecks_permissions(self):
        self.sign_in()
        first = self.session.open_camera()
        self.assertIs(self.session.open_camera(), first)
        self.api.create.assert_called_once()
        self.assertEqual(self.api.principal.call_count, 3)
        self.api.principal.side_effect = CameraAPIError("forbidden")
        with self.assertRaises(CameraAPIError):
            self.session.open_camera()
        self.assertIsNone(self.session.principal)

    def test_expiry_hook_detaches_grant_and_tokens_without_network(self):
        self.sign_in()
        self.session.open_camera()
        self.assertIsNone(self.session.expire_if_due())
        self.now = 1300
        self.assertIsNotNone(self.session.expire_if_due())
        self.assertIsNone(self.session._pair)
        self.api.close.assert_not_called()

    def test_expired_grant_is_closed_before_creating_another(self):
        self.sign_in()
        self.session.open_camera()
        self.now = 1301
        self.api.create.return_value = replace(self.api.create.return_value, expires_at=1600)
        self.session.open_camera()
        self.api.close.assert_called_once_with("synthetic-access", SESSION_UUID)
        self.assertEqual(self.api.create.call_count, 2)

    def test_expired_returned_grant_is_not_stored(self):
        self.sign_in()
        self.api.create.return_value = replace(self.api.create.return_value, expires_at=999)
        with self.assertRaises(CameraAPIError):
            self.session.open_camera()
        self.assertIsNone(self.session._grant)
        self.api.close.assert_called_once()

    def test_cancelled_inflight_login_does_not_resurrect_credentials(self):
        started, release = Event(), Event()
        result = []
        def issue(*args):
            started.set()
            if not release.wait(3):
                raise AssertionError("test timeout")
            return TokenPair("late-access", 1900, "late-refresh", 10000)
        self.api.issue.side_effect = issue
        def worker():
            try:
                self.sign_in()
            except CameraAPIError as error:
                result.append(error.code)
        thread = Thread(target=worker)
        thread.start()
        try:
            self.assertTrue(started.wait(3))
            self.session.invalidate()
        finally:
            release.set()
            thread.join(3)
        self.assertFalse(thread.is_alive())
        self.assertEqual(result, ["cancelled"])
        self.assertIsNone(self.session.principal)
        self.api.logout.assert_called_once_with("late-access")

    def test_cancelled_create_closes_late_grant_and_preserves_new_generation(self):
        self.sign_in()
        def create(*args):
            self.session.invalidate()
            return CameraGrant(SESSION_UUID, CONFIG.site_key, GRANT_DATA["playback_url"],
                               "late-media", 1300, "requested")
        self.api.create.side_effect = create
        with self.assertRaises(CameraAPIError) as caught:
            self.session.open_camera()
        self.assertEqual(caught.exception.code, "cancelled")
        self.assertIsNone(self.session._grant)
        self.api.close.assert_called_once_with("synthetic-access", SESSION_UUID)

    def test_cancelled_refresh_revokes_rotated_pair_without_holding_state_lock(self):
        self.sign_in()
        self.now = 1890
        def rotate(*args):
            self.session.invalidate()
            return TokenPair("late-rotated", 2800, "late-refresh", 12000)
        self.api.refresh.side_effect = rotate
        with self.assertRaises(CameraAPIError) as caught:
            self.session.open_camera()
        self.assertEqual(caught.exception.code, "cancelled")
        self.api.logout.assert_called_once_with("late-rotated")
        self.assertIsNone(self.session._pair)

    def test_double_sign_in_does_not_abandon_the_first_family(self):
        self.sign_in()
        with self.assertRaises(CameraAPIError):
            self.sign_in()
        self.api.issue.assert_called_once()

    def test_cancel_before_worker_starts_cannot_issue_a_new_pair_or_grant(self):
        generation = self.session.generation
        self.session.invalidate()
        with self.assertRaises(CameraAPIError):
            self.session.sign_in("api@example.invalid", "synthetic", expected_generation=generation)
        with self.assertRaises(CameraAPIError):
            self.session.open_camera(expected_generation=generation)
        self.api.issue.assert_not_called()
        self.api.create.assert_not_called()

    def test_expired_refresh_requires_explicit_reauthentication(self):
        self.sign_in()
        self.now = 10000
        with self.assertRaises(CameraAPIError):
            self.session.open_camera()
        self.api.refresh.assert_not_called()
        self.assertIsNone(self.session._pair)

    def test_invalid_grant_response_revokes_unknown_remote_camera_sessions(self):
        self.sign_in()
        self.api.create.side_effect = CameraAPIError("invalid_response")
        with self.assertRaises(CameraAPIError):
            self.session.open_camera()
        self.api.logout.assert_called_once_with("synthetic-access")
        self.assertIsNone(self.session.principal)


if __name__ == "__main__":
    unittest.main()
