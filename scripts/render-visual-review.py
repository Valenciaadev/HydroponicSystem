"""Render actual page composition with synthetic data for HD-021 review."""
import json
import os
import sys
from datetime import datetime
from pathlib import Path
from contextlib import ExitStack
from unittest.mock import patch, Mock

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from PyQt5.QtCore import QSize, QThreadPool
from PyQt5.QtTest import QTest
from PyQt5.QtWidgets import QApplication, QDialog
from tests.test_visual_review import ACTUATORS, SENSORS, build_home, wait_for_home_reads
from views.actuator_info_dialog import ActuatorInfoDialog
from views.sensor_info_dialog import SensorInfoDialog
from views.user_management_view import RegistrationDialog
from views.automation_view import AutomationDialog
from views.smart_rule_view import SmartRuleDialog
from views.settings_dialog import SettingsDialog
from views.ui_components import HydroBoxMessageDialog
from views.theme import PALETTES, apply_application_theme
from views.display import configure_high_dpi

PROFILES = {"1080-100": (1920, 1080), "1080-125": (1536, 864), "2k-125": (2048, 1152), "2k-150": (1707, 960)}


def main():
    output = Path(sys.argv[1])
    profile = sys.argv[2] if len(sys.argv) > 2 else "1080-125"
    output.mkdir(parents=True, exist_ok=True)
    configure_high_dpi()
    app = QApplication([])
    apply_application_theme(app)
    size = QSize(*PROFILES[profile])
    screens = ExitStack()
    for module in ("views.actuator_info_dialog", "views.sensor_info_dialog", "views.user_management_view", "views.smart_rule_view"):
        screens.enter_context(patch(f"{module}.available_screen_size", return_value=size))
    manifest = {"classification": "AUTOMATED_OFFSCREEN" if app.platformName() == "offscreen" else "AUTOMATED_WINDOW_CAPTURE", "qt_platform": app.platformName(), "profile": profile,
                "logical_size": list(PROFILES[profile]), "scale": os.environ.get("QT_SCALE_FACTOR", "1"), "pages": {}}

    def save(widget, name):
        widget.show()
        QThreadPool.globalInstance().waitForDone(3000)
        app.processEvents()
        QTest.qWait(20)
        widget.grab().save(str(output / f"{name}-{profile}.png"))
        manifest["pages"][name] = {"width": widget.width(), "height": widget.height(), "device_pixel_ratio": widget.devicePixelRatioF()}

    worker = "--worker" in sys.argv[3:]
    if "--preferences-only" in sys.argv[3:]:
        with build_home(size, is_admin=not worker) as home:
            prefix = "worker-" if worker else ""
            for key in PALETTES:
                prefs = {"font_percent": 120, "contrast": False, "palette": key}
                with patch("views.theme.ui_preferences", return_value=prefs), patch("views.settings_dialog.ui_preferences", return_value=prefs), patch("views.home_view.ui_preferences", return_value=prefs):
                    apply_application_theme(app)
                    home._apply_sidebar_size()
                    dialog = SettingsDialog(home, home.parent_app.current_user, profile_service=Mock(), account={
                        "id": 7, "name": "Usuario de prueba", "first_name": "Usuario", "email": "usuario@example.invalid", "phone": "+52 1234567890"})
                    for tab, label in ((0, "apariencia"), (1, "cuenta")):
                        dialog.tabs.setCurrentIndex(tab)
                        save(dialog, f"{prefix}{key}-{label}")
                    save(home, f"{prefix}{key}-inicio")
                    dialog.close()
                    dialog.deleteLater()
        (output / f"{prefix}manifest-preferencias-{profile}.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        screens.close()
        return
    if "--home-only" in sys.argv[3:]:
        with build_home(size, is_admin=not worker) as home:
            save(home, "worker-inicio" if worker else "inicio")
        prefix = "worker-" if worker else ""
        (output / f"{prefix}manifest-{profile}.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        screens.close()
        return

    if worker:
        with build_home(size, is_admin=False) as home:
            for index, name in enumerate(("inicio", "actuadores", "sensores", "historial")):
                home.change_view(index)
                save(home, f"worker-{name}")
            preferences = SettingsDialog(home, home.parent_app.current_user)
            save(preferences, "worker-preferencias")
            preferences.close()
            preferences.deleteLater()
            def capture(dialog):
                save(dialog, "worker-notificaciones")
                dialog.close()
                return QDialog.Rejected
            with patch.object(QDialog, "exec_", new=capture):
                home.open_notifications()
            def capture_camera(dialog):
                save(dialog, "worker-camara-completa")
                dialog.reject()
                return QDialog.Rejected
            with patch.object(QDialog, "exec_", new=capture_camera):
                home.summary_widget.camera_frame.click()
        (output / f"worker-manifest-{profile}.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        screens.close()
        return

    with build_home(size) as home:
        for index, name in enumerate(("inicio", "actuadores", "sensores", "historial", "usuarios", "hortalizas", "automatizaciones", "reglas")):
            home.change_view(index)
            app.processEvents()
            wait_for_home_reads(home)
            save(home, name)
        home.change_view(5)
        wait_for_home_reads(home)
        home.crop_management_widget.toggle_details(1)
        assert home.crop_management_widget.current_expanded == 1, "La captura requiere el detalle del cultivo abierto"
        save(home, "hortalizas-detalle")
        home.change_view(3)
        home.history_widget.toggle_content_frame(
            home.history_widget.content_frames["Datos con tabla"],
            home.history_widget.arrow_buttons["Datos con tabla"], "Datos con tabla")
        save(home, "historial-tabla-vacia")
        home.history_widget.toggle_content_frame(
            home.history_widget.content_frames["Datos con gráficas"],
            home.history_widget.arrow_buttons["Datos con gráficas"], "Datos con gráficas")
        save(home, "historial-graficas-vacias")
        home.automation_widget.service.list_history = lambda **kwargs: [{
            "scheduled_for": datetime(2026, 10, 10, 14), "rule_name": "Ventilación de la mañana",
            "action_key": "run_for", "actuator_name": "Ventilador", "status_key": state}
            for state in ("dispatched", "skipped", "failed")]
        def capture_history(dialog):
            save(dialog, "historial-automatizaciones")
            dialog.close()
            return QDialog.Rejected
        with patch.object(QDialog, "exec_", new=capture_history):
            home.automation_widget.show_history()
        for name, dialog in (("automatizacion", AutomationDialog(None, ACTUATORS, [])),
                             ("registro", RegistrationDialog()),
                             ("ajustes", SettingsDialog(None, home.parent_app.current_user)),
                             ("alerta", HydroBoxMessageDialog(None, "Acceso denegado", "Correo o contraseña incorrectos."))):
            save(dialog, name)
            dialog.close()
            dialog.deleteLater()
        with patch("views.smart_rule_view.available_screen_size", return_value=size):
            smart = SmartRuleDialog(None, SENSORS, ACTUATORS)
            smart._toggle_advanced()
        save(smart, "regla-avanzada")
        smart.close()
        smart.deleteLater()
        calendar_dialog = AutomationDialog(None, ACTUATORS, [])
        calendar = calendar_dialog.once_at.calendarWidget()
        calendar_dialog.show()
        save(calendar, "calendario")
        calendar.hide()
        calendar_dialog.close()
        calendar_dialog.deleteLater()
        with patch("views.actuator_info_dialog.ActuatorRepository.get_by_key", return_value={**ACTUATORS[-1], "safe_state": 0}):
            dialog = ActuatorInfoDialog(None, "fan")
            save(dialog, "caracteristicas-actuador")
            dialog.close()
            dialog.deleteLater()
        with patch("views.sensor_info_dialog.get_sensor_info", return_value={**SENSORS[0], "description": "Medición de la solución nutritiva.", "active": True}):
            dialog = SensorInfoDialog(None, "ph")
            save(dialog, "caracteristicas-sensor")
            dialog.close()
            dialog.deleteLater()
        home.alert_widget.repository.list_alerts = lambda **kwargs: [{
            "alert_uuid": "00000000-0000-4000-8000-000000000001", "alert_key": "command_timeout",
            "subject_type": "command", "subject_key": "00000000-0000-4000-8000-000000000002",
            "severity_key": "warning", "status_key": "open", "last_occurred_at": None}]
        home.alert_widget.refresh()
        def capture_notifications(dialog):
            save(dialog, "notificaciones")
            dialog.close()
            return QDialog.Rejected
        with patch.object(QDialog, "exec_", new=capture_notifications):
            home.open_notifications()
    (output / f"manifest-{profile}.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    screens.close()


if __name__ == "__main__":
    main()
