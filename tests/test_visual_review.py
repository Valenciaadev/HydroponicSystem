"""Regressions from the real Windows/Linux review delivered 2026-10-10."""
import os
import unittest
from time import monotonic
from contextlib import contextmanager, ExitStack
from datetime import datetime
from unittest.mock import patch

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PyQt5.QtCore import QSize, QTimer, Qt
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog, QLabel, QMessageBox, QScrollArea, QVBoxLayout, QWidget, QLineEdit, QPushButton
from views.home_view import HomeView
from views.smart_rule_view import SmartRuleDialog
from views.theme import apply_application_theme
from views.ui_components import exec_message_box
from views.presentation_text import notification_text


ACTUATORS = [
    {"actuator_id": i + 1, "actuator_key": key, "name": name, "actuator_type": kind,
     "desired_state": 0, "reported_state": None, "availability_key": "unknown"}
    for i, (key, name, kind) in enumerate((
        ("flora_grow_pump", "Bomba Flora Grow", "dosing_pump"),
        ("flora_micro_pump", "Bomba Flora Micro", "dosing_pump"),
        ("flora_bloom_pump", "Bomba Flora Bloom", "dosing_pump"),
        ("water_pump", "Bomba de agua", "water_pump"),
        ("led_lamp", "Lámpara", "light"), ("fan", "Ventilador", "fan")))
]
SENSORS = [{"key": key, "sensor_key": key, "name": name, "unit": "", "unit_symbol": ""}
           for key, name in (("ph", "pH del agua"), ("orp", "Potencial del agua"),
                             ("water_temperature", "Temperatura del agua"), ("water_level", "Nivel del agua"),
                             ("air_temperature", "Temperatura del aire"), ("air_humidity", "Humedad del aire"))]
CROP_RANGES = [{**sensor, "min": 6, "max": 7} for sensor in SENSORS]
RULES = [{"rule_uuid": f"00000000-0000-4000-8000-{i:012d}", "name": f"Ventilación de la mañana {i}",
          "action_key": "set_state", "actuator_key": "fan", "actuator_name": "Ventilador", "target_state": 1,
          "schedule_type": "daily", "time_of_day": "08:00", "is_enabled": False, "next_run_at": None}
         for i in range(28)]


class Parent(QWidget):
    current_user = {"id": 7, "name": "Usuario de prueba", "role_key": "administrator"}

    def get_authenticated_user_id(self):
        return 7

    def edge_available(self):
        return True

    def edge_status(self):
        return {"connection_state": "online", "mode": "simulation"}


@contextmanager
def build_home(size, *, is_admin=True, charts=None):
    """Use real views with isolated repository boundaries, never a persistent DB."""
    with ExitStack() as stack:
        changes = {
            "views.home_view.HomeView.showFullScreen": None,
            "views.summary_view.available_screen_size": size,
            "views.summary_view.get_crops": [],
            "views.crop_management_view.get_crops": [
                {"id": index + 1, "name": name, "selected": int(index == 0)}
                for index, name in enumerate(("Lechuga", "Espinaca", "Acelga", "Rúcula", "Albahaca", "Mostaza"))],
            "views.crop_management_view.get_sensors_data": CROP_RANGES,
            "views.sensor_view.get_sensors_catalog": SENSORS,
            "views.sensor_view.MeasurementRepository.get_latest_readings": {},
            "views.actuator_view.ActuatorRepository.list_actuators": ACTUATORS,
            "views.actuator_view.ActuatorRepository.list_latest_commands_by_actuator": {
                row["actuator_key"]: {"status_key": "sent"} for row in ACTUATORS},
            "views.automation_view.AutomationService.list_automations": RULES,
            "views.smart_rule_view.SmartRuleService.list_rules": [],
            "views.user_management_view.USER_REPOSITORY.list_users": [
                {"id": 7, "name": "Yo", "role_key": "administrator"},
                {"id": 8, "name": "Otro usuario", "role_key": "operator"}],
        }
        # AlertService remains real; only persistence is replaced.
        changes["models.repositories.alert_repository.AlertRepository.is_schema_ready"] = True
        changes["models.repositories.alert_repository.AlertRepository.list_alerts"] = []
        for name in ("get_all_measurements", "get_measurements_by_month", "get_measurements_by_quarter",
                     "get_measurements_by_semester", "get_measurements_by_year"):
            changes[f"views.history_view.{name}"] = []
        for target, value in changes.items():
            stack.enter_context(patch(target, return_value=value))
        if charts is None:
            bar = line = lambda: QLabel("Sin datos")
        else:
            from models.database import create_bar_graph, create_line_graph
            bar = lambda **kwargs: create_bar_graph(averages=kwargs.get('averages', charts[0]))
            line = lambda **kwargs: create_line_graph(rows=kwargs.get('rows', charts[1]))
        stack.enter_context(patch("views.summary_view.create_bar_graph", side_effect=bar))
        stack.enter_context(patch("views.summary_view.create_line_graph", side_effect=line))
        parent = Parent()
        if not is_admin:
            parent.current_user = {**parent.current_user, "role_key": "operator"}
        home = HomeView(parent, is_admin=is_admin)
        home.resize(size)
        home.show()
        QApplication.processEvents()
        wait_for_home_reads(home)
        try:
            yield home
        finally:
            for timer in home.findChildren(QTimer):
                timer.stop()
            home.close()
            home.deleteLater()
            parent.deleteLater()
            QApplication.processEvents()


