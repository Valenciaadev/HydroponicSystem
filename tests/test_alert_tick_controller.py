"""Prepared alert owner only: synthetic services, no DB, Main or hardware wiring."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from dataclasses import FrozenInstanceError
from threading import Event, Thread, get_ident
import time
from types import SimpleNamespace
import unittest
from unittest.mock import patch

from PyQt5 import sip
from PyQt5.QtCore import QTimer
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication

from controllers.alert_tick_controller import AlertTickController
from services.alert_tick import AlertTickJob, evaluate_alert_tick


COUNTS = dict(opened=2, repeated=3, resolved=4, notified=5, notification_failed=1)


class Fixture:
    def __init__(self):
        self.trace = []
        self.entered, self.release = Event(), Event()
        self.release.set()
        self.summary = COUNTS.copy()
        self.ready = True
        self.failure = None

    def factory(self):
        self.trace.append(("factory", get_ident()))
        fixture = self

        class Repository:
            def is_schema_ready(self):
                fixture.trace.append(("schema", get_ident()))
                return fixture.ready

        class Service:
            repository = Repository()

            def tick(self):
                fixture.trace.append(("tick", get_ident()))
                fixture.entered.set()
                if not fixture.release.wait(5):
                    raise RuntimeError("synthetic test gate timeout")
                if fixture.failure is not None:
                    raise fixture.failure
                return fixture.summary

        return Service()


class AlertTickEvaluationTests(unittest.TestCase):
    def test_exact_counts_are_copied_and_immutable(self):
        fixture = Fixture()
        result = evaluate_alert_tick(fixture.factory)
        self.assertEqual(result.outcome, "completed")
        self.assertEqual(result.counts(), COUNTS)
        fixture.summary["opened"] = 90
        result.counts()["notified"] = 80
        self.assertEqual(result.counts(), COUNTS)
        with self.assertRaises(FrozenInstanceError):
            result.opened = 7

    def test_missing_schema_never_calls_tick(self):
        fixture = Fixture()
        fixture.ready = False
        result = evaluate_alert_tick(fixture.factory)
        self.assertEqual(result.code, "ALERT_SCHEMA_UNAVAILABLE")
        self.assertEqual([item[0] for item in fixture.trace], ["factory", "schema"])

    def test_factory_error_is_uncertain_and_bounded(self):
        def factory():
            raise OSError("synthetic private address")
        result = evaluate_alert_tick(factory)
        self.assertEqual(result.outcome, "unconfirmed")
        self.assertEqual(result.exception_type, "OSError")
        self.assertNotIn("synthetic private", repr(result))

    def test_schema_error_uses_same_boundary_without_tick(self):
        def ready():
            raise RuntimeError("synthetic private schema")
        result = evaluate_alert_tick(lambda: SimpleNamespace(repository=SimpleNamespace(
            is_schema_ready=ready)))
        self.assertEqual(result.code, "ALERT_TICK_UNCONFIRMED")
        self.assertNotIn("synthetic private", repr(result))

    def test_tick_error_never_renders_exception_or_carries_args(self):
        class UnrenderableError(Exception):
            def __str__(self):
                raise AssertionError("do not render diagnostics")
        fixture = Fixture()
        fixture.failure = UnrenderableError("synthetic private payload")
        result = evaluate_alert_tick(fixture.factory)
        self.assertEqual(result.exception_type, "UnrenderableError")
        self.assertNotIn("synthetic private", repr(result))
        self.assertEqual(result.outcome, "unconfirmed")

    def test_invalid_summary_never_becomes_success_or_public_payload(self):
        for summary in (None, [], {**COUNTS, "private": "synthetic secret"},
                        {**COUNTS, "opened": True}, {**COUNTS, "opened": -1},
                        {**COUNTS, "opened": "synthetic secret"}, {"opened": 1}):
            with self.subTest(summary_type=type(summary).__name__):
                fixture = Fixture()
                fixture.summary = summary
                result = evaluate_alert_tick(fixture.factory)
                self.assertEqual(result.code, "ALERT_SUMMARY_INVALID")
                self.assertEqual(result.outcome, "unconfirmed")
                self.assertNotIn("synthetic secret", repr(result))


class AlertTickControllerTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.controllers = []
        self.fixtures = []
        self.main_thread = get_ident()

    def wait(self, predicate):
        deadline = time.monotonic() + 5
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def make(self, **kwargs):
        fixture = Fixture()
        controller = AlertTickController(fixture.factory, **kwargs)
        self.controllers.append(controller)
        self.fixtures.append(fixture)
        return controller, fixture

    def tearDown(self):
        for fixture in self.fixtures:
            fixture.release.set()
        for controller in self.controllers:
            controller.request_exit()
            self.wait(lambda: controller.state.closed)
            sip.delete(controller)

    def test_construction_is_inert(self):
        controller, fixture = self.make()
        QTest.qWait(25)
        self.assertEqual(fixture.trace, [])
        self.assertFalse(controller.state.busy)

    def test_retained_tick_keeps_qt_alive_rejects_overlap_and_does_not_queue(self):
        controller, fixture = self.make()
        fixture.release.clear()
        beats = []
        heartbeat = QTimer(controller)
        heartbeat.setInterval(5)
        heartbeat.timeout.connect(lambda: beats.append(1))
        heartbeat.start()
        self.assertTrue(controller.request_tick())
        self.wait(fixture.entered.is_set)
        self.wait(lambda: len(beats) >= 3)
        self.assertTrue(controller.state.busy)
        self.assertFalse(controller.request_tick())
        self.assertFalse(controller.request_tick())
        fixture.release.set()
        self.wait(lambda: not controller.state.busy)
        QTest.qWait(30)
        self.assertEqual([item[0] for item in fixture.trace].count("tick"), 1)

    def test_each_job_constructs_and_uses_fresh_service_on_worker(self):
        controller, fixture = self.make()
        for _ in range(2):
            self.assertTrue(controller.request_tick())
            self.wait(lambda: not controller.state.busy)
        self.assertEqual([item[0] for item in fixture.trace], ["factory", "schema", "tick"] * 2)
        self.assertTrue(all(item[1] != self.main_thread for item in fixture.trace))
        for offset in (0, 3):
            self.assertEqual(len({item[1] for item in fixture.trace[offset:offset + 3]}), 1)

    def test_result_delivery_is_on_qt_and_thread_already_joined(self):
        controller, fixture = self.make()
        delivered = []
        controller.tick_finished.connect(lambda result: delivered.append((get_ident(), result)))
        controller.request_tick()
        job = controller._job
        self.wait(lambda: len(delivered) == 1)
        self.assertFalse(job._thread.is_alive())
        self.assertIsNone(job._factory)
        self.assertEqual(delivered[0][0], self.main_thread)
        self.assertEqual(delivered[0][1].counts(), COUNTS)

    def test_failed_tick_is_not_automatically_retried_or_exposed(self):
        controller, fixture = self.make()
        fixture.failure = OSError("synthetic private query")
        with self.assertLogs("hydrobox.controllers.alert_tick_controller", level="WARNING") as captured:
            controller.request_tick()
            self.wait(lambda: not controller.state.busy)
        QTest.qWait(35)
        self.assertEqual([item[0] for item in fixture.trace].count("tick"), 1)
        self.assertEqual(controller.state.last_result.outcome, "unconfirmed")
        self.assertNotIn("synthetic private", " ".join(captured.output))

    def test_close_waits_for_started_tick_and_rejects_new_work(self):
        controller, fixture = self.make()
        fixture.release.clear()
        closed = []
        controller.shutdown_ready.connect(closed.append)
        controller.request_tick()
        job = controller._job
        self.wait(fixture.entered.is_set)
        self.assertTrue(controller.request_exit())
        self.assertFalse(controller.request_exit())
        self.assertFalse(controller.request_tick())
        self.assertFalse(controller.start())
        QTest.qWait(35)
        self.assertEqual(closed, [])
        self.assertTrue(controller.state.busy)
        fixture.release.set()
        self.wait(lambda: controller.state.closed)
        self.assertFalse(job._thread.is_alive())
        self.assertEqual(len(closed), 1)
        self.assertEqual(closed[0].counts(), COUNTS)
        self.assertFalse(controller.state.busy)

    def test_idle_close_is_once_and_does_not_construct_a_service(self):
        controller, fixture = self.make()
        closed = []
        controller.shutdown_ready.connect(closed.append)
        self.assertTrue(controller.request_exit())
        self.assertFalse(controller.request_exit())
        self.assertEqual(closed, [None])
        self.assertEqual(fixture.trace, [])

    def test_reentrant_exit_from_result_finishes_after_delivery(self):
        controller, fixture = self.make()
        order = []
        def finished(result):
            order.append("result")
            controller.request_exit()
            self.assertFalse(controller.state.closed)
            order.append("returned")
        controller.tick_finished.connect(finished)
        controller.shutdown_ready.connect(lambda result: order.append("closed"))
        controller.request_tick()
        self.wait(lambda: controller.state.closed)
        self.assertEqual(order, ["result", "returned", "closed"])

    def test_reentrant_result_cannot_start_another_tick_during_delivery(self):
        controller, fixture = self.make()
        admissions = []
        controller.tick_finished.connect(lambda result: admissions.append(controller.request_tick()))
        controller.request_tick()
        self.wait(lambda: not controller.state.busy)
        self.assertEqual(admissions, [False])
        self.assertEqual([item[0] for item in fixture.trace].count("tick"), 1)

    def test_foreign_thread_cannot_admit_schedule_or_exit(self):
        controller, fixture = self.make()
        admissions = []
        thread = Thread(target=lambda: admissions.extend((controller.start(),
                        controller.request_tick(), controller.request_exit())))
        thread.start()
        thread.join(1)
        self.assertFalse(thread.is_alive())
        self.assertEqual(admissions, [False, False, False])
        self.assertEqual(fixture.trace, [])

    def test_start_is_once_and_close_cancels_delayed_startup(self):
        controller, fixture = self.make(startup_ms=50)
        self.assertTrue(controller.start())
        self.assertFalse(controller.start())
        controller.request_exit()
        QTest.qWait(70)
        self.assertEqual(fixture.trace, [])

    def test_timer_requests_coalesce_while_busy_without_worker_overlap(self):
        controller, fixture = self.make(interval_ms=5, startup_ms=0)
        fixture.release.clear()
        controller.start()
        self.wait(fixture.entered.is_set)
        QTest.qWait(35)
        self.assertEqual([item[0] for item in fixture.trace].count("tick"), 1)
        controller.request_exit()
        fixture.release.set()
        self.wait(lambda: controller.state.closed)
        QTest.qWait(20)
        self.assertEqual([item[0] for item in fixture.trace].count("tick"), 1)

    def test_worker_start_failure_releases_admission_and_reports_uncertainty(self):
        controller, fixture = self.make()
        with patch.object(Thread, "start", side_effect=OSError("synthetic private spawn")):
            self.assertFalse(controller.request_tick())
        self.assertFalse(controller.state.busy)
        self.assertEqual(controller.state.last_result.code, "ALERT_WORKER_START_FAILED")
        self.assertNotIn("synthetic private", repr(controller.state))
        self.assertEqual(fixture.trace, [])

    def test_job_construction_failure_is_bounded_too(self):
        controller, fixture = self.make()
        with patch("controllers.alert_tick_controller.AlertTickJob",
                   side_effect=OSError("synthetic private construction")):
            self.assertFalse(controller.request_tick())
        self.assertFalse(controller.state.busy)
        self.assertEqual(controller.state.last_result.code, "ALERT_WORKER_START_FAILED")
        self.assertNotIn("synthetic private", repr(controller.state))
        self.assertEqual(fixture.trace, [])

    def test_failures_deduplicate_by_code_type_and_recovery_resets_it(self):
        controller, fixture = self.make()
        with patch("controllers.alert_tick_controller.log_event") as event:
            for failure in (OSError("synthetic first"), OSError("synthetic second"),
                            None, OSError("synthetic third")):
                fixture.failure = failure
                controller.request_tick()
                self.wait(lambda: not controller.state.busy)
        self.assertEqual(event.call_count, 3)  # failure, completed counts, failure
        self.assertEqual([call.args[2] for call in event.call_args_list],
                         ["alerts.runtime.suspended", "alerts.runtime.tick", "alerts.runtime.suspended"])

    def test_default_service_and_repository_are_constructed_inside_worker(self):
        trace = []
        from services.alert_service import AlertService
        def repository():
            trace.append(get_ident())
            return SimpleNamespace(is_schema_ready=lambda: False)
        # Actual AlertService constructor creates its repository in the worker.
        with patch("services.alert_service.AlertRepository", side_effect=repository):
            job = AlertTickJob(AlertService)
            job.start()
            self.wait(lambda: job.collect() is not None)
        self.assertEqual(job.collect().code, "ALERT_SCHEMA_UNAVAILABLE")
        self.assertNotEqual(trace[0], self.main_thread)

    def test_worker_base_exception_does_not_strand_close_or_claim_success(self):
        controller, fixture = self.make()
        fixture.failure = SystemExit("synthetic private abort")
        controller.request_tick()
        controller.request_exit()
        self.wait(lambda: controller.state.closed)
        self.assertEqual(controller.state.last_result.code, "ALERT_WORKER_ABORTED")
        self.assertNotIn("synthetic private", repr(controller.state))

    def test_configuration_is_explicit_and_validated(self):
        for kwargs in (dict(interval_ms=0), dict(interval_ms=True), dict(startup_ms=-1),
                       dict(startup_ms=True), dict(service_factory=object())):
            with self.subTest(kwargs=kwargs), self.assertRaises((ValueError, TypeError)):
                AlertTickController(**kwargs)


if __name__ == "__main__":
    unittest.main()
