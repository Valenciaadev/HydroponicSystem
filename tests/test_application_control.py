"""Active Main/UI integration, synthetic ports only; no physical or persistent I/O."""
import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from datetime import datetime, timezone
from decimal import Decimal
from threading import Event, Thread, get_ident
import time
import unittest
from unittest.mock import Mock, patch
from uuid import uuid4

from PyQt5 import sip
from PyQt5.QtCore import QThreadPool, QTimer, pyqtSignal
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QWidget, QLabel

import main
from services.control_executor import ControlPorts
from services.edge_command_gateway import SimulatedEdgeCommandGateway
from tests.test_control_reads import rows
from views.actuator_view import ActuatorView
from views.actuator_management_dialog import ActuatorManagementDialog
from views.control_status import ControlStatusPanel


class StubWidget(QWidget):
    def __init__(self, *args, **kwargs):
        super().__init__()


class RuntimeFixture:
    def __init__(self):
        self.trace = []
        self.ports = None
        self.command_hook = self.read_hook = self.telemetry_hook = None
        self.tick_hook = None
        self.empty_catalog = False
        self.callback = None
        self.states = {key: 0 for key in main.SAFE_OFF_ACTUATOR_KEYS}
        self.read_failed = False

    def ports_factory(self):
        self.trace.append(("factory", get_ident()))
        fixture = self
        class Gateway(SimulatedEdgeCommandGateway):
            def start(self):
                fixture.trace.append(("start", get_ident()))
                super().start()
            def subscribe_telemetry(self, callback):
                fixture.trace.append(("subscribe", get_ident()))
                fixture.callback = callback
                original = super().subscribe_telemetry(callback)
                def unsubscribe():
                    fixture.trace.append(("unsubscribe", get_ident()))
                    original()
                return unsubscribe
            def close(self):
                fixture.trace.append(("close", get_ident()))
                super().close()
        gateway = Gateway()
        commands, dosing, automation, telemetry = (Mock() for _ in range(4))
        def command(key, target, gateway, **kwargs):
            self.trace.append(("write", get_ident(), key, target, kwargs))
            if self.command_hook:
                self.command_hook()
            self.states[key] = target
            return dict(accepted=True, command_uuid=str(uuid4()), tracking_error=None)
        def dose(key, amount, gateway, **kwargs):
            self.trace.append(("dose", get_ident(), key, amount, kwargs))
            if self.command_hook:
                self.command_hook()
            return dict(accepted=True, command_uuid=str(uuid4()), tracking_error=None)
        def recovery():
            self.trace.append(("recovery", get_ident()))
            return 0
        def tick():
            self.trace.append(("tick", get_ident()))
            if self.tick_hook:
                self.tick_hook()
        def ingest(payload):
            self.trace.append(("ingest", get_ident()))
            if self.telemetry_hook:
                self.telemetry_hook()
            return {"disposition": "inserted", "measurement": {"measurement_batch_id": 3}}
        commands.request_set_state.side_effect = command
        dosing.request_manual_dose.side_effect = dose
        automation.recover_abandoned.side_effect = recovery
        automation.tick.side_effect = tick
        telemetry.ingest.side_effect = ingest
        self.ports = ControlPorts(gateway, commands, dosing, automation, telemetry)
        return self.ports

    def repository_factory(self):
        self.trace.append(("read_factory", get_ident()))
        repository = Mock()
        def query(**kwargs):
            self.trace.append(("read", get_ident()))
            if self.read_hook:
                self.read_hook()
            if self.read_failed:
                raise RuntimeError("synthetic-private")
            if self.empty_catalog and kwargs.get("active_only"):
                return []
            result = rows()
            for i, row in enumerate(result):
                row.update(actuator_id=i+1, name=row["actuator_key"],
                           actuator_type="dosing_pump" if "flora" in row["actuator_key"] else "switch",
                           desired_state=self.states[row["actuator_key"]])
            return result
        repository.list_actuators.side_effect = query
        repository.list_latest_commands_by_actuator.return_value = {}
        return repository


class ApplicationControlTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])

    def setUp(self):
        self.windows = []
        self.widgets = []
        self.releases = []
        self.main_thread = get_ident()

    def wait(self, predicate):
        deadline = time.monotonic() + 5
        while not predicate() and time.monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate())

    def tearDown(self):
        for release in self.releases:
            release.set()
        for window in self.windows:
            runtime = window.control_runtime
            runtime._finish_quit = lambda: None
            runtime.request_exit()
            self.wait(lambda: runtime.closed)
            self.assertTrue(runtime.controller.executor.join(0))
            if runtime.wait_dialog is not None:
                sip.delete(runtime.wait_dialog)
            self.app.removeEventFilter(runtime)
            window.alert_controller.stop_scheduler()
        self.assertTrue(QThreadPool.globalInstance().waitForDone(3000))
        for widget in self.widgets:
            if not sip.isdeleted(widget):
                sip.delete(widget)
        for window in self.windows:
            sip.delete(window)

    def make(self, *, development=False):
        fixture = RuntimeFixture()
        with (patch.multiple(main, WorkerLoginView=StubWidget, UserSelectionView=StubWidget,
                             AdminLoginView=StubWidget, TitleBar=StubWidget),
              patch.object(main, "DEVELOPMENT_MODE", development),
              patch.object(main.QTimer, "singleShot")):
            window = main.AuthenticationWindow(control_ports_factory=fixture.ports_factory,
                                                control_repository_factory=fixture.repository_factory,
                                                alert_service_factory=Mock)
        self.windows.append(window)
        window.alert_controller.stop_scheduler()
        self.wait(lambda: window.control_controller.state.executor.state == "ready")
        return window, fixture

    def authenticate(self, window, role="administrator", actor=7):
        window.set_authenticated_user(dict(id=actor, name="Synthetic", role=role, role_key=role))
        self.wait(lambda: not window.control_controller.state.executor.barrier)
        return window.control_controller.state.session

    def gate(self):
        entered, release = Event(), Event()
        self.releases.append(release)
        def hold():
            entered.set()
            if not release.wait(8):
                raise RuntimeError("test gate timeout")
        return entered, release, hold

    def page(self, window):
        page = ActuatorView(window, allow_dose_management=True)
        self.widgets.append(page)
        page.show()
        self.wait(lambda: page._control_read_ready)
        return page

    def dose_dialog(self, window):
        with patch("views.actuator_management_dialog.DosingService.get_nutrient_for_actuator",
                   return_value={"name": "Flora Grow", "nutrient_key": "flora_grow"}):
            dialog = ActuatorManagementDialog(window, "flora_grow_pump")
            dialog.show()
        self.widgets.append(dialog)
        return dialog

    def test_main_owns_one_worker_and_no_live_gateway_or_second_engine_on_qt(self):
        window, fixture = self.make()
        self.assertFalse(hasattr(window, "edge_gateway"))
        self.assertFalse(hasattr(window, "automation_engine"))
        self.assertFalse(hasattr(window, "automation_timer"))
        self.assertTrue(window.edge_available())
        self.assertEqual(window.edge_status()["mode"], "simulation")
        window._run_automation_tick()
        self.wait(lambda: any(item[0] == "tick" for item in fixture.trace))
        self.assertEqual(sum(item[0] == "factory" for item in fixture.trace), 1)
        self.assertEqual(sum(item[0] == "recovery" for item in fixture.trace), 1)
        self.assertEqual(len({item[1] for item in fixture.trace}), 1)
        self.assertNotEqual(fixture.trace[0][1], self.main_thread)

    def test_active_toggle_never_calls_qt_service_and_reconciles_confirmed_desired(self):
        window, fixture = self.make()
        self.authenticate(window)
        page = self.page(window)
        page.actuator_command_service.request_set_state = Mock(side_effect=AssertionError("Qt write"))
        entered, release, fixture.command_hook = self.gate()
        button = page._toggle_buttons["fan"]
        button.click()
        self.wait(entered.is_set)
        self.assertFalse(button.isEnabled())
        self.assertFalse(button.isChecked())
        self.assertTrue(window.control_controller.state.busy)
        release.set()
        self.wait(lambda: not window.control_controller.state.busy)
        self.assertTrue(button.isChecked())
        self.assertEqual([item[2:4] for item in fixture.trace if item[0] == "write"], [("fan", 1)])
        self.assertTrue(all(item[1] != self.main_thread for item in fixture.trace))
        page.actuator_command_service.request_set_state.assert_not_called()

    def test_read_failure_blocks_all_pages_and_retry_only_queries(self):
        window, fixture = self.make()
        token = self.authenticate(window)
        page = self.page(window)
        panel = ControlStatusPanel(window.control_controller)
        self.widgets.append(panel)
        fixture.read_failed = True
        page._toggle_buttons["fan"].click()
        self.wait(lambda: window.control_controller.state.read_phase == "failed")
        self.assertTrue(panel.retry.isVisible())
        self.assertFalse(page._toggle_buttons["led_lamp"].isEnabled())
        self.assertFalse(window.control_controller.set_state(token, "led_lamp", 1).admitted)
        fixture.read_failed = False
        panel.retry.click()
        self.wait(lambda: not window.control_controller.state.busy)
        self.assertEqual(sum(item[0] == "write" for item in fixture.trace), 1)
        self.assertTrue(page._toggle_buttons["fan"].isChecked())

    def test_dose_uses_decimal_captured_actor_and_global_busy(self):
        window, fixture = self.make()
        self.authenticate(window)
        page = self.page(window)
        dialog = self.dose_dialog(window)
        dialog.dosing_service.request_manual_dose = Mock(side_effect=AssertionError("Qt dose"))
        dialog.dose_input.input_field.setText("8.30")
        entered, release, fixture.command_hook = self.gate()
        dialog.supply_button.click()
        self.wait(entered.is_set)
        self.assertFalse(dialog.supply_button.isEnabled())
        self.assertFalse(page._toggle_buttons["fan"].isEnabled())
        dialog.supply_doses()  # even a direct call cannot duplicate while busy
        release.set()
        self.wait(lambda: not window.control_controller.state.busy)
        calls = [item for item in fixture.trace if item[0] == "dose"]
        self.assertEqual(len(calls), 1)
        self.assertEqual(calls[0][2:4], ("flora_grow_pump", Decimal("8.30")))
        self.assertEqual(calls[0][4], {"requested_by_user_id": 7})
        dialog.dosing_service.request_manual_dose.assert_not_called()

    def test_disposable_modal_and_page_do_not_own_reconciliation(self):
        window, fixture = self.make()
        self.authenticate(window)
        dialog = self.dose_dialog(window)
        entered, release, fixture.command_hook = self.gate()
        dialog.dose_input.input_field.setText("2")
        dialog.supply_button.click()
        self.wait(entered.is_set)
        sip.delete(dialog)
        release.set()
        self.wait(lambda: not window.control_controller.state.busy)
        self.assertEqual(sum(item[0] == "dose" for item in fixture.trace), 1)

    def test_same_actor_relogin_expires_old_page_and_modal(self):
        window, fixture = self.make()
        old = self.authenticate(window)
        page = self.page(window)
        dialog = self.dose_dialog(window)
        new = self.authenticate(window)
        self.assertIsNot(old, new)
        self.assertFalse(page._control_context_current())
        self.assertFalse(dialog.supply_button.isEnabled())
        dialog.dose_input.input_field.setText("1")
        dialog.supply_doses()
        self.assertEqual(sum(item[0] == "dose" for item in fixture.trace), 0)

    def test_operator_cannot_toggle_or_dose_even_if_page_claims_admin(self):
        window, fixture = self.make()
        self.authenticate(window, role="operator")
        page = self.page(window)
        dialog = self.dose_dialog(window)
        self.assertFalse(page._toggle_buttons["fan"].isEnabled())
        self.assertFalse(dialog.supply_button.isEnabled())
        page._toggle_buttons["fan"].click()
        dialog.dose_input.input_field.setText("1")
        dialog.supply_doses()
        self.assertEqual(sum(item[0] in {"write", "dose"} for item in fixture.trace), 0)

    def test_dev_anonymous_only_allows_toggles_not_doses(self):
        window, fixture = self.make(development=True)
        window.control_runtime.activate(None, "administrator")
        page = self.page(window)
        dialog = self.dose_dialog(window)
        self.assertFalse(dialog.supply_button.isEnabled())
        page._toggle_buttons["fan"].click()
        self.wait(lambda: not window.control_controller.state.busy)
        writes = [item for item in fixture.trace if item[0] == "write"]
        self.assertEqual(writes[0][4], {"requested_by_user_id": None})

    def test_foreign_telemetry_is_persisted_on_owner_and_presented_once_on_qt(self):
        window, fixture = self.make()
        self.authenticate(window)
        updates, saved = [], []
        window.edge_telemetry_received.connect(lambda value: updates.append((get_ident(), value)))
        window.edge_measurement_saved.connect(saved.append)
        payload = dict(source_key="edge", source_record_key="synthetic", event_uuid=str(uuid4()),
                       captured_at=datetime.now(timezone.utc), readings={"ph": "6.2"})
        worker = Thread(target=lambda: fixture.callback(payload))
        worker.start()
        worker.join(2)
        self.wait(lambda: len(updates) == 1)
        self.assertEqual(updates[0][0], self.main_thread)
        self.assertEqual(updates[0][1]["event_uuid"], payload["event_uuid"])
        self.assertEqual(saved[0]["measurement_batch_id"], 3)
        for _ in range(3):
            window.control_controller.bridge.poll()
            QTest.qWait(10)
        self.assertEqual(len(updates), 1)
        self.assertEqual(sum(item[0] == "ingest" for item in fixture.trace), 1)

    def test_logout_from_earlier_telemetry_slot_suppresses_measurement_signal(self):
        window, fixture = self.make()
        self.authenticate(window)
        saved = []
        window.edge_telemetry_received.connect(window.clear_authenticated_user)
        window.edge_measurement_saved.connect(saved.append)
        payload = dict(source_key="edge", source_record_key="synthetic", event_uuid=str(uuid4()),
                       captured_at=datetime.now(timezone.utc), readings={"ph": 6})
        worker = Thread(target=lambda: fixture.callback(payload))
        worker.start()
        worker.join(2)
        self.wait(lambda: window.control_controller.state.session is None)
        self.assertEqual(saved, [])

    def test_close_shows_nondismissable_wait_and_keeps_qt_live_until_owner_join(self):
        window, fixture = self.make()
        self.authenticate(window)
        entered, release, fixture.command_hook = self.gate()
        window.control_controller.set_state(window.control_controller.state.session, "fan", 1)
        self.wait(entered.is_set)
        runtime = window.control_runtime
        with patch.object(runtime, "_finish_quit") as quit_app:
            window.close()
            self.assertTrue(runtime.wait_dialog.isVisible())
            runtime.wait_dialog.reject()
            runtime.wait_dialog.close()
            self.assertTrue(runtime.wait_dialog.isVisible())
            self.assertIsNone(window.control_controller.state.session)
            ticks = []
            QTimer.singleShot(0, lambda: ticks.append(True))
            self.wait(lambda: bool(ticks))
            quit_app.assert_not_called()
            release.set()
            self.wait(lambda: window.control_controller.state.closed)
            self.wait(lambda: quit_app.called)
        writes = [item for item in fixture.trace if item[0] == "write"]
        self.assertEqual(len(writes), 7)
        self.assertTrue(all(item[4].get("restore_desired_state_on_failure") is False for item in writes[1:]))
        self.assertEqual([item[0] for item in fixture.trace if item[0] in {"unsubscribe", "close"}], ["unsubscribe", "close"])

    def test_repeated_exit_request_uses_same_visible_barrier(self):
        window, fixture = self.make()
        runtime = window.control_runtime
        with patch.object(runtime, "_finish_quit"):
            window.request_exit()
            dialog = runtime.wait_dialog
            window.request_exit()
            self.assertIs(runtime.wait_dialog, dialog)
            self.assertTrue(runtime.wait_dialog.isVisible())
            self.wait(lambda: runtime.controller.state.closed)

    def test_exit_reports_telemetry_failures_even_after_logout(self):
        window, fixture = self.make()
        self.authenticate(window)
        def fail():
            raise RuntimeError("synthetic-private")
        fixture.telemetry_hook = fail
        payload = dict(source_key="edge", source_record_key="synthetic", event_uuid=str(uuid4()),
                       captured_at=datetime.now(timezone.utc), readings={"ph": 6})
        worker = Thread(target=lambda: fixture.callback(payload))
        worker.start()
        worker.join(2)
        self.wait(lambda: window.control_controller.executor.telemetry_snapshot().unconfirmed == 1)
        window.clear_authenticated_user()
        with patch.object(window.control_runtime, "_finish_quit") as quit_app:
            window.request_exit()
            self.wait(lambda: window.control_controller.state.closed)
            self.assertIn("Mediciones sin confirmar: 1", window.control_runtime.wait_dialog.message.text())
            self.assertTrue(window.control_runtime.wait_dialog.close_button.isVisible())
            quit_app.assert_not_called()
            self.assertNotIn("synthetic-private", window.control_runtime.wait_dialog.message.text())

    def test_exit_waits_for_separate_read_even_after_control_owner_joined(self):
        window, fixture = self.make()
        token = self.authenticate(window)
        entered, release, fixture.read_hook = self.gate()
        window.control_controller.set_state(token, "fan", 1)
        self.wait(entered.is_set)
        with patch.object(window.control_runtime, "_finish_quit") as quit_app:
            window.request_exit()
            self.wait(lambda: window.control_controller.executor.join(0))
            self.assertFalse(window.control_controller.state.closed)
            self.assertTrue(window.control_runtime.wait_dialog.isVisible())
            quit_app.assert_not_called()
            release.set()
            self.wait(lambda: window.control_controller.state.closed)
            self.wait(lambda: quit_app.called)

    def test_stale_read_from_hidden_page_does_not_overwrite_reconciled_state(self):
        window, fixture = self.make()
        self.authenticate(window)
        page = self.page(window)
        entered, release, fixture.read_hook = self.gate()
        page.refresh_operational_status_async()
        self.wait(entered.is_set)
        page.hide()
        fixture.read_hook = None
        window.control_controller.set_state(window.control_controller.state.session, "fan", 1)
        self.wait(lambda: not window.control_controller.state.busy)
        release.set()
        self.wait(lambda: not page._status_reader.running)
        page.show()
        self.wait(lambda: page._control_read_ready)
        self.assertTrue(page._toggle_buttons["fan"].isChecked())

    def test_earlier_reconciliation_slot_starting_another_write_cannot_enable_stale_page(self):
        window, fixture = self.make()
        token = self.authenticate(window)
        admissions = []
        def second_write(value):
            if not admissions:
                admissions.append(window.control_controller.set_state(token, "led_lamp", 1))
        window.control_controller.reconciled.connect(second_write)
        page = self.page(window)
        entered, release, hold = self.gate()
        def hold_second():
            if fixture.states["fan"] == 1:
                hold()
        fixture.command_hook = hold_second
        page._toggle_buttons["fan"].click()
        self.wait(entered.is_set)
        self.assertTrue(admissions[0].admitted)
        self.assertFalse(page._control_read_ready)
        self.assertFalse(page._toggle_buttons["fan"].isEnabled())
        release.set()
        self.wait(lambda: not window.control_controller.state.busy)
        self.assertTrue(page._toggle_buttons["led_lamp"].isChecked())

    def test_home_close_requests_exit_but_retirement_does_not_duplicate_off(self):
        from views.home_view import HomeView
        from types import SimpleNamespace
        window, fixture = self.make()
        self.authenticate(window)
        home = SimpleNamespace(parent_app=window, _retiring=False, _local_ports=None)
        event = Mock()
        with patch.object(window.control_runtime, "_finish_quit"):
            HomeView.closeEvent(home, event)
            event.ignore.assert_called_once()
            self.wait(lambda: window.control_controller.state.closed)
        self.assertEqual(sum(item[0] == "write" for item in fixture.trace), 6)

    def test_logout_then_exit_retains_one_owner_and_no_human_actor_in_off(self):
        window, fixture = self.make()
        self.authenticate(window)
        window.switch_to_user_selection()
        self.assertIsNone(window.current_user)
        with patch.object(window.control_runtime, "_finish_quit"):
            window.request_exit()
            self.wait(lambda: window.control_controller.state.closed)
        writes = [item for item in fixture.trace if item[0] == "write"]
        self.assertIn(len(writes), (6, 12))  # joined pending barrier or a completed logout then exit
        self.assertTrue(all(item[3] == 0 and item[4]["requested_by_user_id"] is None for item in writes))
        self.assertEqual(sum(item[0] == "factory" for item in fixture.trace), 1)

    def test_finished_warning_escape_requests_quit_instead_of_hiding_last_window(self):
        window, fixture = self.make()
        with patch.object(window.control_runtime, "_finish_quit") as quit_app:
            window.request_exit()
            self.wait(lambda: window.control_controller.state.closed)
            window.control_runtime.wait_dialog.reject()
            self.assertTrue(quit_app.called)

    def test_wait_dialog_uses_each_active_palette_and_cannot_abort(self):
        from controllers.application_control import ShutdownWaitDialog
        from views.theme import PALETTES, apply_application_theme, palette_colors
        for palette in PALETTES:
            prefs = dict(palette=palette, contrast=False, font_percent=100)
            with patch("views.theme.ui_preferences", return_value=prefs):
                apply_application_theme(self.app)
                dialog = ShutdownWaitDialog()
                self.widgets.append(dialog)
                dialog.show()
                self.app.processEvents()
                self.assertIn(palette_colors(prefs)["background"], dialog.styleSheet())
                dialog.reject()
                self.assertTrue(dialog.isVisible())
                sip.delete(dialog)

    def test_active_shutdown_helper_never_invokes_standalone_safe_off(self):
        window, fixture = self.make()
        with patch.object(main, "request_safe_off") as legacy, patch.object(window.control_runtime, "_finish_quit"):
            main._shutdown_safely(window)
            self.wait(lambda: window.control_controller.state.closed)
            main._shutdown_safely(window)
            legacy.assert_not_called()
        self.assertEqual(sum(item[0] == "write" for item in fixture.trace), 6)

    def test_ui_cleanup_failure_does_not_abort_close_or_expose_diagnostics(self):
        window, fixture = self.make()
        window.admin_home = Mock()
        window.admin_home.retire_control_view.side_effect = RuntimeError("synthetic-private")
        with patch.object(window.control_runtime, "_finish_quit"):
            window.request_exit()
            self.wait(lambda: window.control_controller.state.closed)
            self.assertNotIn("synthetic-private", window.control_runtime.wait_dialog.message.text())
        self.assertFalse(hasattr(window, "admin_home"))

    def test_empty_active_catalog_is_visible_without_unhandled_qt_exception(self):
        window, fixture = self.make()
        self.authenticate(window)
        fixture.empty_catalog = True
        with patch("sys.excepthook") as unhandled:
            page = ActuatorView(window)
            self.widgets.append(page)
            page.show()
            self.wait(lambda: not page._catalog_reader.running)
            self.assertEqual(page._toggle_buttons, {})
            self.assertIn("No hay actuadores disponibles", " ".join(label.text() for label in page.findChildren(QLabel)))
            unhandled.assert_not_called()

    def test_partial_active_catalog_render_failure_removes_partial_controls(self):
        window, fixture = self.make()
        self.authenticate(window)
        original = ActuatorView.add_actuator_card
        calls = []
        def fail_second(page, *args, **kwargs):
            calls.append(True)
            if len(calls) == 2:
                raise RuntimeError("synthetic-private")
            return original(page, *args, **kwargs)
        with patch.object(ActuatorView, "add_actuator_card", fail_second), patch("sys.excepthook") as unhandled:
            page = ActuatorView(window)
            self.widgets.append(page)
            page.show()
            self.wait(lambda: not page._catalog_reader.running)
            self.assertFalse(page._active_catalog_loaded)
            self.assertFalse(page._toggle_buttons)
            self.assertFalse(page._edge_controls)
            unhandled.assert_not_called()

    def test_active_status_render_failure_is_bounded_and_disables_controls(self):
        window, fixture = self.make()
        self.authenticate(window)
        page = self.page(window)
        with patch.object(page, "_apply_actuator_status", side_effect=RuntimeError("synthetic-private")), \
             patch("sys.excepthook") as unhandled:
            page.refresh_operational_status_async()
            self.wait(lambda: not page._status_reader.running)
            self.assertFalse(page._control_read_ready)
            self.assertFalse(page._toggle_buttons["fan"].isEnabled())
            self.assertNotIn("synthetic-private", page.edge_status_banner.detail_label.text())
            unhandled.assert_not_called()

    def test_busy_owner_rejection_is_visible_without_creating_a_command_or_read(self):
        window, fixture = self.make()
        self.authenticate(window)
        page = self.page(window)
        entered, release, fixture.tick_hook = self.gate()
        window.control_controller.tick()
        self.wait(entered.is_set)
        before = sum(item[0] == "read" for item in fixture.trace)
        page._toggle_buttons["fan"].click()
        self.assertEqual(page.edge_status_banner.state_label.text(), "Solicitud no admitida")
        self.assertFalse(page._toggle_buttons["fan"].isChecked())
        self.assertFalse(window.control_controller.state.busy)
        self.assertEqual(sum(item[0] == "write" for item in fixture.trace), 0)
        self.assertEqual(sum(item[0] == "read" for item in fixture.trace), before)
        release.set()

    def test_real_home_retirement_keeps_controller_alive_until_shutdown(self):
        class PageStub(StubWidget):
            crop_changed = pyqtSignal()
            authentication_required = pyqtSignal()
            def on_crop_changed(self):
                pass
            def release_camera(self):
                pass
            def receive_sensor_data(self, value):
                pass
        window, fixture = self.make()
        self.authenticate(window)
        with (patch.multiple("views.home_view", SummaryView=PageStub, SensorView=PageStub,
                             HistoryView=PageStub, AlertView=PageStub, UserManagementView=PageStub,
                             CropManagementView=PageStub, AutomationView=PageStub, SmartRuleView=PageStub),
              patch("views.home_view.HomeView.showFullScreen")):
            window.show_admin_panel()
        home = window.admin_home
        self.assertIs(home.control_status_panel.controller, window.control_controller)
        with patch.object(window.control_runtime, "_finish_quit"):
            home.close()
            self.wait(lambda: window.control_controller.state.closed)
        self.assertFalse(hasattr(window, "admin_home"))
        self.assertTrue(window.control_controller.executor.join(0))
        self.assertEqual(sum(item[0] == "write" for item in fixture.trace), 6)