def wait_for_home_reads(home):
    """QA only: drain queued delivery before checking/capturing page content."""
    readers = [home.summary_widget._range_reader, home.sensor_widget._status_reader, home.history_widget._reader]
    if home.is_admin:
        readers.extend((home.user_management_widget._reader, home.crop_management_widget._reader,
                        home.automation_widget._reader, home.smart_rule_widget._reader,
                        home.automation_widget._editor_catalog_reader, home.smart_rule_widget._editor_catalog_reader,
                        home.automation_widget._execution_history_reader, home.smart_rule_widget._execution_history_reader))
    deadline = monotonic() + 3
    while any(reader.running for reader in readers) and monotonic() < deadline:
        QTest.qWait(5)
    assert not any(reader.running for reader in readers)
    QApplication.processEvents()


class VisualReviewTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.app = QApplication.instance() or QApplication([])
        apply_application_theme(cls.app)

    def wait_until(self, predicate, timeout=2):
        deadline = monotonic() + timeout
        while not predicate() and monotonic() < deadline:
            QTest.qWait(5)
        self.assertTrue(predicate(), "La operación no terminó dentro del tiempo de prueba")

    def test_real_pages_fit_normal_review_profiles_without_nested_scroll(self):
        for size in (QSize(1920, 1080), QSize(1536, 864), QSize(2048, 1152), QSize(1707, 960)):
            with self.subTest(size=(size.width(), size.height())), build_home(size) as home:
                self.assertEqual(home.sidebar_scroll.verticalScrollBar().maximum(), 0)
                for button in (home.btn_users, home.btn_smart_rules):
                    self.assertGreaterEqual(button.width(), button.sizeHint().width())
                self.assertIs(home.stacked_layout.widget(0), home.summary_widget)
                self.assertEqual(home.summary_widget.findChildren(QScrollArea), [])
                self.assertEqual(home.summary_widget.responsive_card_columns, 6)
                self.assertEqual(home.summary_widget.camera_frame.width(), home.summary_widget.monitor_panel.width())
                self.assertEqual([user["id"] for user in home.user_management_widget.all_users], [8])
                for index in (1, 2, 6, 7):
                    home.change_view(index)
                    self.app.processEvents()
                    wait_for_home_reads(home)
                    page = home.stacked_layout.widget(index)
                    self.assertNotIsInstance(page, QScrollArea)
                    for scroll in page.findChildren(QScrollArea):
                        self.assertEqual(scroll.horizontalScrollBar().maximum(), 0)
                home.change_view(1)
                self.app.processEvents()
                self.assertEqual(home.actuator_widget.findChild(QScrollArea).verticalScrollBar().maximum(), 0)
                home.change_view(2)
                self.app.processEvents()
                wait_for_home_reads(home)
                self.assertEqual(home.sensor_widget.findChild(QScrollArea).verticalScrollBar().maximum(), 0)

    def test_alert_dismissal_preserves_the_top_level_login(self):
        window = QDialog()
        form = QWidget(window)
        window.show()
        self.app.processEvents()
        def accept_message():
            dialog = self.app.activeModalWidget()
            self.assertIs(dialog.parentWidget(), window)
            dialog.done(QMessageBox.Ok)
        QTimer.singleShot(0, accept_message)
        result = exec_message_box(form, "Acceso denegado", "Correo o contraseña incorrectos.")
        self.assertEqual(result, QMessageBox.Ok)
        self.assertTrue(window.isVisible())
        self.assertFalse(window.isMinimized())
        self.assertIn("border: 1px solid white", window.styleSheet())
        window.close()
        window.deleteLater()

    def test_automation_current_page_reuses_recent_data_but_hidden_page_reloads(self):
        with build_home(QSize(1536, 864)) as home:
            with patch.object(home.automation_widget.service, "list_automations", return_value=RULES) as query:
                home.change_view(6)
                wait_for_home_reads(home)
                query.assert_called_once()
                home.automation_widget.refresh_if_needed()
                self.assertEqual(query.call_count, 1)
                home.change_view(0)
                home.change_view(6)
                wait_for_home_reads(home)
                self.assertEqual(query.call_count, 2)
                home.automation_widget.refresh_button.click()
                self.wait_until(lambda: not home.automation_widget._reader.running)
                self.assertEqual(query.call_count, 3)

    def test_smart_rule_advanced_controls_remain_on_screen(self):
        with patch("views.smart_rule_view.available_screen_size", return_value=QSize(1536, 864)):
            dialog = SmartRuleDialog(None, SENSORS, ACTUATORS)
            dialog._toggle_advanced()
        dialog.show()
        self.app.processEvents()
        self.assertLessEqual(dialog.sizeHint().height(), 816)
        self.assertTrue(dialog.priority.isVisible())
        self.assertGreater(dialog.priority.height(), 20)
        dialog.close()
        dialog.deleteLater()

    def test_both_failed_login_forms_remain_visible_after_error(self):
        from views.admin_login_view import AdminLoginView
        from views.worker_login_view import WorkerLoginView
        for view_type, target in ((AdminLoginView, "views.admin_login_view.login_user"), (WorkerLoginView, "views.worker_login_view.login_user")):
            window = QDialog()
            layout = QVBoxLayout(window)
            form = view_type()
            layout.addWidget(form)
            window.show()
            self.app.processEvents()
            QTimer.singleShot(0, lambda: self.app.activeModalWidget().done(QMessageBox.Ok))
            with patch(target, return_value=None):
                form.login_action()
            self.assertTrue(window.isVisible())
            self.assertFalse(window.isMinimized())
            window.close()
            window.deleteLater()

    def test_administrator_access_input_and_submit_do_not_touch(self):
        from views.user_selection_view import UserSelectionView
        view = UserSelectionView(lambda: None, lambda: None)
        view.show()
        view.prompt_admin_access_code()
        self.app.processEvents()
        dialog = view.findChild(QDialog)
        field = dialog.findChild(QLineEdit)
        submit = next(button for button in dialog.findChildren(QPushButton) if "Aceptar" in button.text())
        self.assertGreater(submit.mapTo(dialog, submit.rect().topLeft()).y(), field.mapTo(dialog, field.rect().bottomLeft()).y() + 8)
        self.assertLessEqual(submit.mapTo(dialog, submit.rect().bottomLeft()).y(), dialog.height())
        dialog.close()
        view.close()
        view.deleteLater()

    def test_notifications_translate_internal_keys_and_hide_ids(self):
        for key in ("automation_failed", "edge_offline", "command_timeout", "sensor_out_of_range"):
            title, detail = notification_text({"alert_key": key, "subject_key": "ph"})
            self.assertNotIn(key, title + detail)
            self.assertNotIn("ACK", title + detail)

    def test_accessibility_preferences_are_local_and_theme_scaling_is_idempotent(self):
        from views.settings_dialog import SettingsDialog
        from views.theme import ThemeFilter
        dialog = SettingsDialog(None, Parent.current_user)
        with patch("views.settings_dialog.QSettings") as settings, patch("views.settings_dialog.apply_application_theme"):
            dialog.font_size.setCurrentIndex(3)
            dialog.contrast.setChecked(True)
            dialog.save_preferences()
            self.assertEqual(dialog.save_button.text(), "Aplicando cambios…")
            self.assertFalse(dialog.save_button.isEnabled())
            self.wait_until(lambda: settings.return_value.sync.called)
            settings.return_value.setValue.assert_any_call("font_percent", 120)
            settings.return_value.setValue.assert_any_call("contrast", True)
            settings.return_value.sync.assert_called_once()
        button = QPushButton("Acción")
        button.setStyleSheet("font-size: 14px; background: #28243C;")
        themed = ThemeFilter(self.app)
        themed.preferences = {"font_percent": 120, "contrast": False}
        themed.style_widget(button, force=True)
        first = button.styleSheet()
        themed.style_widget(button, force=True)
        self.assertEqual(first, button.styleSheet())
        self.assertIn("font-size: 17px", first)
        button.setStyleSheet("font-size: 14px; color: red;")
        themed.style_widget(button, force=True)
        self.assertIn("color: red", button.styleSheet())
        button.deleteLater()
        dialog.deleteLater()


if __name__ == "__main__":
    unittest.main()
