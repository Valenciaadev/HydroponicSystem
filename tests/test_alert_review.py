"""Human-review worker/controller/UI: synthetic I/O, no hardware or persistent DB."""
from dataclasses import FrozenInstanceError
from threading import Event, Thread, get_ident
from types import SimpleNamespace
import time
import unittest
from unittest.mock import patch

from PyQt5 import sip
from PyQt5.QtCore import QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from controllers.alert_tick_controller import AlertTickController
from services.alert_review import AlertReviewJob, AlertReviewRequest, evaluate_alert_review
from services.alert_service import AlertService
from tests.test_alert_view import FakeRepository, _alert
from tests import test_application_control as control_cases
from views.alert_view import AlertView


def request():
    return AlertReviewRequest(_alert()["alert_uuid"], 7, "desktop-alert-ack-synthetic")


class ReviewFixture:
    def __init__(self):
        self.repository = FakeRepository([_alert()])
        self.entered, self.release = Event(), Event()
        self.release.set()
        self.trace, self.acknowledged, self.attempts = [], [], []
        self.failure = self.hook = None

    def factory(self):
        fixture = self
        self.trace.append(("factory", get_ident()))
        class Service:
            repository = fixture.repository

            def acknowledge(self, *args):
                fixture.trace.append(("ack", get_ident()))
                fixture.attempts.append(args)
                fixture.entered.set()
                if not fixture.release.wait(5):
                    raise RuntimeError("Synthetic review gate timeout")
                if fixture.hook is not None:
                    fixture.hook(*args)
                if fixture.failure is not None:
                    raise fixture.failure
                fixture.acknowledged.append(args)
                fixture.repository.alerts[0]["status_key"] = "acknowledged"
                return {"private": "synthetic row that must never reach Qt"}
        return Service()


class AlertReviewWorkerTests(unittest.TestCase):
    def test_request_is_frozen_and_rejects_nonprimitive_or_invalid_inputs(self):
        value = request()
        with self.assertRaises(FrozenInstanceError):
            value.user_id = 9
        for args in (({}, 7, "synthetic"), (value.alert_uuid, True, "synthetic"),
                     (value.alert_uuid, -1, "synthetic"), (value.alert_uuid, 7, []),
                     (value.alert_uuid, 7, "x"), (value.alert_uuid, 7, "private key!")):
            with self.subTest(args=args), self.assertRaises((ValueError, TypeError)):
                AlertReviewRequest(*args)

    def test_result_is_frozen_and_never_contains_private_return_rows(self):
        fixture = ReviewFixture()
        result = evaluate_alert_review(fixture.factory, request())
        self.assertTrue(result.confirmed)
        self.assertEqual(fixture.acknowledged, [(request().alert_uuid, 7, request().idempotency_key)])
        self.assertNotIn("private", repr(result))
        with self.assertRaises(FrozenInstanceError):
            result.confirmed = False

    def test_factory_and_service_errors_are_bounded_without_rendering_exception(self):
        class UnrenderableError(Exception):
            def __str__(self):
                raise AssertionError("Do not render")
        fixture = ReviewFixture()
        fixture.failure = UnrenderableError("synthetic private SQL")
        result = evaluate_alert_review(fixture.factory, request())
        self.assertFalse(result.confirmed)
        self.assertEqual(result.exception_type, "UnrenderableError")
        self.assertNotIn("synthetic private", repr(result))
        def broken():
            raise OSError("synthetic private factory")
        self.assertEqual(evaluate_alert_review(broken, request()).exception_type, "OSError")

    def test_job_retains_until_real_join_then_releases_request_and_factory(self):
        fixture = ReviewFixture()
        fixture.release.clear()
        job = AlertReviewJob(fixture.factory, request())
        job.start()
        try:
            self.assertTrue(fixture.entered.wait(1))
            self.assertIsNone(job.collect())
            self.assertFalse(job._thread.daemon)
        finally:
            fixture.release.set()
            job._thread.join(5)
        self.assertTrue(job.collect().confirmed)
        self.assertIsNone(job._request)
        self.assertIsNone(job._factory)
        self.assertTrue(all(thread != get_ident() for _, thread in fixture.trace))
        self.assertEqual(len({thread for _, thread in fixture.trace}), 1)

    def test_aborted_worker_is_uncertain_and_does_not_keep_private_error(self):
        fixture = ReviewFixture()
        fixture.failure = SystemExit("synthetic private abort")
        job = AlertReviewJob(fixture.factory, request())
        job.start()
        job._thread.join(5)
        self.assertEqual(job.collect().code, "ALERT_REVIEW_ABORTED")
        self.assertIsNone(job._factory)
        self.assertNotIn("synthetic private", repr(job.collect()))

    def test_start_failure_drops_factory_and_request_and_is_not_retried(self):
        fixture = ReviewFixture()
        job = AlertReviewJob(fixture.factory, request())
        with patch.object(Thread, "start", side_effect=OSError("synthetic private start")):
            with self.assertRaises(OSError):
                job.start()
        self.assertIsNone(job._factory)
        self.assertIsNone(job._request)
        self.assertEqual(fixture.trace, [])

    def test_actual_service_constructs_and_uses_repository_on_the_worker(self):
        trace = []
        def repository():
            trace.append(("factory", get_ident()))
            def acknowledge(*args, **kwargs):
                trace.append(("write", get_ident()))
                return {"event": None, "alert": {"private": "synthetic row"}}
            return SimpleNamespace(acknowledge=acknowledge)
        with patch("services.alert_service.AlertRepository", side_effect=repository):
            job = AlertReviewJob(AlertService, request())
            job.start()
            job._thread.join(5)
        self.assertTrue(job.collect().confirmed)
        self.assertEqual([entry[0] for entry in trace], ["factory", "write"])
        self.assertEqual(len({thread for _, thread in trace}), 1)
        self.assertTrue(all(thread != get_ident() for _, thread in trace))


class AlertReviewControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.fixture = ReviewFixture()
        self.controller = AlertTickController(self.fixture.factory)
        self.delivered = []
        self.controller.review_finished.connect(lambda lease, result: self.delivered.append((lease, result, get_ident())))

    def wait(self, predicate):
        deadline = time.monotonic() + 5
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def tearDown(self):
        self.fixture.release.set()
        # Release a reservation only if no WRITE owns it.
        if self.controller._review_job is None and self.controller._review is not None:
            self.controller.finish_review(self.controller._review, confirmed=True)
        self.controller.request_exit()
        self.wait(lambda: self.controller.state.closed)
        sip.delete(self.controller)

    def start_review(self):
        lease = self.controller.begin_review()
        self.assertIsNotNone(lease)
        self.assertTrue(self.controller.submit_review(lease, request()))
        return lease

    def test_retained_write_keeps_qt_alive_and_cannot_be_released_or_duplicated(self):
        self.fixture.release.clear()
        beats = []
        timer = QTimer(self.controller)
        timer.timeout.connect(lambda: beats.append(1))
        timer.start(5)
        lease = self.start_review()
        self.wait(self.fixture.entered.is_set)
        self.wait(lambda: len(beats) >= 3)
        self.assertFalse(self.controller.finish_review(lease, confirmed=True))
        self.assertFalse(self.controller.submit_review(lease, request()))
        self.assertFalse(self.controller.request_tick())
        self.assertIsNone(self.controller.begin_review())
        self.assertEqual(len(self.fixture.attempts), 1)
        self.fixture.release.set()
        self.wait(lambda: not self.controller.state.busy)
        self.assertEqual(len(self.delivered), 1)

    def test_result_is_on_qt_only_after_real_join_and_resources_are_released(self):
        self.fixture.release.clear()
        lease = self.start_review()
        job = self.controller._review_job
        self.fixture.release.set()
        self.wait(lambda: len(self.delivered) == 1)
        self.assertEqual(self.delivered[0][0], lease)
        self.assertEqual(self.delivered[0][2], get_ident())
        self.assertTrue(self.delivered[0][1].confirmed)
        self.assertFalse(job._thread.is_alive())
        self.assertIsNone(job._request)
        self.assertIsNone(job._factory)

    def test_close_waits_for_started_review_and_delivery_then_emits_once(self):
        self.fixture.release.clear()
        self.start_review()
        self.wait(self.fixture.entered.is_set)
        closed = []
        self.controller.shutdown_ready.connect(closed.append)
        self.controller.request_exit()
        self.assertFalse(self.controller.state.closed)
        self.assertFalse(self.controller.submit_review(self.controller._review, request()))
        self.fixture.release.set()
        self.wait(lambda: self.controller.state.closed)
        self.assertEqual(len(closed), 1)
        self.assertEqual(len(self.fixture.acknowledged), 1)

    def test_delivery_reentry_cannot_release_or_start_and_close_waits_for_callback(self):
        observations = []
        def received(lease, result):
            observations.extend((self.controller.finish_review(lease, confirmed=True),
                                 self.controller.request_tick(), self.controller.begin_review()))
            self.controller.request_exit()
            observations.append(self.controller.state.closed)
        self.controller.review_finished.connect(received)
        self.start_review()
        self.wait(lambda: self.controller.state.closed)
        self.assertEqual(observations, [False, False, None, False])

    def test_spawn_and_construction_failure_are_delivered_once_and_not_retried(self):
        for target in ("controllers.alert_tick_controller.AlertReviewJob", "services.alert_review.Thread.start"):
            with self.subTest(target=target), patch(target, side_effect=OSError("synthetic private spawn")):
                self.start_review()
            self.assertFalse(self.controller.state.busy)
        self.assertEqual(self.controller.state.unconfirmed, 2)
        self.assertEqual(len(self.delivered), 2)
        self.assertTrue(all(item[1].code == "ALERT_REVIEW_START_FAILED" for item in self.delivered))
        self.assertEqual(self.fixture.trace, [])

    def test_failed_review_is_retained_in_process_even_after_recovery(self):
        self.fixture.failure = OSError("synthetic private write")
        self.start_review()
        self.wait(lambda: not self.controller.state.busy)
        self.fixture.failure = None
        self.start_review()
        self.wait(lambda: not self.controller.state.busy)
        self.assertEqual(self.controller.state.unconfirmed, 1)
        self.assertEqual(len(self.fixture.attempts), 2)
        self.assertEqual(len(self.fixture.acknowledged), 1)
        self.assertNotIn("synthetic private", repr(self.delivered))

    def test_foreign_thread_and_foreign_or_invalid_request_cannot_dispatch(self):
        lease = self.controller.begin_review()
        self.assertFalse(self.controller.submit_review(object(), request()))
        self.assertFalse(self.controller.submit_review(lease, {}))
        observed = []
        thread = Thread(target=lambda: observed.extend((self.controller.submit_review(lease, request()),
                         self.controller.finish_review(lease, confirmed=True))))
        thread.start()
        thread.join(1)
        self.assertFalse(thread.is_alive())
        self.assertEqual(observed, [False, False])
        self.assertEqual(self.fixture.trace, [])
        self.assertTrue(self.controller.finish_review(lease, confirmed=True))

    def test_each_review_gets_a_fresh_service_and_abort_releases_shutdown(self):
        self.start_review()
        self.wait(lambda: not self.controller.state.busy)
        self.fixture.failure = SystemExit("synthetic private abort")
        self.start_review()
        self.controller.request_exit()
        self.wait(lambda: self.controller.state.closed)
        self.assertEqual([item[0] for item in self.fixture.trace], ["factory", "ack"] * 2)
        self.assertTrue(all(thread != get_ident() for _, thread in self.fixture.trace))
        self.assertEqual(self.delivered[-1][1].code, "ALERT_REVIEW_ABORTED")


