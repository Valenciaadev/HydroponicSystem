"""Synthetic API selection + Qt worker checks; no DB or live credentials."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from copy import deepcopy
from dataclasses import FrozenInstanceError, replace
from threading import Event, get_ident
import time
import unittest
from unittest.mock import Mock, patch

from PyQt5.QtCore import QCoreApplication, QEvent
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from controllers.api_crop_selection_controller import APICropSelectionController
from services.api_client import APIClient, APIError, HTTPSJSONTransport, _expiry
from services.api_crop_selection import APICropSelection
from services.api_session import APIHumanSession
from tests.test_api_catalogs import CatalogResponse
from tests.test_api_monitoring import CONFIG, CYCLE, OTHER_UUID, page
from tests.test_camera_api import PRINCIPAL_DATA, TOKEN_DATA


SELECTED = {**CYCLE, "cycle_uuid": OTHER_UUID, "crop_key": "basil"}


class SelectionFixture:
    def __init__(self):
        self.transport = Mock()
        self.client = APIClient(CONFIG, self.transport)
        self.identity = {**PRINCIPAL_DATA, "role_key": "administrator",
                         "scopes": ["profile:read", "cycle:read", "cycle:write"]}
        self.now = 1000
        self.session = APIHumanSession(self.client, lambda: self.now)
        self.transport.request.side_effect = self.request
        self.response = deepcopy(SELECTED)
        self.current = deepcopy(CYCLE)
        self.post_hook = self.get_hook = None
        self.threads = []
        self.session.sign_in("api@example.invalid", "synthetic-password")
        self.transport.request.reset_mock()
        self.threads.clear()
        self.service = APICropSelection(self.session)

    def request(self, method, url, **kwargs):
        self.threads.append(get_ident())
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
        if method == "POST" and url == CONFIG.base_url + "/sites/university-lab/crop-selection":
            if self.post_hook:
                return self.post_hook()
            self.current = deepcopy(self.response)
            return self.response
        if method == "GET" and url == CONFIG.base_url + "/sites/university-lab/cycles":
            if self.get_hook:
                return self.get_hook()
            return page([] if self.current is None else [self.current])
        raise AssertionError("Unexpected endpoint")

    def calls(self, method):
        return [call for call in self.transport.request.call_args_list
                if call.args[0] == method and "/sites/" in call.args[1]]


class CropSelectionTests(unittest.TestCase):
    def setUp(self):
        self.f = SelectionFixture()

    def test_one_post_and_automatic_active_get_share_the_same_identity(self):
        result = self.f.service.select("basil")
        self.assertEqual(result.write_status, "confirmed")
        self.assertTrue(result.reconciled)
        self.assertEqual(result.current_cycle, result.selected_cycle)
        post, get = self.f.calls("POST"), self.f.calls("GET")
        self.assertEqual(len(post), 1)
        self.assertEqual(len(get), 1)
        self.assertEqual(post[0].kwargs["payload"], {"crop_key": "basil"})
        self.assertEqual(post[0].kwargs["headers"], {"Idempotency-Key": result.idempotency_key})
        self.assertEqual(get[0].kwargs["query"], {"active": "true", "limit": 2})
        self.assertEqual(post[0].kwargs["bearer"], get[0].kwargs["bearer"])

    def test_results_are_frozen_and_do_not_expose_tokens_or_core_ids(self):
        result = self.f.service.select("basil")
        with self.assertRaises(FrozenInstanceError):
            result.write_status = "rejected"
        self.assertFalse(hasattr(result.selected_cycle, "crop_id"))
        self.assertNotIn(TOKEN_DATA["access_token"], repr(result))

    def test_reconciliation_can_show_a_newer_selection_without_changing_confirmation(self):
        self.f.get_hook = lambda: page([CYCLE])
        result = self.f.service.select("basil")
        self.assertEqual(result.selected_cycle.crop_key, "basil")
        self.assertEqual(result.current_cycle.crop_key, "lettuce")
        self.assertEqual(result.write_status, "confirmed")

    def test_empty_current_cycle_is_not_fabricated_from_the_post_response(self):
        self.f.get_hook = lambda: page([])
        result = self.f.service.select("basil")
        self.assertTrue(result.reconciled)
        self.assertIsNone(result.current_cycle)
        self.assertEqual(result.write_status, "confirmed")

    def test_timeout_after_commit_is_not_retried_or_promoted_to_confirmation_by_get(self):
        def lost_response():
            self.f.current = deepcopy(SELECTED)
            raise APIError("unavailable")
        self.f.post_hook = lost_response
        result = self.f.service.select("basil")
        self.assertEqual(result.write_status, "unconfirmed")
        self.assertEqual(result.error_code, "unavailable")
        self.assertIsNone(result.selected_cycle)
        self.assertTrue(result.reconciled)
        self.assertEqual(result.current_cycle.crop_key, "basil")
        self.assertEqual(len(self.f.calls("POST")), 1)

    def test_read_failure_does_not_deny_a_confirmed_write_or_trigger_another_post(self):
        def failed_read():
            raise APIError("unavailable")
        self.f.get_hook = failed_read
        result = self.f.service.select("basil")
        self.assertEqual(result.write_status, "confirmed")
        self.assertFalse(result.reconciled)
        self.assertEqual(result.reconcile_error_code, "unavailable")
        self.assertEqual(len(self.f.calls("POST")), 1)
        self.assertEqual(len(self.f.calls("GET")), 1)

    def test_explicit_rejection_reconciles_but_never_replays(self):
        for code in ("forbidden", "conflict"):
            with self.subTest(code=code):
                self.f = SelectionFixture()
                self.f.post_hook = lambda: (_ for _ in ()).throw(APIError(code))
                result = self.f.service.select("basil")
                self.assertEqual(result.write_status, "rejected")
                self.assertTrue(result.reconciled)
                self.assertEqual(result.current_cycle.crop_key, "lettuce")
                self.assertEqual(len(self.f.calls("POST")), 1)

    def test_unauthorized_post_detaches_session_and_does_not_read_as_another_user(self):
        self.f.post_hook = lambda: (_ for _ in ()).throw(APIError("unauthorized"))
        result = self.f.service.select("basil")
        self.assertEqual(result.write_status, "rejected")
        self.assertIsNone(self.f.session.principal)
        self.assertEqual(self.f.calls("GET"), [])
        self.assertEqual(len(self.f.calls("POST")), 1)

    def test_bad_post_body_is_uncertain_not_a_forged_success_or_rollback(self):
        for body in ({**SELECTED, "crop_key": "lettuce"}, {**SELECTED, "is_active": False},
                     {**SELECTED, "crop_id": 7}, {}, None):
            self.f.response = body
            self.f.get_hook = lambda: page([CYCLE])
            with self.subTest(body=body):
                result = self.f.service.select("basil")
                self.assertEqual(result.write_status, "unconfirmed")
                self.assertEqual(result.error_code, "invalid_response")
                self.assertTrue(result.reconciled)

    def test_invalid_crop_input_fails_before_authentication_or_mutation(self):
        for key in (1, "../other", "lettuce?site=other", "unknown"):
            with self.subTest(key=key), self.assertRaises(APIError):
                self.f.service.select(key)
        self.f.transport.request.assert_not_called()

    def test_role_and_write_scope_are_revalidated_before_post(self):
        for role, scopes in (("operator", ["profile:read", "cycle:write"]),
                             ("administrator", ["profile:read", "cycle:read"])):
            self.f.identity = {**self.f.identity, "role_key": role, "scopes": scopes}
            result = self.f.service.select("basil")
            self.assertEqual(result.write_status, "not_sent")
            self.assertEqual(result.error_code, "forbidden")
        self.assertEqual(self.f.calls("POST"), [])
        self.assertEqual(self.f.calls("GET"), [])

    def test_cancelled_generation_or_changed_configuration_does_not_send(self):
        generation = self.f.session.generation
        self.f.session.invalidate()
        result = self.f.service.select("basil", expected_generation=generation)
        self.assertEqual(result.write_status, "not_sent")
        self.f.transport.request.assert_not_called()
        self.f = SelectionFixture()
        self.f.client.config = replace(CONFIG, site_key="other-site")
        self.assertEqual(self.f.service.select("basil").write_status, "not_sent")
        self.f.transport.request.assert_not_called()

    def test_logout_during_post_strips_payload_without_claiming_rollback(self):
        def logout_in_post():
            self.f.session.invalidate()
            return deepcopy(SELECTED)
        self.f.post_hook = logout_in_post
        result = self.f.service.select("basil")
        self.assertEqual(result.write_status, "confirmed")
        self.assertIsNone(result.selected_cycle)
        self.assertIsNone(result.current_cycle)
        self.assertFalse(result.reconciled)
        self.assertEqual(self.f.calls("GET"), [])

    def test_logout_during_get_discards_both_old_account_payloads(self):
        def logout_in_get():
            self.f.session.invalidate()
            return page([SELECTED])
        self.f.get_hook = logout_in_get
        result = self.f.service.select("basil")
        self.assertEqual(result.write_status, "confirmed")
        self.assertIsNone(result.current_cycle)
        self.assertIsNone(result.selected_cycle)
        self.assertFalse(result.reconciled)

    def test_site_change_during_post_discards_payload_and_does_not_query_another_site(self):
        def change_site():
            self.f.client.config = replace(CONFIG, site_key="other-site")
            return deepcopy(SELECTED)
        self.f.post_hook = change_site
        result = self.f.service.select("basil")
        self.assertEqual(result.write_status, "confirmed")
        self.assertIsNone(result.selected_cycle)
        self.assertFalse(result.reconciled)
        self.assertEqual(self.f.calls("GET"), [])

    def test_changed_principal_uuid_cannot_write_using_the_cached_identity(self):
        self.f.identity["principal_uuid"] = OTHER_UUID
        result = self.f.service.select("basil")
        self.assertEqual(result.write_status, "not_sent")
        self.assertEqual(self.f.calls("POST"), [])
        self.assertIsNone(self.f.session.principal)

    def test_refresh_is_shared_and_not_retried_after_a_post_failure(self):
        self.f.now = _expiry(TOKEN_DATA["access_expires_at"]) - 10
        self.f.post_hook = lambda: (_ for _ in ()).throw(APIError("unavailable"))
        result = self.f.service.select("basil")
        self.assertEqual(result.write_status, "unconfirmed")
        self.assertEqual(sum(call.args[1].endswith("/auth/refresh") for call in
                             self.f.transport.request.call_args_list), 1)
        self.assertTrue(self.f.calls("POST")[0].kwargs["bearer"].startswith("rotated-"))

    def test_refresh_failure_prevents_dispatch_and_is_not_repeated(self):
        original = self.f.request
        self.f.now = _expiry(TOKEN_DATA["access_expires_at"]) - 10
        def request(method, url, **kwargs):
            if url.endswith("/auth/refresh"):
                raise APIError("unavailable")
            return original(method, url, **kwargs)
        self.f.transport.request.side_effect = request
        result = self.f.service.select("basil")
        self.assertEqual(result.write_status, "not_sent")
        self.assertEqual(self.f.calls("POST"), [])
        self.assertEqual(sum(call.args[1].endswith("/auth/refresh") for call in
                             self.f.transport.request.call_args_list), 1)

    def test_write_boundary_does_not_accept_read_or_ack_scopes(self):
        for scope in (None, "cycle:read", "alert:acknowledge"):
            operation = Mock()
            with self.subTest(scope=scope), self.assertRaises(APIError):
                self.f.session.write(operation, scope=scope)
            operation.assert_not_called()
        self.f.transport.request.assert_not_called()

    def test_real_https_transport_serializes_one_key_and_reconciles(self):
        opener = Mock()
        identity = deepcopy(self.f.identity)
        opener.open.side_effect = [CatalogResponse(TOKEN_DATA), CatalogResponse(identity),
                                   CatalogResponse(identity), CatalogResponse(SELECTED),
                                   CatalogResponse(identity), CatalogResponse([CYCLE], meta=page([])["meta"])]
        session = APIHumanSession(APIClient(CONFIG, HTTPSJSONTransport(CONFIG.base_url, opener)), lambda: 1000)
        session.sign_in("api@example.invalid", "synthetic-password")
        result = APICropSelection(session).select("basil")
        requests = [call.args[0] for call in opener.open.call_args_list]
        posts = [request for request in requests if request.full_url.endswith("/crop-selection")]
        self.assertEqual(len(posts), 1)
        self.assertEqual(posts[0].get_header("Idempotency-key"), result.idempotency_key)
        self.assertEqual(result.write_status, "confirmed")
        self.assertEqual(result.current_cycle.crop_key, "lettuce")


class CropSelectionControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.f = SelectionFixture()
        self.controller = APICropSelectionController(self.f.session)
        self.events = []
        self.controller.completed.connect(self.events.append)

    def tearDown(self):
        self.wait(lambda: not self.controller.busy)
        self.controller.deleteLater()
        QCoreApplication.sendPostedEvents(None, QEvent.DeferredDelete)

    def wait(self, predicate, seconds=3):
        deadline = time.monotonic() + seconds
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(10)
        self.assertTrue(predicate())

    def test_network_and_reconciliation_run_off_qt_on_the_shared_session(self):
        self.assertIs(self.controller.parent(), self.app)
        main = get_ident()
        self.assertTrue(self.controller.submit("basil"))
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(len(self.events), 1)
        self.assertTrue(all(thread != main for thread in self.f.threads))
        self.assertTrue(self.controller.result.reconciled)

    def test_busy_prevents_double_click_and_keeps_owner_until_post_and_get_end(self):
        started, release = Event(), Event()
        def delayed_post():
            started.set()
            if not release.wait(3):
                raise RuntimeError("Test worker not released")
            return deepcopy(SELECTED)
        self.f.post_hook = delayed_post
        try:
            self.assertTrue(self.controller.submit("basil"))
            self.wait(started.is_set)
            self.assertFalse(self.controller.submit("lettuce"))
            self.assertTrue(self.controller.busy)
        finally:
            release.set()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(len(self.f.calls("POST")), 1)
        self.assertEqual(len(self.f.calls("GET")), 1)

    def test_old_page_detaches_presentation_but_does_not_cancel_write_or_login(self):
        self.assertTrue(self.controller.submit("basil"))
        self.controller.discard_presentation()
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events, [])
        self.assertIsNone(self.controller.result)
        self.assertIsNotNone(self.f.session.principal)
        self.assertEqual(len(self.f.calls("POST")), 1)
        self.assertEqual(len(self.f.calls("GET")), 1)

    def test_queued_work_uses_generation_captured_at_submit(self):
        with patch.object(self.controller._worker, "start", return_value=True) as start:
            self.assertTrue(self.controller.submit("basil"))
        operation = start.call_args.args[0]
        self.f.session.invalidate()
        result = operation()
        self.assertEqual(result.write_status, "not_sent")
        self.f.transport.request.assert_not_called()

    def test_logout_during_result_signal_does_not_publish_old_account_data(self):
        def logout():
            if self.controller.result is not None:
                self.f.session.invalidate()
        self.controller.changed.connect(logout)
        self.assertTrue(self.controller.submit("basil"))
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events, [])
        self.assertIsNone(self.controller.result)

    def test_network_failure_message_is_not_a_fake_confirmation_after_successful_get(self):
        self.f.post_hook = lambda: (_ for _ in ()).throw(APIError("unavailable"))
        self.assertTrue(self.controller.submit("basil"))
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events[0].write_status, "unconfirmed")
        self.assertIn("No se pudo confirmar", self.controller.message)
        self.assertIn("sin repetirlo", self.controller.message)

    def test_reentrant_new_submit_is_rejected_until_delivery_finishes(self):
        submitted = []
        def select_new_crop():
            if self.controller.result is not None and not submitted:
                submitted.append(True)
                self.f.response = deepcopy(CYCLE)
                self.assertTrue(self.controller.busy)
                self.assertFalse(self.controller.submit("lettuce"))
        self.controller.changed.connect(select_new_crop)
        self.assertTrue(self.controller.submit("basil"))
        self.wait(lambda: not self.controller.busy)
        self.assertEqual([result.crop_key for result in self.events], ["basil"])
        self.assertTrue(self.controller.submit("lettuce"))
        self.wait(lambda: not self.controller.busy)
        self.assertEqual([result.crop_key for result in self.events], ["basil", "lettuce"])
        self.assertEqual(len(self.f.calls("POST")), 2)
        keys = [call.kwargs["headers"]["Idempotency-Key"] for call in self.f.calls("POST")]
        self.assertNotEqual(keys[0], keys[1])  # Two explicit intents, not a retry.

    def test_reentrant_close_keeps_delivery_busy_and_discards_old_presentation(self):
        states = []
        def close():
            if self.controller.result is not None:
                self.controller.close_admission()
                states.append(self.controller.busy)
        self.controller.changed.connect(close)
        self.assertTrue(self.controller.submit('basil'))
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(states, [True])
        self.assertTrue(self.controller.closing)
        self.assertFalse(self.controller.submit('lettuce'))
        self.assertEqual(self.events, [])
        self.assertIsNone(self.controller.result)
        self.assertIsNotNone(self.f.session.principal)

    def test_close_admission_is_inert_and_does_not_logout_or_write(self):
        self.controller.close_admission()
        self.controller.close_admission()
        self.assertFalse(self.controller.busy)
        self.assertFalse(self.controller.submit('basil'))
        self.f.transport.request.assert_not_called()
        self.assertIsNotNone(self.f.session.principal)

    def test_read_failure_message_preserves_confirmed_write(self):
        self.f.get_hook = lambda: (_ for _ in ()).throw(APIError("unavailable"))
        self.assertTrue(self.controller.submit("basil"))
        self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events[0].write_status, "confirmed")
        self.assertIn("Cambio confirmado", self.controller.message)

    def test_missing_identity_or_invalid_crop_is_rejected_without_network(self):
        self.assertFalse(self.controller.submit("../invalid"))
        self.f.session.invalidate()
        self.assertFalse(self.controller.submit("basil"))
        self.f.transport.request.assert_not_called()

    def test_unexpected_worker_exception_has_fixed_public_text(self):
        with patch.object(self.controller.service, "select", side_effect=RuntimeError("private secret")):
            self.assertTrue(self.controller.submit("basil"))
            self.wait(lambda: not self.controller.busy)
        self.assertEqual(self.events, [])
        self.assertNotIn("private", self.controller.message)
        self.assertIsNone(self.controller.result)


if __name__ == "__main__":
    unittest.main()
