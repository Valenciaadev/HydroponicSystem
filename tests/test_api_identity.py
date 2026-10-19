"""Shared Desktop API identity: synthetic credentials, no DB/server/media."""
from dataclasses import replace
import json
from threading import Event, Thread
import unittest
from unittest.mock import Mock, patch

from config.api import APIConfig
from services.api_client import APIClient, APIError, APIPrincipal, HTTPSJSONTransport, TokenPair
from services.api_session import APIHumanSession
from services.camera_api import CameraAPI, CameraAPIError, CameraPrincipal
from services.camera_session import CameraSession
from tests.test_camera_api import CONFIG, KEY_UUID, PRINCIPAL_DATA, Response, TOKEN_DATA


class SharedAPIClientTests(unittest.TestCase):
    def setUp(self):
        self.config = APIConfig(CONFIG.base_url, CONFIG.site_key)
        self.transport = Mock()
        self.api = APIClient(self.config, self.transport)

    def test_identity_config_needs_no_camera_or_relay(self):
        self.assertIsNone(APIConfig.from_environment({}))
        self.assertEqual(APIConfig.from_environment({
            "HYDROBOX_API_BASE_URL": CONFIG.base_url,
            "HYDROBOX_API_SITE_KEY": CONFIG.site_key,
        }), self.config)
        for env in ({"HYDROBOX_API_BASE_URL": CONFIG.base_url},
                    {"HYDROBOX_API_SITE_KEY": CONFIG.site_key}):
            with self.subTest(env=env), self.assertRaises(ValueError):
                APIConfig.from_environment(env)

    def test_no_implicit_camera_settings_or_core_identity_fallback(self):
        self.assertIsNone(APIConfig.from_environment({
            "HYDROBOX_CAMERA_API_BASE_URL": CONFIG.base_url,
            "HYDROBOX_CAMERA_SITE_KEY": CONFIG.site_key,
        }))
        for site in (1, "", "../other", "Other", "x/y"):
            with self.subTest(site=site), self.assertRaises(ValueError):
                APIConfig(CONFIG.base_url, site)

    def test_http_credentials_query_and_invalid_base_are_rejected(self):
        for url in ("http://api.invalid/api/v1", "https://u:p@api.invalid/api/v1",
                    CONFIG.base_url + "?token=private", "https://api.invalid/v2"):
            with self.subTest(url=url), self.assertRaises(ValueError):
                APIConfig(url, CONFIG.site_key)

    def test_general_issue_has_desktop_not_camera_device_name(self):
        self.transport.request.return_value = TOKEN_DATA
        pair = self.api.issue("api@example.invalid", "synthetic-password")
        call = self.transport.request.call_args
        self.assertEqual(call.args, ("POST", CONFIG.base_url + "/auth/token"))
        self.assertEqual(call.kwargs["payload"]["device_name"], "HydroBox Desktop")
        self.assertEqual(pair.access_token, TOKEN_DATA["access_token"])
        self.assertNotIn("synthetic", repr(pair))

    def test_profile_does_not_require_camera_permission(self):
        self.transport.request.return_value = {**PRINCIPAL_DATA, "scopes": ["profile:read"]}
        principal = self.api.principal("synthetic-access")
        self.assertIsInstance(principal, APIPrincipal)
        self.assertEqual(principal.scopes, ("profile:read",))
        self.assertEqual(principal.principal_uuid, PRINCIPAL_DATA["principal_uuid"])
        self.assertFalse(hasattr(principal, "id"))
        self.assertNotIn(PRINCIPAL_DATA["email"], repr(principal))
        with self.assertRaises(APIError):
            CameraAPI(CONFIG, self.transport).principal("synthetic-access")

    def test_camera_uses_same_client_types_not_another_auth_stack(self):
        self.assertIs(CameraAPIError, APIError)
        self.assertIs(CameraPrincipal, APIPrincipal)
        self.assertIs(CameraAPI.issue, APIClient.issue)
        self.assertIs(CameraAPI.refresh, APIClient.refresh)
        self.assertIs(CameraAPI.logout, APIClient.logout)
        self.assertIs(CameraSession.sign_in, APIHumanSession.sign_in)
        self.assertIs(CameraSession.invalidate, APIHumanSession.invalidate)

    def test_role_site_status_type_and_profile_scope_are_server_authoritative(self):
        for key, value in (("role_key", "unknown"), ("status_key", "inactive"),
                           ("site_keys", ["other"]), ("principal_type", "edge"),
                           ("scopes", ["camera:read"])):
            self.transport.request.return_value = {**PRINCIPAL_DATA, key: value}
            with self.subTest(key=key), self.assertRaises(APIError) as caught:
                self.api.principal("synthetic-access")
            self.assertEqual(caught.exception.code, "forbidden")

    def test_numeric_uuid_and_malformed_scope_or_site_are_not_accepted(self):
        for key, value in (("principal_uuid", "7"), ("scopes", "profile:read"),
                           ("scopes", ["profile:read", None]),
                           ("site_keys", [CONFIG.site_key, "bad\nsite"])):
            self.transport.request.return_value = {**PRINCIPAL_DATA, key: value}
            with self.subTest(key=key), self.assertRaises(APIError):
                self.api.principal("synthetic-access")

    def test_refresh_logout_and_me_keep_the_existing_api_contract(self):
        self.transport.request.return_value = TOKEN_DATA
        self.api.refresh("synthetic-refresh")
        self.assertEqual(self.transport.request.call_args.args,
                         ("POST", CONFIG.base_url + "/auth/refresh"))
        self.assertEqual(self.transport.request.call_args.kwargs["payload"],
                         {"refresh_token": "synthetic-refresh"})
        self.transport.request.return_value = PRINCIPAL_DATA
        self.api.principal("synthetic-access")
        self.assertEqual(self.transport.request.call_args.args,
                         ("GET", CONFIG.base_url + "/me"))
        self.api.logout("synthetic-access")
        self.assertEqual(self.transport.request.call_args.args,
                         ("POST", CONFIG.base_url + "/auth/logout"))
        self.assertEqual(self.transport.request.call_args.kwargs["expected"], 204)

    def test_injected_transport_errors_do_not_expose_credentials(self):
        self.transport.request.side_effect = RuntimeError("password=private SQL")
        with self.assertRaises(APIError) as caught:
            self.api.issue("api@example.invalid", "synthetic-password")
        self.assertNotIn("private", str(caught.exception))
        self.transport.request.assert_called_once()


