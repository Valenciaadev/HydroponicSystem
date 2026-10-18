"""Active alert scheduling, review admission and composite quit; synthetic I/O."""
from threading import Event, get_ident
from types import SimpleNamespace
from unittest.mock import Mock, patch
import unittest

from PyQt5.QtCore import QTimer
from PyQt5.QtTest import QTest

import main
from tests import test_application_control as control_cases
from tests.test_alert_tick_controller import Fixture
from tests.test_alert_view import _alert
from tests.test_alert_review import ReviewFixture
from views.alert_view import AlertView


class ApplicationAlertTests(unittest.TestCase):
    setUpClass = classmethod(control_cases.ApplicationControlTests.setUpClass.__func__)
    setUp = control_cases.ApplicationControlTests.setUp
    tearDown = control_cases.ApplicationControlTests.tearDown
    wait = control_cases.ApplicationControlTests.wait
    make = control_cases.ApplicationControlTests.make
    authenticate = control_cases.ApplicationControlTests.authenticate

    def alert_window(self):
        window, control = self.make()
        fixture = Fixture()
        fixture.summary = {key: 0 for key in fixture.summary}
        window.alert_controller._factory = fixture.factory
        self.releases.append(fixture.release)
        window.control_runtime._finish_quit = Mock()
        return window, control, fixture

    def view(self, window):
        self.authenticate(window)
        service = ReviewFixture()
        self.releases.append(service.release)
        tick_factory = window.alert_controller._factory
        def fresh_service():
            fresh = service.factory()
            fresh.tick = lambda: tick_factory().tick()
            return fresh
        window.alert_controller._factory = fresh_service
        view = AlertView(window, embed=True, service=SimpleNamespace(repository=service.repository))
        self.widgets.append(view)
        view.show()
        return view, service

    def test_main_has_one_alert_controller_and_no_qt_service_or_duplicate_timer(self):
        window, _, fixture = self.alert_window()
        self.assertFalse(hasattr(window, "alert_service"))
        self.assertFalse(hasattr(window, "alert_timer"))
        self.assertTrue(window._run_alert_tick())
        self.wait(lambda: not window.alert_controller.state.busy)
        self.assertEqual([item[0] for item in fixture.trace], ["factory", "schema", "tick"])
        self.assertTrue(all(item[1] != get_ident() for item in fixture.trace))

    def test_control_finishes_first_but_quit_waits_for_alert_join(self):
        window, _, fixture = self.alert_window()
        fixture.release.clear()
        window._run_alert_tick()
        job = window.alert_controller._job
        self.wait(fixture.entered.is_set)
        runtime = window.control_runtime
        closed = []
        runtime.shutdown_ready.connect(closed.append)
        window.request_exit()
        self.wait(lambda: window.control_controller.state.closed)
        self.assertFalse(runtime.closed)
        self.assertFalse(runtime.wait_dialog.finished_waiting)
        runtime._finish_quit.assert_not_called()
        self.assertEqual(closed, [])
        fixture.release.set()
        self.wait(lambda: runtime.closed)
        self.assertFalse(job._thread.is_alive())
        self.assertTrue(runtime.wait_dialog.finished_waiting)
        self.assertEqual(len(closed), 1)

    def test_alerts_finish_first_but_quit_waits_for_started_control(self):
        window, control, fixture = self.alert_window()
        token = self.authenticate(window)
        entered, release = Event(), Event()
        self.releases.append(release)
        def hold():
            entered.set()
            self.assertTrue(release.wait(5))
        control.command_hook = hold
        window.control_controller.set_state(token, "fan", 1)
        self.wait(entered.is_set)
        window.request_exit()
        self.assertTrue(window.alert_controller.state.closed)
        self.assertFalse(window.control_runtime.closed)
        window.control_runtime._finish_quit.assert_not_called()
        release.set()
        self.wait(lambda: window.control_runtime.closed)

    def test_recovery_does_not_erase_unconfirmed_tick_from_shutdown_warning(self):
        window, _, fixture = self.alert_window()
        fixture.failure = OSError("synthetic private SQL")
        window._run_alert_tick()
        self.wait(lambda: not window.alert_controller.state.busy)
        fixture.failure = None
        window._run_alert_tick()
        self.wait(lambda: not window.alert_controller.state.busy)
        self.assertEqual(window.alert_controller.state.last_result.outcome, "completed")
        window.request_exit()
        self.wait(lambda: window.control_runtime.closed)
        dialog = window.control_runtime.wait_dialog
        self.assertIn("avisos sin confirmar: 1", dialog.message.text())
        self.assertNotIn("synthetic private", dialog.message.text())
        self.assertFalse(dialog.close_button.isHidden())

    def test_fallback_wait_keeps_qt_alive_after_control_closed_until_alert_done(self):
        window, _, fixture = self.alert_window()
        fixture.release.clear()
        window._run_alert_tick()
        self.wait(fixture.entered.is_set)
        window.control_controller.request_exit()
        self.wait(lambda: window.control_controller.state.closed)
        main._shutdown_safely(window, reason="finally")
        self.assertTrue(window.alert_controller.state.closing)
        beats = []
        QTimer.singleShot(30, lambda: (beats.append(1), fixture.release.set()))
        window.control_runtime.wait_for_shutdown()
        self.assertEqual(beats, [1])
        self.assertTrue(window.control_runtime.closed)

    def test_pending_tick_cannot_start_after_exit_cancels_startup(self):
        window, _, fixture = self.alert_window()
        window.alert_controller._startup.start(25)
        window.request_exit()
        self.wait(lambda: window.control_runtime.closed)
        QTest.qWait(40)
        self.assertEqual(fixture.trace, [])

    def test_runner_finally_holds_instance_lock_until_alert_and_control_join(self):
        window, _, fixture = self.alert_window()
        fixture.release.clear()
        window._run_alert_tick()
        self.wait(fixture.entered.is_set)
        window.control_controller.request_exit()
        self.wait(lambda: window.control_controller.state.closed)
        app, lock = Mock(), Mock()
        lock.acquire.return_value = True
        observed = []
        def event_loop():
            QTimer.singleShot(30, lambda: (observed.append(lock.release.called), fixture.release.set()))
            return 17  # External event-loop exit; the fallback must retain Qt.
        app.exec_.side_effect = event_loop
        lock.release.side_effect = lambda: observed.append(window.control_runtime.closed)
        with (patch.object(main, "apply_application_theme"),
              patch.object(main, "DEVELOPMENT_MODE", True),
              patch.object(window, "show_admin_panel"),
              patch.object(main.atexit, "register"),
              patch.object(main.signal, "signal")):
            result = main.run_desktop_application([], application_factory=lambda _: app,
                    window_factory=lambda: window, instance_lock_factory=lambda: lock,
                    logging_configurator=lambda: None)
        self.assertEqual(result, 17)
        self.assertEqual(observed, [False, True])
        lock.release.assert_called_once_with()
        self.assertTrue(window.control_runtime.closed)

    def test_busy_tick_rejects_review_without_claiming_or_sending_ack(self):
        window, _, fixture = self.alert_window()
        view, service = self.view(window)
        fixture.release.clear()
        window._run_alert_tick()
        self.wait(fixture.entered.is_set)
        view.action_buttons[_alert()["alert_uuid"]].click()
        self.assertEqual(service.acknowledged, [])
        self.assertIn("evaluando", view.notice.text())
        self.assertFalse(view._ack_pending)
        self.assertEqual(service.repository.alerts[0]["status_key"], "open")

    def test_review_reservation_blocks_tick_and_second_review_until_write_returns(self):
        window, _, fixture = self.alert_window()
        view, service = self.view(window)
        service.release.clear()
        view._acknowledge(_alert())
        self.wait(service.entered.is_set)
        self.assertTrue(window.alert_controller.state.reviewing)
        self.assertFalse(window._run_alert_tick())
        self.assertIsNone(window.alert_controller.begin_review())
        service.release.set()
        self.wait(lambda: not window.alert_controller.state.busy and not view._ack_pending)
        self.assertFalse(window.alert_controller.state.busy)
        self.assertEqual(len(service.acknowledged), 1)
        self.assertEqual(service.repository.alerts[0]["status_key"], "acknowledged")

    def test_same_actor_relogin_invalidates_old_card_before_review(self):
        window, _, fixture = self.alert_window()
        view, service = self.view(window)
        self.authenticate(window)
        view._acknowledge(_alert())
        self.assertEqual(service.acknowledged, [])
        self.assertFalse(window.alert_controller.state.busy)

    def test_reentrant_actor_change_from_lease_signal_never_sends_ack(self):
        window, _, fixture = self.alert_window()
        view, service = self.view(window)
        def change(state):
            if state.reviewing:
                self.authenticate(window, actor=9)
        window.alert_controller.state_changed.connect(change)
        view._acknowledge(_alert())
        self.assertEqual(service.acknowledged, [])
        self.assertFalse(window.alert_controller.state.busy)

    def test_reentrant_panel_hide_from_lease_signal_never_sends_ack(self):
        window, _, fixture = self.alert_window()
        view, service = self.view(window)
        window.alert_controller.state_changed.connect(lambda state: view.hide() if state.reviewing else None)
        view._acknowledge(_alert())
        self.assertEqual(service.acknowledged, [])
        self.assertFalse(window.alert_controller.state.busy)

    def test_reentrant_close_from_lease_signal_does_not_send_ack_or_strand_exit(self):
        window, _, fixture = self.alert_window()
        view, service = self.view(window)
        window.alert_controller.state_changed.connect(lambda state: window.request_exit() if state.reviewing else None)
        view._acknowledge(_alert())
        self.wait(lambda: window.control_runtime.closed)
        self.assertEqual(service.acknowledged, [])
        self.assertEqual(window.alert_controller.state.unconfirmed, 0)

    def test_unconfirmed_review_releases_lease_reloads_once_without_retry(self):
        window, _, fixture = self.alert_window()
        view, service = self.view(window)
        service.failure = OSError("synthetic private ACK")
        view._acknowledge(_alert())
        self.wait(lambda: not window.alert_controller.state.busy and not view._ack_pending)
        self.assertEqual(len(service.attempts), 1)
        self.assertEqual(window.alert_controller.state.unconfirmed, 1)
        self.assertFalse(window.alert_controller.state.busy)
        self.assertIn("No se pudo confirmar", view.notice.text())
        self.assertNotIn("synthetic private", view.notice.text())

    def test_close_during_async_review_waits_for_release_and_suppresses_stale_panel(self):
        window, _, fixture = self.alert_window()
        view, service = self.view(window)
        service.release.clear()
        view._acknowledge(_alert())
        self.wait(service.entered.is_set)
        window.request_exit()
        self.wait(lambda: window.control_controller.state.closed)
        self.assertFalse(window.control_runtime.closed)
        self.assertFalse(window.control_runtime.wait_dialog.finished_waiting)
        with patch.object(view, "refresh_async") as refresh:
            service.release.set()
            self.wait(lambda: window.control_runtime.closed)
        self.assertEqual(len(service.acknowledged), 1)
        refresh.assert_not_called()

    def test_review_lease_cannot_be_released_by_another_token(self):
        window, _, fixture = self.alert_window()
        lease = window.alert_controller.begin_review()
        self.assertFalse(window.alert_controller.finish_review(object(), confirmed=True))
        self.assertTrue(window.alert_controller.state.busy)
        self.assertTrue(window.alert_controller.finish_review(lease, confirmed=True))
        self.assertFalse(window.alert_controller.finish_review(lease, confirmed=False))
        self.assertEqual(window.alert_controller.state.unconfirmed, 0)

    def test_identity_provider_failure_after_lease_is_contained_and_releases_slot(self):
        window, _, fixture = self.alert_window()
        view, service = self.view(window)
        with patch.object(view, "_user_id", side_effect=[7, RuntimeError("synthetic private identity")]):
            view._acknowledge(_alert())
        self.assertEqual(service.acknowledged, [])
        self.assertFalse(window.alert_controller.state.busy)

    def test_refresh_reentrant_from_lease_signal_invalidates_the_old_card(self):
        window, _, fixture = self.alert_window()
        view, service = self.view(window)
        window.alert_controller.state_changed.connect(lambda state: view.refresh() if state.reviewing else None)
        view._acknowledge(_alert())
        self.assertEqual(service.acknowledged, [])
        self.assertFalse(window.alert_controller.state.busy)

    def test_notification_failure_counts_survive_a_later_successful_tick(self):
        window, _, fixture = self.alert_window()
        fixture.summary["notification_failed"] = 1
        window._run_alert_tick()
        self.wait(lambda: not window.alert_controller.state.busy)
        fixture.summary["notification_failed"] = 0
        window._run_alert_tick()
        self.wait(lambda: not window.alert_controller.state.busy)
        self.assertEqual(window.alert_controller.state.notification_failed, 1)
        window.request_exit()
        self.wait(lambda: window.control_runtime.closed)
        self.assertIn("notificación fallidos: 1", window.control_runtime.wait_dialog.message.text())

    def test_async_read_cannot_adopt_a_same_actor_new_session(self):
        window, _, fixture = self.alert_window()
        view, service = self.view(window)
        entered, release = Event(), Event()
        self.releases.append(release)
        def read(**kwargs):
            entered.set()
            self.assertTrue(release.wait(5))
            return [_alert()]
        with patch.object(service.repository, "list_alerts", side_effect=read):
            view.refresh_async()
            self.wait(entered.is_set)
            self.authenticate(window)
            release.set()
            self.wait(lambda: not view._reader.running)
        self.assertEqual(view.alerts, [])
        self.assertEqual(service.acknowledged, [])