class AlertReviewViewTests(unittest.TestCase):
    setUpClass = classmethod(control_cases.ApplicationControlTests.setUpClass.__func__)
    setUp = control_cases.ApplicationControlTests.setUp
    tearDown = control_cases.ApplicationControlTests.tearDown
    wait = control_cases.ApplicationControlTests.wait
    make = control_cases.ApplicationControlTests.make
    authenticate = control_cases.ApplicationControlTests.authenticate

    def view(self):
        window, _ = self.make()
        window.control_runtime._finish_quit = lambda: None
        self.authenticate(window)
        fixture = ReviewFixture()
        self.releases.append(fixture.release)
        window.alert_controller._factory = fixture.factory
        view = AlertView(window, embed=True, service=SimpleNamespace(repository=fixture.repository), defer_load=True)
        self.widgets.append(view)
        view.show()
        self.wait(lambda: not view._reader.running)
        return window, view, fixture

    def test_held_ack_returns_with_qt_progress_and_disables_actions_until_reconciliation(self):
        window, view, fixture = self.view()
        fixture.release.clear()
        beats = []
        timer = QTimer(view)
        timer.timeout.connect(lambda: beats.append(1))
        timer.start(5)
        view.action_buttons[_alert()["alert_uuid"]].click()
        self.wait(fixture.entered.is_set)
        self.wait(lambda: len(beats) >= 3)
        self.assertTrue(view._ack_pending)
        self.assertFalse(view.refresh_button.isEnabled())
        self.assertTrue(all(not button.isEnabled() for button in view.action_buttons.values()))
        self.assertFalse(view.refresh_async())
        view._acknowledge(_alert())
        self.assertEqual(len(fixture.attempts), 1)
        fixture.release.set()
        self.wait(lambda: not view._ack_pending)
        self.assertEqual(view.alerts[0]["status_key"], "acknowledged")
        self.assertNotEqual(view.alerts[0]["status_key"], "resolved")
        self.assertFalse(window.alert_controller.state.busy)

    def test_old_session_result_never_refreshes_or_adopts_another_actor(self):
        for actor in (7, 9):
            with self.subTest(actor=actor):
                window, view, fixture = self.view()
                fixture.release.clear()
                view._acknowledge(_alert())
                self.wait(fixture.entered.is_set)
                self.authenticate(window, actor=actor)
                with patch.object(fixture.repository, "list_alerts", wraps=fixture.repository.list_alerts) as query:
                    fixture.release.set()
                    self.wait(lambda: not window.alert_controller.state.busy)
                query.assert_not_called()
                self.assertEqual(fixture.attempts[0][1], 7)
                self.assertEqual(view.alerts, [])
                self.assertFalse(view._ack_pending)
                self.assertTrue(view.refresh_button.isEnabled())

    def test_hidden_then_reopened_panel_drops_old_delivery_and_can_explicitly_refresh(self):
        window, view, fixture = self.view()
        fixture.release.clear()
        view._acknowledge(_alert())
        self.wait(fixture.entered.is_set)
        view.hide()
        view.show()
        with patch.object(fixture.repository, "list_alerts", wraps=fixture.repository.list_alerts) as query:
            fixture.release.set()
            self.wait(lambda: not window.alert_controller.state.busy)
        query.assert_not_called()
        self.assertEqual(view._load_status, "idle")
        self.assertEqual(view.alerts, [])
        self.assertTrue(view.refresh_async())
        self.wait(lambda: not view._reader.running)
        self.assertEqual(view.alerts[0]["status_key"], "acknowledged")

    def test_destroyed_page_cannot_abandon_job_or_hide_its_failure_from_close(self):
        window, view, fixture = self.view()
        fixture.release.clear()
        fixture.failure = OSError("synthetic private SQL")
        view._acknowledge(_alert())
        self.wait(fixture.entered.is_set)
        job = window.alert_controller._review_job
        sip.delete(view)
        window.request_exit()
        self.wait(lambda: window.control_controller.state.closed)
        self.assertFalse(window.control_runtime.closed)
        fixture.release.set()
        self.wait(lambda: window.control_runtime.closed)
        self.assertFalse(job._thread.is_alive())
        self.assertEqual(window.alert_controller.state.unconfirmed, 1)
        self.assertIn("avisos sin confirmar: 1", window.control_runtime.wait_dialog.message.text())
        self.assertNotIn("synthetic private", window.control_runtime.wait_dialog.message.text())
        self.assertEqual(len(fixture.attempts), 1)

    def test_preexisting_read_completion_cannot_clear_pending_write(self):
        window, view, fixture = self.view()
        entered, release = Event(), Event()
        self.releases.append(release)
        def read(**kwargs):
            entered.set()
            if not release.wait(5):
                raise RuntimeError("Synthetic read gate timeout")
            return [_alert()]
        with patch.object(fixture.repository, "list_alerts", side_effect=read):
            # Start a pre-WRITE READ without invalidating the visible snapshot.
            view._start_read()
            self.wait(entered.is_set)
            fixture.release.clear()
            view._acknowledge(_alert())
            self.wait(fixture.entered.is_set)
            release.set()
            self.wait(lambda: not view._reader.running)
            self.assertTrue(view._ack_pending)
            self.assertFalse(view.refresh_button.isEnabled())
        fixture.release.set()
        self.wait(lambda: not view._ack_pending)
        self.assertEqual(view.alerts[0]["status_key"], "acknowledged")

    def test_confirmed_write_followed_by_read_failure_never_claims_rollback(self):
        window, view, fixture = self.view()
        fixture.release.clear()
        view._acknowledge(_alert())
        self.wait(fixture.entered.is_set)
        with patch.object(fixture.repository, "list_alerts", side_effect=OSError("synthetic private read")):
            fixture.release.set()
            self.wait(lambda: not view._ack_pending)
        self.assertIn("revisión se guardó", view.notice.text())
        self.assertNotIn("synthetic private", view.notice.text())
        self.assertEqual(len(fixture.attempts), 1)
        self.assertTrue(view.refresh_async())
        self.wait(lambda: not view._reader.running)
        self.assertEqual(view.alerts[0]["status_key"], "acknowledged")
        self.assertEqual(len(fixture.attempts), 1)

    def test_write_failure_reloads_once_without_retry_and_restores_actions(self):
        window, view, fixture = self.view()
        fixture.failure = OSError("synthetic private write")
        with patch.object(fixture.repository, "list_alerts", wraps=fixture.repository.list_alerts) as query:
            view._acknowledge(_alert())
            self.wait(lambda: not view._ack_pending)
        self.assertEqual(query.call_count, 1)
        self.assertIn("No se pudo confirmar", view.notice.text())
        self.assertEqual(len(fixture.attempts), 1)
        self.assertEqual(view.alerts[0]["status_key"], "open")
        self.assertTrue(view.refresh_button.isEnabled())
        self.assertEqual(window.alert_controller.state.unconfirmed, 1)

    def test_synchronous_spawn_failure_has_context_and_does_not_strand_page(self):
        window, view, fixture = self.view()
        with patch("controllers.alert_tick_controller.AlertReviewJob", side_effect=OSError("synthetic private spawn")):
            view._acknowledge(_alert())
        self.wait(lambda: not view._ack_pending)
        self.assertFalse(window.alert_controller.state.busy)
        self.assertIsNone(view._review_context)
        self.assertEqual(fixture.attempts, [])
        self.assertIn("No se pudo confirmar", view.notice.text())

    def test_post_write_read_keeps_duplicate_ack_blocked_until_delivery(self):
        window, view, fixture = self.view()
        fixture.release.clear()
        view._acknowledge(_alert())
        self.wait(fixture.entered.is_set)
        entered, release = Event(), Event()
        self.releases.append(release)
        def read(**kwargs):
            entered.set()
            if not release.wait(5):
                raise RuntimeError("Synthetic read gate timeout")
            return fixture.repository.alerts
        with patch.object(fixture.repository, "list_alerts", side_effect=read):
            fixture.release.set()
            self.wait(entered.is_set)
            self.assertFalse(window.alert_controller.state.busy)
            self.assertTrue(view._ack_pending)
            view._acknowledge(_alert())
            self.assertEqual(len(fixture.attempts), 1)
            release.set()
            self.wait(lambda: not view._ack_pending)

    def test_hide_during_ack_reconciliation_drops_old_failure_notice(self):
        window, view, fixture = self.view()
        fixture.failure = OSError("synthetic private write")
        entered, release = Event(), Event()
        self.releases.append(release)
        calls = []
        def read(**kwargs):
            calls.append(1)
            if len(calls) == 1:
                entered.set()
                if not release.wait(5):
                    raise RuntimeError("Synthetic read gate timeout")
            return fixture.repository.alerts
        with patch.object(fixture.repository, "list_alerts", side_effect=read):
            view._acknowledge(_alert())
            self.wait(entered.is_set)
            view.hide()
            view.show()
            release.set()
            self.wait(lambda: not view._reader.running and not view._ack_pending)
        self.assertEqual(len(calls), 2)
        self.assertFalse(view.notice.isVisibleTo(view))
        self.assertEqual(view.alerts[0]["status_key"], "open")
        self.assertEqual(len(fixture.attempts), 1)

    def test_presentation_or_cleanup_failure_does_not_escape_signal_or_repeat_write(self):
        for method in ("refresh_async", "render_notifications"):
            with self.subTest(method=method):
                window, view, fixture = self.view()
                fixture.release.clear()
                view._acknowledge(_alert())
                self.wait(fixture.entered.is_set)
                with patch.object(view, method, side_effect=OSError("synthetic private presentation")):
                    fixture.release.set()
                    self.wait(lambda: not window.alert_controller.state.busy)
                self.assertFalse(view._ack_pending)
                self.assertEqual(len(fixture.attempts), 1)
                self.assertTrue(view.refresh_button.isEnabled())
                self.assertIn("revisión se guardó", view.notice.text())
                self.assertNotIn("synthetic private", view.notice.text())
                self.assertEqual(window.alert_controller.state.unconfirmed, 0)
                view.refresh_async()
                self.wait(lambda: not view._reader.running)
                self.assertEqual(view.alerts[0]["status_key"], "acknowledged")

    def test_stale_result_cleanup_does_not_show_ack_notice_in_new_context(self):
        for change in ("actor", "reopen"):
            with self.subTest(change=change):
                window, view, fixture = self.view()
                fixture.release.clear()
                view._acknowledge(_alert())
                self.wait(fixture.entered.is_set)
                if change == "actor":
                    self.authenticate(window, actor=9)
                else:
                    view.hide()
                    view.show()
                with patch.object(view, "render_notifications", side_effect=OSError("synthetic stale cleanup")):
                    fixture.release.set()
                    self.wait(lambda: not window.alert_controller.state.busy)
                self.assertFalse(view.notice.isVisibleTo(view))
                self.assertEqual(len(fixture.attempts), 1)
                self.assertEqual(window.alert_controller.state.unconfirmed, 0)