class SharedAPISessionTests(unittest.TestCase):
    def setUp(self):
        self.now = 1000
        self.api = Mock()
        self.api.issue.return_value = TokenPair("synthetic-access", 1900,
                                               "synthetic-refresh", 10000)
        self.identity = APIPrincipal(PRINCIPAL_DATA["principal_uuid"], "API User",
                                     "api@example.invalid", "operator",
                                     (CONFIG.site_key,), ("profile:read",))
        self.api.principal.return_value = self.identity
        self.api.refresh.return_value = TokenPair("rotated-access", 2800,
                                                 "rotated-refresh", 12000)
        self.session = APIHumanSession(self.api, lambda: self.now)

    def sign_in(self):
        return self.session.sign_in("api@example.invalid", "synthetic-password")

    def test_login_keeps_no_password_file_or_numeric_core_actor(self):
        with patch("builtins.open", side_effect=AssertionError("file access")):
            self.assertIs(self.sign_in(), self.identity)
            self.assertIs(self.session.refresh_identity(), self.identity)
        self.assertNotIn("synthetic-password", repr(vars(self.session)))
        self.assertNotIn("synthetic-access", repr(vars(self.session)))
        self.api.refresh.assert_not_called()
        self.api.create.assert_not_called()

    def test_no_session_and_expired_generation_cannot_access_me(self):
        with self.assertRaises(APIError):
            self.session.refresh_identity()
        generation = self.session.generation
        self.session.invalidate()
        with self.assertRaises(APIError):
            self.session.sign_in("api@example.invalid", "synthetic",
                                 expected_generation=generation)
        self.api.issue.assert_not_called()
        self.api.principal.assert_not_called()

    def test_duplicate_login_cannot_replace_or_abandon_a_token_family(self):
        self.sign_in()
        with self.assertRaises(APIError):
            self.sign_in()
        self.api.issue.assert_called_once()

    def test_logout_detaches_locally_without_network_and_returns_private_ticket(self):
        self.sign_in()
        generation = self.session.generation
        ticket = self.session.invalidate()
        self.assertIsNone(self.session.principal)
        self.assertEqual(self.session.generation, generation + 1)
        self.api.logout.assert_not_called()
        self.assertNotIn("synthetic", repr(ticket))
        self.assertTrue(self.session.cleanup(ticket))
        self.api.logout.assert_called_once_with("synthetic-access")

    def test_cleanup_failure_is_reported_not_retried_or_restored(self):
        self.sign_in()
        self.api.logout.side_effect = APIError()
        self.assertFalse(self.session.cleanup(self.session.invalidate()))
        self.assertIsNone(self.session.principal)
        self.api.logout.assert_called_once()

    def test_failed_me_after_issue_revokes_new_family(self):
        self.api.principal.side_effect = APIError("forbidden")
        with self.assertRaises(APIError):
            self.sign_in()
        self.api.logout.assert_called_once_with("synthetic-access")
        self.assertIsNone(self.session.principal)

    def test_refresh_expiry_not_access_expiry_detaches_in_timer_without_io(self):
        self.sign_in()
        self.now = 1900
        self.assertIsNone(self.session.expire_if_due())
        self.now = 10000
        ticket = self.session.expire_if_due()
        self.assertIsNotNone(ticket)
        self.assertIsNone(self.session.principal)
        self.api.refresh.assert_not_called()
        self.api.logout.assert_not_called()

    def test_refresh_then_me_updates_same_identity_role_and_scopes(self):
        self.sign_in()
        self.now = 1890
        latest = replace(self.identity, role_key="administrator",
                         scopes=("profile:read", "command:write"))
        self.api.principal.return_value = latest
        self.assertIs(self.session.refresh_identity(), latest)
        self.api.refresh.assert_called_once_with("synthetic-refresh")
        self.api.principal.assert_called_with("rotated-access")
        self.assertEqual(self.session._pair.refresh_token, "rotated-refresh")

    def test_same_uuid_role_downgrade_is_not_overridden_by_old_local_role(self):
        self.api.principal.return_value = replace(self.identity, role_key="administrator")
        self.sign_in()
        self.api.principal.return_value = self.identity
        self.assertEqual(self.session.refresh_identity().role_key, "operator")

    def test_changed_uuid_is_not_mapped_by_same_email(self):
        self.sign_in()
        self.api.principal.return_value = replace(
            self.identity, principal_uuid="aaaaaaaa-bbbb-4ccc-8ddd-eeeeeeeeeeee")
        with self.assertRaises(APIError) as caught:
            self.session.refresh_identity()
        self.assertEqual(caught.exception.code, "unauthorized")
        self.assertIsNone(self.session.principal)
        self.api.logout.assert_called_once()

    def test_expired_refresh_and_invalid_rotated_pair_fail_closed(self):
        for now, pair in ((10000, self.api.refresh.return_value),
                          (1890, TokenPair("bad-access", 1500, "bad-refresh", 10000))):
            with self.subTest(now=now):
                self.setUp()
                self.sign_in()
                self.now = now
                self.api.refresh.return_value = pair
                with self.assertRaises(APIError):
                    self.session.refresh_identity()
                self.assertIsNone(self.session.principal)

    def test_expiry_during_me_cannot_publish_a_stale_login(self):
        def principal(*args):
            self.now = 1900
            return self.identity
        self.api.principal.side_effect = principal
        with self.assertRaises(APIError):
            self.sign_in()
        self.assertIsNone(self.session.principal)
        self.api.logout.assert_called_once_with("synthetic-access")

    def test_expiry_during_me_cannot_authorize_an_expired_pair(self):
        self.sign_in()
        def principal(*args):
            self.now = 1900
            return self.identity
        self.api.principal.side_effect = principal
        with self.assertRaises(APIError):
            self.session.refresh_identity()
        self.assertIsNone(self.session.principal)

    def test_refresh_timeout_reuse_and_rejection_are_never_replayed(self):
        for code in ("unavailable", "conflict", "unauthorized", "invalid_response"):
            with self.subTest(code=code):
                self.setUp()
                self.sign_in()
                self.now = 1890
                self.api.refresh.side_effect = APIError(code)
                for _ in range(2):
                    with self.assertRaises(APIError):
                        self.session.refresh_identity()
                self.api.refresh.assert_called_once()
                self.assertIsNone(self.session.principal)

    def test_transient_me_failure_does_not_reissue_login_or_replay_refresh(self):
        self.sign_in()
        self.api.principal.side_effect = APIError("unavailable")
        with self.assertRaises(APIError):
            self.session.refresh_identity()
        self.assertIs(self.session.principal, self.identity)
        self.api.issue.assert_called_once()
        self.api.refresh.assert_not_called()
        self.api.logout.assert_not_called()

    def test_permission_revocation_after_refresh_detaches_rotated_family(self):
        self.sign_in()
        self.now = 1890
        self.api.principal.side_effect = APIError("forbidden")
        with self.assertRaises(APIError):
            self.session.refresh_identity()
        self.assertIsNone(self.session.principal)
        self.api.logout.assert_called_once_with("rotated-access")

    def test_cancelled_login_cannot_resurrect_pair(self):
        def issue(*args):
            self.session.invalidate()
            return self.api.issue.return_value
        self.api.issue.side_effect = issue
        with self.assertRaises(APIError):
            self.sign_in()
        self.assertIsNone(self.session.principal)
        self.api.logout.assert_called_once_with("synthetic-access")

    def test_cancelled_me_does_not_resurrect_a_generation(self):
        self.sign_in()
        def invalidate(*args):
            self.session.invalidate()
            return self.identity
        self.api.principal.side_effect = invalidate
        with self.assertRaises(APIError) as caught:
            self.session.refresh_identity()
        self.assertEqual(caught.exception.code, "cancelled")
        self.assertIsNone(self.session.principal)
        self.api.logout.assert_not_called()

    def test_cancelled_refresh_cleans_rotated_pair_without_deadlock(self):
        self.sign_in()
        self.now = 1890
        def rotate(*args):
            self.session.invalidate()
            return self.api.refresh.return_value
        self.api.refresh.side_effect = rotate
        with self.assertRaises(APIError) as caught:
            self.session.refresh_identity()
        self.assertEqual(caught.exception.code, "cancelled")
        self.api.logout.assert_called_once_with("rotated-access")
        self.assertIsNone(self.session.principal)

    def test_two_workers_share_one_rotation(self):
        self.sign_in()
        self.now = 1890
        started, release, second_started = Event(), Event(), Event()
        results, errors = [], []
        def rotate(*args):
            started.set()
            if not release.wait(3):
                raise AssertionError("test timeout")
            return self.api.refresh.return_value
        self.api.refresh.side_effect = rotate
        def worker(second=False):
            if second:
                second_started.set()
            try:
                results.append(self.session.refresh_identity())
            except Exception as error:
                errors.append(error)
        first, second = Thread(target=worker), Thread(target=worker, args=(True,))
        first.start()
        try:
            self.assertTrue(started.wait(3))
            second.start()
            self.assertTrue(second_started.wait(3))
        finally:
            release.set()
            first.join(3)
            if second.ident is not None:
                second.join(3)
        self.assertFalse(first.is_alive())
        self.assertFalse(second.is_alive())
        self.assertEqual(errors, [])
        self.assertEqual(results, [self.identity, self.identity])
        self.api.refresh.assert_called_once_with("synthetic-refresh")


class SharedIdentityTransportTests(unittest.TestCase):
    """Exercise the real adapter/session with controlled HTTPS responses."""
    def setUp(self):
        self.config = APIConfig(CONFIG.base_url, CONFIG.site_key)
        self.opener = Mock()
        self.api = APIClient(self.config, HTTPSJSONTransport(self.config.base_url, self.opener))
        self.now = 1000
        self.session = APIHumanSession(self.api, lambda: self.now)

    @staticmethod
    def response(data):
        return Response(json.dumps({"data": data,
                                    "meta": {"api_version": "1", "request_id": KEY_UUID}}).encode())

    def test_one_family_login_rotation_me_and_logout_need_no_camera_or_core(self):
        identity = {**PRINCIPAL_DATA, "scopes": ["profile:read"]}
        rotated = {**TOKEN_DATA, "access_token": "rotated-" + "a" * 32,
                   "refresh_token": "rotated-" + "r" * 32,
                   "access_expires_at": "2030-01-01T00:30:00Z"}
        self.opener.open.side_effect = [self.response(TOKEN_DATA), self.response(identity),
                                       self.response(rotated), self.response(identity),
                                       Response(b"", 204)]
        self.session.sign_in("api@example.invalid", "synthetic-password")
        self.now = self.api._tokens(TOKEN_DATA).access_expires_at - 10
        self.assertEqual(self.session.refresh_identity().principal_uuid,
                         PRINCIPAL_DATA["principal_uuid"])
        self.assertTrue(self.session.cleanup(self.session.invalidate()))
        requests = [call.args[0] for call in self.opener.open.call_args_list]
        self.assertEqual([req.full_url for req in requests], [CONFIG.base_url + path for path in
                         ("/auth/token", "/me", "/auth/refresh", "/me", "/auth/logout")])
        self.assertEqual(json.loads(requests[2].data),
                         {"refresh_token": TOKEN_DATA["refresh_token"]})
        self.assertEqual(requests[4].get_header("Authorization"),
                         "Bearer " + rotated["access_token"])

    def test_wrong_site_from_real_me_refuses_login_and_revokes_family(self):
        self.opener.open.side_effect = [self.response(TOKEN_DATA),
                                       self.response({**PRINCIPAL_DATA, "site_keys": ["other"]}),
                                       Response(b"", 204)]
        with self.assertRaises(APIError) as caught:
            self.session.sign_in("api@example.invalid", "synthetic-password")
        self.assertEqual(caught.exception.code, "forbidden")
        self.assertIsNone(self.session.principal)
        self.assertEqual(self.opener.open.call_args.args[0].full_url,
                         CONFIG.base_url + "/auth/logout")


if __name__ == "__main__":
    unittest.main()
